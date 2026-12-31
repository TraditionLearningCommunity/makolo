"""Selective candidate evidence references and existing Trust owner flow."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.device_accounts import DEVICE_COOKIE_NAME, _hash_device_key
from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_identity_evidence import (
    own_identity_evidence, record_identity_evidence_choice, request_own_individual_verification,
)
from accounts.merge_plan import build_merge_dry_run_plan, record_merge_review_checkpoint
from accounts.models import AccountMergeIdentityEvidenceChoice, AccountMergeReviewCheckpoint, UserDevice
from authorization.constants import PermissionCode
from authorization.models import AuthorityScope, Mandate, Permission, Role, RolePermission
from notifications.models import Notification
from trust.models import VerificationClaim, VerificationClaimType, VerificationDisclosure, VerificationStatus, TrustEvidence
from trust.services import request_verification, decide_verification, revoke_verification

PASSWORD = "Synthetic-Q07-proof-offer!"
DEVICE = "q07-proof-offer-browser"


class IdentityEvidenceTests(TestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.source, self.target, self.reviewer, self.outside = [
            User.objects.create_user(username=f"q07-proof-offer-{name}", password=PASSWORD)
            for name in ("source", "target", "reviewer", "outside")]
        for user in (self.source, self.target):
            UserDevice.objects.create(user=user, device_key_hash=_hash_device_key(DEVICE),
                                      device_name="Synthetic browser", device_type="web")
        permission, _ = Permission.objects.get_or_create(code=PermissionCode.PLATFORM_TRUST_REVIEW,
            defaults={"name":"Trust reviewer", "scope_type":AuthorityScope.PLATFORM, "domain":"trust"})
        role = Role.objects.create(scope_type=AuthorityScope.PLATFORM, is_system=True,
                                   code="synthetic-q07-trust-reviewer", name="Reviewer")
        RolePermission.objects.create(role=role, permission=permission)
        Mandate.objects.create(profile=self.reviewer, role=role, scope_type=AuthorityScope.PLATFORM)
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)

    def consent(self):
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)

    def projection(self, actor=None):
        return own_identity_evidence(actor=actor or self.source, request_id=self.req.pk)

    def plan(self):
        return build_merge_dry_run_plan(actor=self.target, request_id=self.req.pk)

    def request(self, actor=None, revision=None):
        actor = actor or self.source
        return request_own_individual_verification(actor=actor, request_id=self.req.pk,
            revision=revision if revision is not None else self.projection(actor)["request_revision"])

    def offer(self, claim, *, actor=None, disposition="offer", revision=None):
        actor = actor or self.source
        return record_identity_evidence_choice(actor=actor, request_id=self.req.pk,
            claim_id=claim.pk, revision=revision if revision is not None else self.projection(actor)["claims"][0]["revision"],
            disposition=disposition)

    def verified(self, actor=None, expires=None):
        claim = self.request(actor)
        return decide_verification(claim=claim, actor=self.reviewer, verified=True,
                                   reason_code="fixture", private_note="PRIVATE review note", valid_until=expires)

    def test_explicit_individual_request_and_independent_existing_owner_review(self):
        with self.assertRaises(ValidationError):
            self.projection()
        self.consent()
        before = Notification.objects.count(), TrustEvidence.objects.count(), Mandate.objects.count()
        initial = self.projection()
        self.assertTrue(initial["can_request_individual"])
        self.assertEqual(VerificationClaim.objects.count(), 0)
        self.assertEqual(self.projection(), initial)
        claim = self.request(revision=initial["request_revision"])
        self.assertEqual(claim.subject_profile_id, self.source.pk)
        self.assertEqual(claim.disclosure, VerificationDisclosure.PRIVATE)
        self.assertEqual(claim.status, VerificationStatus.REQUESTED)
        self.assertTrue(self.projection()["individual_pending"])
        self.assertFalse(self.projection()["can_request_individual"])
        with self.assertRaises(ValidationError):
            self.request(revision=initial["request_revision"])
        for actor in (self.source, self.target, self.outside):
            with self.assertRaises(PermissionDenied):
                decide_verification(claim=claim, actor=actor, verified=True)
        claim = decide_verification(claim=claim, actor=self.reviewer, verified=True, reason_code="fixture")
        self.assertEqual(claim.reviewed_by_id, self.reviewer.pk)
        self.assertEqual(self.projection()["claims"][0]["claim_id"], claim.pk)
        self.assertEqual(self.projection(self.target)["claims"], [])
        self.assertTrue(self.projection(self.target)["can_request_individual"])
        # Existing Trust lifecycle notifications are legitimate, confined to
        # the Profile requesting its individual verification. No Q07 relation
        # notification or document sharing is introduced.
        self.assertEqual(Notification.objects.count(), before[0] + 2)
        self.assertEqual(set(Notification.objects.values_list("recipient_id", flat=True)), {self.source.pk})
        self.assertEqual((TrustEvidence.objects.count(), Mandate.objects.count()), before[1:])
        self.assertFalse(self.plan()["identity"]["common_person_established"])

    def test_selective_offer_withdraw_and_no_cross_account_reference(self):
        self.consent()
        claim = self.verified()
        target_claim = self.verified(self.target)
        other = request_verification(actor=self.outside, subject_profile=self.outside,
                                     claim_type=VerificationClaimType.PROFILE_IDENTITY)
        decide_verification(claim=other, actor=self.reviewer, verified=True)
        token = self.projection()["claims"][0]["revision"]
        for invalid_actor, invalid_claim in ((self.target, claim), (self.source, target_claim), (self.source, other)):
            with self.assertRaises(PermissionDenied):
                self.offer(invalid_claim, actor=invalid_actor, revision=token)
        with self.assertRaises(PermissionDenied):
            self.projection(self.outside)
        original_state = list(VerificationClaim.objects.order_by("pk").values())
        notification_count = Notification.objects.count()
        first = self.offer(claim, revision=token)
        self.assertEqual(self.projection()["claims"][0]["disposition"], "offer")
        self.assertIsNone(self.projection(self.target)["claims"][0]["disposition"])
        self.assertEqual(self.offer(claim).pk, first.pk)
        with self.assertRaises(ValidationError):
            self.offer(claim, revision=token, disposition="withdraw")
        second = self.offer(claim, disposition="withdraw")
        self.assertEqual(second.sequence, 2)
        self.assertEqual(list(VerificationClaim.objects.order_by("pk").values()), original_state)
        self.assertEqual(TrustEvidence.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), notification_count)
        self.assertEqual(set(self.plan()["identity_evidence_observation"]), {"scope_complete", "opaque_revision"})
        self.assertFalse(self.plan()["execution_available"])
        self.assertEqual(self.plan()["mutations"], [])
        with self.assertRaises(ValidationError):
            first.save()
        with self.assertRaises(ValidationError):
            first.delete()

    def test_stale_reconsent_expiry_revocation_and_history(self):
        self.consent()
        expires = timezone.now() + timedelta(days=1)
        claim = self.verified(expires=expires)
        first = self.offer(claim)
        before = self.plan()["identity_evidence_observation"]
        stale = self.projection()["claims"][0]["revision"]
        self.consent()
        self.assertIsNone(self.projection()["claims"][0]["disposition"])
        with self.assertRaises(ValidationError):
            self.offer(claim, revision=stale)
        self.offer(claim)
        with patch("accounts.merge_identity_evidence.timezone.now", return_value=expires):
            self.assertEqual(self.projection()["claims"], [])
            self.assertNotEqual(before, self.plan()["identity_evidence_observation"])
        before_revocation = self.plan()["identity_evidence_observation"]
        revoke_verification(claim=claim, actor=self.reviewer, reason_code="fixture")
        self.assertEqual(self.projection()["claims"], [])
        with self.assertRaises(PermissionDenied):
            self.offer(claim, revision=stale)
        self.assertNotEqual(before_revocation, self.plan()["identity_evidence_observation"])
        first.refresh_from_db()
        self.assertEqual(first.disposition, "offer")
        self.assertEqual(AccountMergeIdentityEvidenceChoice.objects.count(), 2)

    def test_checkpoint_and_cap_are_internal(self):
        self.consent()
        claim = self.verified()
        old = AccountMergeReviewCheckpoint.objects.create(request=self.req, sequence=1,
             schema_version=9, observation_fingerprint="a"*64)
        first = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual((first.schema_version, first.sequence), (11, 2))
        self.offer(claim)
        new = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual(new.sequence, 3)
        self.assertNotEqual(first.observation_fingerprint, new.observation_fingerprint)
        old.refresh_from_db()
        self.assertEqual((old.schema_version, old.observation_fingerprint), (9, "a"*64))
        with patch("accounts.merge_identity_evidence.MAX_CLAIMS", 0):
            with self.assertRaises(ValidationError):
                self.projection()
            plan = self.plan()
            self.assertFalse(plan["identity_evidence_observation"]["scope_complete"])
            self.assertIn("identity_evidence_scope_incomplete", plan["unresolved_owner_decisions"])

    def test_web_explicit_choices_and_private_offer(self):
        self.consent()
        url = reverse("account:merge-preparation")
        client = Client()
        client.force_login(self.source)
        client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        self.assertContains(client.get(url), "Demander une vérification individuelle privée")
        data = {"profile": self.source.pk, "request_id": self.req.pk,
                "action": "identity-individual-request", "revision": self.projection()["request_revision"]}
        self.assertEqual(client.post(url, data).status_code, 302)
        claim = VerificationClaim.objects.get(subject_profile=self.source)
        claim = decide_verification(claim=claim, actor=self.reviewer, verified=True, private_note="PRIVATE owner note")
        self.assertContains(client.get(url), str(claim.pk))
        data.update(action="identity-evidence", claim_id=claim.pk, disposition="offer",
                    revision=self.projection()["claims"][0]["revision"])
        self.assertEqual(client.post(url, data).status_code, 302)
        self.assertContains(client.get(url), 'value="offer" required checked')
        target = Client()
        target.force_login(self.target)
        target.cookies[DEVICE_COOKIE_NAME] = DEVICE
        self.assertNotContains(target.get(url), str(claim.pk))
        self.assertNotContains(target.get(url), "PRIVATE owner note")
        for actor in (self.source, self.target, self.outside):
            api = APIClient()
            api.force_authenticate(user=actor)
            response = api.get("/api/v1/accounts/account/merge/preparation/")
            self.assertEqual(response.status_code, 200)
            self.assertNotIn(str(claim.pk), str(response.json()))
            self.assertNotIn("opaque_revision", str(response.json()))
        client.cookies.pop(DEVICE_COOKIE_NAME)
        self.assertEqual(client.post(url, data).status_code, 403)
