import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac

from accounts.device_accounts import DEVICE_COOKIE_NAME, _hash_device_key
from accounts.google_identity import link_existing_google
from accounts.merge_consents import accept_merge_request, create_merge_request, merge_consent_summary
from accounts.merge_interest_choices import own_private_interest_choices, record_private_interest_choice
from accounts.merge_plan import build_merge_dry_run_plan, record_merge_review_checkpoint
from accounts.models import AccountMergeReviewCheckpoint, UserDevice
from topics.models import ProfileInterest, Topic
from trust.models import VerificationClaimType, VerificationDisclosure
from trust.services import request_verification, decide_verification, revoke_verification

PASSWORD = "Synthetic-Q07-identity-revision!"


class IdentityRevisionProbe(TestCase):
    def setUp(self):
        User = get_user_model()
        self.target = User.objects.create_user(username="revision-target", password=PASSWORD)
        self.source = User.objects.create_user(username="revision-source", password=PASSWORD)
        self.reviewer = User.objects.create_user(username="revision-trust-reviewer", password=PASSWORD,
                                                  is_staff=True, is_superuser=True)
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        self.consent()

    def consent(self):
        return accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)

    def plan(self):
        return build_merge_dry_run_plan(actor=self.target, request_id=self.req.pk)

    def test_linked_authenticator_invalidates_existing_preparation_consent(self):
        self.assertTrue(merge_consent_summary(actor=self.source, request_id=self.req.pk)["all_consents_current"])
        # Synthetic verified provider assertion already delivered to the owner
        # service. No external Google session or real account is used.
        account = link_existing_google(uid="synthetic-identity-link", claims={}, authenticated_user=self.source)
        self.assertFalse(merge_consent_summary(actor=self.source, request_id=self.req.pk)["all_consents_current"])
        self.consent()
        self.assertTrue(merge_consent_summary(actor=self.source, request_id=self.req.pk)["all_consents_current"])
        # Simulated disconnect of the synthetic provider binding. Reproof is
        # necessary again; no external provider call.
        account.delete()
        self.assertFalse(merge_consent_summary(actor=self.source, request_id=self.req.pk)["all_consents_current"])

    def test_legacy_consent_requires_current_proof_without_migrating_identity(self):
        # Reconstruct only the v1 fingerprint from this synthetic fixture.
        user = self.source
        payload = [
            str(self.req.pk), str(self.req.target_id),
            sorted([str(self.target.pk), str(user.pk)]),
            self.req.expires_at.isoformat(), str(user.pk),
            user.username, user.username_configured, user.password,
            user.email, user.email_verified, user.phone, user.phone_verified,
            user.is_active, user.is_staff, user.is_superuser, user.require_2fa,
            user.account_locked_until.isoformat() if user.account_locked_until else None,
        ]
        old = salted_hmac("makolo.accounts.merge-consent.v1",
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            algorithm="sha256").hexdigest()
        self.req.participants.filter(user=user).update(consent_revision=0, consent_fingerprint=old)
        self.assertFalse(merge_consent_summary(actor=user, request_id=self.req.pk)["all_consents_current"])
        with self.assertRaises(ValidationError):
            self.plan()
        accepted = self.consent()
        self.assertEqual(accepted.consent_revision, 1)
        self.assertNotEqual(accepted.consent_fingerprint, old)
        self.assertTrue(merge_consent_summary(actor=user, request_id=self.req.pk)["all_consents_current"])
        self.assertFalse(self.plan()["identity"]["common_person_established"])

    def test_new_preparation_consent_changes_plan_observation(self):
        original = self.plan()["observation_fingerprint"]
        # Two distinct proofs under the same clock reading still advance the
        # explicit revision; consent time is not artificially changed.
        with patch("accounts.merge_consents.timezone.now", return_value=timezone.now()):
            first = self.consent()
            plan = self.plan()["observation_fingerprint"]
            second = self.consent()
            self.assertEqual(first.consented_at, second.consented_at)
            self.assertEqual(second.consent_revision, first.consent_revision + 1)
            self.assertNotEqual(plan, self.plan()["observation_fingerprint"])
        self.assertNotEqual(original, self.plan()["observation_fingerprint"])

    def test_source_choice_changes_observation_without_disclosure(self):
        topic = Topic.objects.create(code="revision-private", label="SECRET revision private")
        interest = ProfileInterest.objects.create(profile=self.source, topic=topic, is_public=False)
        original = self.plan()["observation_fingerprint"]
        option = own_private_interest_choices(actor=self.source, request_id=self.req.pk)[0]
        record_private_interest_choice(actor=self.source, request_id=self.req.pk, interest_id=interest.pk,
                                       revision=option["revision"], disposition="request_private")
        plan = self.plan()
        self.assertNotIn(topic.label, str(plan))
        self.assertNotEqual(original, plan["observation_fingerprint"])

    def test_trust_claim_revocation_changes_observation(self):
        claim = request_verification(actor=self.source, subject_profile=self.source,
            claim_type=VerificationClaimType.PROFILE_IDENTITY, disclosure=VerificationDisclosure.PRIVATE)
        decide_verification(claim=claim, actor=self.reviewer, verified=True, private_note="SECRET claim")
        original = self.plan()["observation_fingerprint"]
        revoke_verification(claim=claim, actor=self.reviewer, reason_code="synthetic")
        plan = self.plan()
        self.assertNotIn("SECRET claim", str(plan))
        self.assertNotEqual(original, plan["observation_fingerprint"])

    def test_individual_verifications_do_not_establish_common_person(self):
        for user in (self.source, self.target):
            claim = request_verification(actor=user, subject_profile=user,
                claim_type=VerificationClaimType.PROFILE_IDENTITY, disclosure=VerificationDisclosure.PRIVATE)
            decide_verification(claim=claim, actor=self.reviewer, verified=True,
                                private_note="SECRET matching text not evidence")
        plan = self.plan()
        self.assertEqual(plan["schema_version"], 11)
        self.assertTrue(plan["identity"]["account_control_preparation_consents_current"])
        self.assertFalse(plan["identity"]["common_person_established"])
        self.assertFalse(plan["identity"]["identity_continuity_authorized"])
        self.assertNotIn("SECRET matching text", str(plan))
        self.assertNotIn(str(claim.pk), str(plan))
        self.assertFalse(plan["final_confirmation_available"])
        self.assertFalse(plan["execution_available"])
        self.assertEqual(plan["mutations"], [])

    def test_time_boundary_and_scope_cap_do_not_create_equivalence(self):
        claim = request_verification(actor=self.source, subject_profile=self.source,
            claim_type=VerificationClaimType.PROFILE_IDENTITY, disclosure=VerificationDisclosure.PRIVATE)
        now = timezone.now()
        decide_verification(claim=claim, actor=self.reviewer, verified=True,
                            valid_until=now + timedelta(minutes=1))
        original = self.plan()
        with patch("accounts.merge_identity_review.timezone.now", return_value=now + timedelta(minutes=2)):
            after = self.plan()
        self.assertNotEqual(original["identity"]["opaque_individual_claim_revision"],
                            after["identity"]["opaque_individual_claim_revision"])
        self.assertFalse(after["identity"]["common_person_established"])
        with patch("accounts.merge_identity_review.MAX_IDENTITY_CLAIMS", 0):
            capped = self.plan()
        self.assertIn("identity_claim_scope_incomplete", capped["unresolved_owner_decisions"])
        self.assertFalse(capped["execution_available"])

    def test_checkpoints_are_advisory_append_only_and_private(self):
        first = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        repeated = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual(first.pk, repeated.pk)
        self.assertEqual(first.sequence, 1)
        self.assertEqual(first.schema_version, 11)
        self.assertEqual(AccountMergeReviewCheckpoint.objects.count(), 1)
        with self.assertRaises(PermissionDenied):
            record_merge_review_checkpoint(actor=self.source, request_id=self.req.pk)
        self.consent()
        second = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual(second.sequence, 2)
        self.assertNotEqual(first.observation_fingerprint, second.observation_fingerprint)
        with self.assertRaises(ValidationError):
            first.save()
        self.assertFalse(self.plan()["execution_available"])
        self.assertTrue(get_user_model().objects.get(pk=self.source.pk).is_active)
        self.assertEqual(self.req.status, "open")

    def test_web_review_does_not_return_checkpoint_or_sources_private_facts(self):
        cache.clear()
        device = "synthetic-review-checkpoint"
        for user in (self.target, self.source):
            UserDevice.objects.create(user=user, device_key_hash=_hash_device_key(device),
                                      device_name="Synthetic browser", device_type="web")
        topic = Topic.objects.create(code="checkpoint-secret", label="SECRET undisclosed choice")
        interest = ProfileInterest.objects.create(profile=self.source, topic=topic, is_public=False)
        entry = own_private_interest_choices(actor=self.source, request_id=self.req.pk)[0]
        record_private_interest_choice(actor=self.source, request_id=self.req.pk, interest_id=interest.pk,
                                       revision=entry["revision"], disposition="exclude")
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.target)
        client.cookies[DEVICE_COOKIE_NAME] = device
        path = reverse("account:merge-preparation")
        page = client.get(path)
        self.assertContains(page, "pas une identité commune")
        self.assertNotContains(page, topic.label)
        args = {"action":"review", "request_id":self.req.pk, "profile":self.target.pk}
        self.assertEqual(client.post(path, args).status_code, 403)
        csrf = client.cookies[settings.CSRF_COOKIE_NAME].value
        response = client.post(path, args, HTTP_X_CSRFTOKEN=csrf)
        self.assertContains(response, "Préparation examinée")
        self.assertContains(response, "sans confirmation finale")
        checkpoint = AccountMergeReviewCheckpoint.objects.get()
        for private in (topic.label, str(interest.pk), checkpoint.observation_fingerprint,
                        str(checkpoint.pk), "opaque_individual_claim_revision", "opaque_consent_epoch"):
            self.assertNotContains(response, private)
        self.assertFalse(self.plan()["execution_available"])
        client.force_login(self.source)
        client.cookies[DEVICE_COOKIE_NAME] = device
        self.assertNotContains(client.get(path), "Examiner les conséquences")
        csrf = client.cookies[settings.CSRF_COOKIE_NAME].value
        self.assertEqual(client.post(path, {**args, "profile":self.source.pk}, HTTP_X_CSRFTOKEN=csrf).status_code, 403)
        self.assertEqual(AccountMergeReviewCheckpoint.objects.count(), 1)


@skipUnless(connection.vendor == "postgresql", "PostgreSQL review checkpoint serialization")
class ConcurrentReviewCheckpointTests(TransactionTestCase):
    serialized_rollback = True

    def test_concurrent_same_review_checkpoint_is_idempotent(self):
        User = get_user_model()
        target = User.objects.create_user(username="review-race-target", password=PASSWORD)
        source = User.objects.create_user(username="review-race-source", password=PASSWORD)
        req = create_merge_request(actor=target, source_user_ids=[source.pk], password=PASSWORD)
        accept_merge_request(actor=source, request_id=req.pk, password=PASSWORD)
        barrier = Barrier(2)

        def review():
            close_old_connections()
            try:
                actor = User.objects.get(pk=target.pk)
                barrier.wait(timeout=10)
                return record_merge_review_checkpoint(actor=actor, request_id=req.pk).pk
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as executor:
            left, right = executor.submit(review), executor.submit(review)
            self.assertEqual(left.result(timeout=30), right.result(timeout=30))
        self.assertEqual(AccountMergeReviewCheckpoint.objects.filter(request=req).count(), 1)
