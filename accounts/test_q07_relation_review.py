"""Exact independent relation-review audience and decision, synthetic only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from importlib import import_module
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.device_accounts import DEVICE_COOKIE_NAME, _hash_device_key
from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_identity_declarations import own_identity_declaration, record_identity_declaration
from accounts.merge_identity_evidence import own_identity_evidence, record_identity_evidence_choice
from accounts.merge_plan import build_merge_dry_run_plan, record_merge_review_checkpoint
from accounts.merge_relation_review import (
    can_review_account_relation, own_relation_review, propose_relation_review,
    record_relation_audience, record_relation_decision, reviewer_relation_review,
)
from accounts.models import (
    AccountMergeRelationDecision, AccountMergeRelationReview, AccountMergeReviewCheckpoint, UserDevice,
)
from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import Mandate, RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import can, effective_permission_codes
from notifications.models import Notification
from trust.models import VerificationClaimType
from trust.services import request_verification, decide_verification, revoke_verification

PASSWORD = "Synthetic-Relation-Review!"
DEVICE = "q07-relation-review-device"


class RelationReviewTests(TestCase):
    def setUp(self):
        cache.clear()
        # Same definition as data migration; no mandate seeded.
        import_module("authorization.migrations.0020_account_relation_review_capability").define_relation_review(apps, None)
        User = get_user_model()
        self.source, self.target, self.reviewer, self.outside = [
            User.objects.create_user(username=f"q07-relation-{name}", password=PASSWORD)
            for name in ("source", "target", "reviewer", "outside")]
        self.staff = User.objects.create_user(username="q07-relation-staff", password=PASSWORD,
                                              is_staff=True, is_superuser=True)
        for user in (self.source, self.target):
            UserDevice.objects.create(user=user, device_key_hash=_hash_device_key(DEVICE),
                                      device_name="Synthetic browser", device_type="web")
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)
        self.assertFalse(can_review_account_relation(self.reviewer))
        self.mandate = grant_platform_role(profile=self.reviewer, role=SystemRoleCode.ACCOUNT_RELATION_REVIEWER,
                                           granted_by=self.staff, source="synthetic-fixture")

    def own(self, actor=None):
        return own_relation_review(actor=actor or self.source, request_id=self.req.pk)

    def propose(self, actor=None, reviewer=None):
        actor = actor or self.source
        return propose_relation_review(actor=actor, request_id=self.req.pk, reviewer_id=(reviewer or self.reviewer).pk,
                                       revision=self.own(actor)["proposal_revision"])

    def approve(self, actor, disposition="approve", revision=None):
        own = self.own(actor)
        return record_relation_audience(actor=actor, request_id=self.req.pk, review_id=own["review_id"],
            revision=revision or own["choice_revision"], disposition=disposition)

    def view(self, review, actor=None):
        return reviewer_relation_review(actor=actor or self.reviewer, review_id=review.pk)

    def decide(self, review, disposition, revision=None, actor=None):
        return record_relation_decision(actor=actor or self.reviewer, review_id=review.pk,
             disposition=disposition, revision=revision or self.view(review, actor)["revision"])

    def plan(self):
        return build_merge_dry_run_plan(actor=self.target, request_id=self.req.pk)

    def test_dedicated_capability_no_staff_or_participant_override(self):
        self.assertEqual(set(RolePermission.objects.filter(permission__code=PermissionCode.ACCOUNT_RELATION_REVIEW)
                            .values_list("role__code", flat=True)), {SystemRoleCode.ACCOUNT_RELATION_REVIEWER})
        self.assertFalse(can_review_account_relation(self.staff))
        self.assertFalse(can(self.staff, PermissionCode.ACCOUNT_RELATION_REVIEW))
        self.assertNotIn(PermissionCode.ACCOUNT_RELATION_REVIEW, effective_permission_codes(self.staff))
        grant_platform_role(profile=self.outside, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=self.staff)
        self.assertFalse(can_review_account_relation(self.outside))
        self.assertFalse(can(self.outside, PermissionCode.ACCOUNT_RELATION_REVIEW))
        self.assertNotIn(PermissionCode.ACCOUNT_RELATION_REVIEW, effective_permission_codes(self.outside))
        self.assertTrue(can(self.reviewer, PermissionCode.ACCOUNT_RELATION_REVIEW))
        for reviewer in (self.staff, self.outside):
            with self.assertRaises(PermissionDenied):
                self.propose(reviewer=reviewer)
        grant_platform_role(profile=self.source, role=SystemRoleCode.ACCOUNT_RELATION_REVIEWER, granted_by=self.staff)
        with self.assertRaises(PermissionDenied):
            self.propose(reviewer=self.source)
        review = self.propose()
        self.approve(self.source)
        self.approve(self.target)
        grant_platform_role(profile=self.outside, role=SystemRoleCode.ACCOUNT_RELATION_REVIEWER, granted_by=self.staff)
        self.assertTrue(can_review_account_relation(self.outside))
        for actor in (self.source, self.target, self.staff, self.outside):
            with self.assertRaises(PermissionDenied):
                self.view(review, actor)
            with self.assertRaises(PermissionDenied):
                self.decide(review, "accepted", revision="fake", actor=actor)

    def test_scope_actual_choice_audience_independence_and_decision_history(self):
        claim = request_verification(actor=self.source, subject_profile=self.source,
                                     claim_type=VerificationClaimType.PROFILE_IDENTITY)
        claim = decide_verification(claim=claim, actor=self.staff, verified=True,
                                    private_note="PRIVATE owner review note")
        options = own_identity_evidence(actor=self.source, request_id=self.req.pk)
        record_identity_evidence_choice(actor=self.source, request_id=self.req.pk, claim_id=claim.pk,
                                        revision=options["claims"][0]["revision"], disposition="offer")
        record_identity_declaration(actor=self.source, request_id=self.req.pk,
            revision=own_identity_declaration(actor=self.source, request_id=self.req.pk)["revision"],
            disposition="declare_common")
        before = Notification.objects.count(), Mandate.objects.count()
        review = self.propose()
        with self.assertRaises(PermissionDenied):
            self.view(review)
        self.approve(self.source)
        with self.assertRaises(PermissionDenied):
            self.view(review)
        self.assertIsNone(self.own(self.target)["disposition"])
        self.approve(self.target)
        observed = self.view(review)
        materials = {entry["username"]: entry for entry in observed["materials"]}
        self.assertEqual(materials[self.source.username]["declaration"], "declare_common")
        self.assertEqual(len(materials[self.source.username]["individual_results"]), 1)
        self.assertNotIn(str(claim.pk), str(observed))
        self.assertNotIn("PRIVATE", str(observed))
        with patch("accounts.merge_relation_review.MAX_CLAIMS", 0):
            with self.assertRaises(PermissionDenied):
                self.view(review)
        self.assertEqual(materials[self.target.username]["individual_results"], [])
        first = self.decide(review, "accepted")
        self.assertEqual(self.decide(review, "accepted").pk, first.pk)
        with self.assertRaises(ValidationError):
            self.decide(review, "insufficient", observed["revision"])
        self.assertEqual(self.own(self.target)["decision"], "accepted")
        plan = self.plan()
        self.assertFalse(plan["identity"]["common_person_established"])
        self.assertFalse(plan["execution_available"])
        self.assertEqual(plan["mutations"], [])
        self.assertEqual(set(plan["relation_review_observation"]), {"opaque_revision"})
        second = self.decide(review, "withdraw")
        self.assertEqual(second.sequence, 2)
        self.assertEqual(self.own(self.source)["decision"], "withdraw")
        with self.assertRaises(ValidationError):
            first.save()
        self.assertEqual((Notification.objects.count(), Mandate.objects.count()), before)

    def test_audience_and_role_revocation_stale_decisions(self):
        review = self.propose()
        self.approve(self.source)
        self.approve(self.target)
        self.decide(review, "accepted")
        old = self.view(review)["revision"]
        self.approve(self.source, "withdraw")
        self.assertIsNone(self.own(self.target)["decision"])
        with self.assertRaises(PermissionDenied):
            self.view(review)
        self.approve(self.source)
        self.assertIsNone(self.view(review)["decision"])
        with self.assertRaises(ValidationError):
            self.decide(review, "accepted", old)
        self.decide(review, "insufficient")
        self.mandate.revoked_at = timezone.now()
        self.mandate.status = "revoked"
        self.mandate.save()
        self.assertTrue(self.own(self.target)["stale"])
        with self.assertRaises(PermissionDenied):
            self.view(review)
        with self.assertRaises(PermissionDenied):
            self.decide(review, "accepted", old)
        self.assertEqual(AccountMergeRelationDecision.objects.filter(review=review).count(), 2)

    def test_claim_revocation_or_consent_change_stales_exact_review(self):
        claim = request_verification(actor=self.source, subject_profile=self.source,
                                     claim_type=VerificationClaimType.PROFILE_IDENTITY)
        claim = decide_verification(claim=claim, actor=self.staff, verified=True,
                                    valid_until=timezone.now()+timedelta(days=1))
        record_identity_evidence_choice(actor=self.source, request_id=self.req.pk, claim_id=claim.pk,
            revision=own_identity_evidence(actor=self.source, request_id=self.req.pk)["claims"][0]["revision"],
            disposition="offer")
        old = AccountMergeReviewCheckpoint.objects.create(request=self.req, sequence=1,
            schema_version=10, observation_fingerprint="a"*64)
        first = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual((first.schema_version, first.sequence), (14, 2))
        review = self.propose()
        self.approve(self.source)
        self.approve(self.target)
        recorded = self.decide(review, "accepted")
        prior = self.plan()["relation_review_observation"]
        revoke_verification(claim=claim, actor=self.staff, reason_code="fixture")
        self.assertTrue(self.own()["stale"])
        self.assertNotEqual(self.plan()["relation_review_observation"], prior)
        with self.assertRaises(PermissionDenied):
            self.view(review)
        newer = self.propose()
        self.assertNotEqual(newer.pk, review.pk)
        self.approve(self.source)
        self.approve(self.target)
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)
        self.assertTrue(self.own()["stale"])
        with self.assertRaises(PermissionDenied):
            self.view(newer)
        old.refresh_from_db()
        self.assertEqual((old.schema_version, old.observation_fingerprint), (10, "a"*64))
        recorded.refresh_from_db()
        self.assertEqual(recorded.disposition, "accepted")

    def test_web_audience_and_reviewer_page(self):
        source_client = Client()
        source_client.force_login(self.source)
        source_client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        path = reverse("account:merge-preparation")
        data = {"action":"relation-propose", "profile":self.source.pk, "request_id":self.req.pk,
                "reviewer_id":self.reviewer.pk, "revision":self.own()["proposal_revision"]}
        self.assertEqual(source_client.post(path, data).status_code, 302)
        review = self.req.relation_reviews.get()
        reviewer = Client()
        reviewer.force_login(self.reviewer)
        reviewer_url = reverse("account:relation-review", kwargs={"review_id":review.pk})
        self.assertEqual(reviewer.get(reviewer_url).status_code, 403)
        self.assertNotContains(reviewer.get(reverse("account:relation-reviews")), str(review.pk))
        for participant in (self.source, self.target):
            client = Client()
            client.force_login(participant)
            client.cookies[DEVICE_COOKIE_NAME] = DEVICE
            state = self.own(participant)
            self.assertEqual(client.post(path, {"action":"relation-audience","profile":participant.pk,
                "request_id":self.req.pk,"review_id":review.pk,"revision":state["choice_revision"],
                "disposition":"approve"}).status_code, 302)
        self.assertContains(reviewer.get(reviewer_url), self.source.username)
        self.assertContains(reviewer.get(reverse("account:relation-reviews")), str(review.pk))
        self.assertEqual(reviewer.post(reviewer_url, {"profile":self.reviewer.pk,
            "revision":self.view(review)["revision"], "disposition":"accepted"}).status_code, 302)
        self.assertContains(source_client.get(path), "Le validateur a accepté les éléments présentés")
        api = APIClient()
        api.force_authenticate(user=self.target)
        response = api.get("/api/v1/accounts/account/merge/preparation/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(str(review.pk), str(response.json()))
        self.assertNotIn("opaque_revision", str(response.json()))
        stranger = Client()
        stranger.force_login(self.staff)
        self.assertEqual(stranger.get(reviewer_url).status_code, 403)
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)
        self.assertEqual(reviewer.get(reviewer_url).status_code, 403)


    def test_reviewer_queue_reaches_authorized_review_despite_many_hidden_proposals(self):
        visible = self.propose()
        self.approve(self.source)
        self.approve(self.target)
        User = get_user_model()
        source = User.objects.create_user(username="q07-hidden-queue-source", password=PASSWORD)
        target = User.objects.create_user(username="q07-hidden-queue-target", password=PASSWORD)
        request = create_merge_request(actor=target, source_user_ids=[source.pk], password=PASSWORD)
        accept_merge_request(actor=source, request_id=request.pk, password=PASSWORD)
        proposer = request.participants.get(user=source)
        # Historical and unconsented proposals are legitimate candidate rows,
        # but none may block discovery of an actually authorized review.
        hidden = AccountMergeRelationReview.objects.bulk_create([
            AccountMergeRelationReview(request=request, proposer=proposer, reviewer=self.reviewer,
                sequence=i, scope_fingerprint="a" * 64) for i in range(1, 52)
        ])
        reviewer = Client()
        reviewer.force_login(self.reviewer)
        path = reverse("account:relation-reviews")
        response = reviewer.get(path)
        visible_url = reverse("account:relation-review", kwargs={"review_id": visible.pk})
        self.assertContains(response, f'href="{visible_url}"')
        self.assertNotContains(response, source.username)
        self.assertNotContains(response, target.username)
        for review in hidden:
            self.assertNotContains(response, str(review.pk))
        self.assertEqual(reviewer.get(reverse("account:relation-review", kwargs={"review_id": hidden[-1].pk})).status_code, 403)
        self.assertContains(reviewer.get(visible_url), self.source.username)
        self.assertEqual(reviewer.post(visible_url, {"profile":self.reviewer.pk,
            "revision":self.view(visible)["revision"], "disposition":"accepted"}).status_code, 302)
        self.assertEqual(visible.decisions.get().disposition, "accepted")
        self.assertFalse(self.plan()["execution_available"])

    def test_reviewer_queue_paginates_current_scopes_and_rechecks_revocations(self):
        def authorized_pair(index):
            User = get_user_model()
            source = User.objects.create_user(username=f"queue-source-{index}", password=PASSWORD)
            target = User.objects.create_user(username=f"queue-target-{index}", password=PASSWORD)
            request = create_merge_request(actor=target, source_user_ids=[source.pk], password=PASSWORD)
            accept_merge_request(actor=source, request_id=request.pk, password=PASSWORD)
            scope = own_relation_review(actor=source, request_id=request.pk)
            review = propose_relation_review(actor=source, request_id=request.pk, reviewer_id=self.reviewer.pk,
                revision=scope["proposal_revision"])
            for actor in (source, target):
                option = own_relation_review(actor=actor, request_id=request.pk)
                record_relation_audience(actor=actor, request_id=request.pk, review_id=review.pk,
                    revision=option["choice_revision"], disposition="approve")
            return source, target, request, review

        rows = [authorized_pair(index) for index in range(5)]
        # Latest audience withdrawal must remove the row before pagination.
        source, _, req, withdrawn = rows[-1]
        option = own_relation_review(actor=source, request_id=req.pk)
        record_relation_audience(actor=source, request_id=req.pk, review_id=withdrawn.pk,
            revision=option["choice_revision"], disposition="withdraw")
        # Current stored audience can still be stale when consent changes;
        # canonical reviewer validation remains indispensable after prefilter.
        source, _, req, stale = rows[-2]
        accept_merge_request(actor=source, request_id=req.pk, password=PASSWORD)
        reviewer = Client()
        reviewer.force_login(self.reviewer)
        path = reverse("account:relation-reviews")
        with patch("accounts.relation_review_web.MAX_REVIEWS", 2):
            first = reviewer.get(path)
            self.assertEqual(first.status_code, 200)
            self.assertNotContains(first, str(withdrawn.pk))
            self.assertNotContains(first, str(stale.pk))
            # One stale candidate occupies the coarse page, so the list is
            # honestly partial but the current authorized item stays usable.
            self.assertContains(first, str(rows[2][3].pk))
            self.assertNotContains(first, str(rows[1][3].pk))
            next_cursor = first.context["next_cursor"]
            self.assertTrue(next_cursor)
            self.assertContains(first, "Examens suivants")
            second = reviewer.get(path, {"cursor":next_cursor})
            self.assertEqual(second.status_code, 200)
            for item in rows[:2]:
                self.assertContains(second, str(item[3].pk))
            for item in rows[2:]:
                self.assertNotContains(second, str(item[3].pk))
            self.assertIsNone(second.context["next_cursor"])
            self.assertContains(second, "Examens précédents")
            foreign_reviewer = Client()
            grant_platform_role(profile=self.outside, role=SystemRoleCode.ACCOUNT_RELATION_REVIEWER, granted_by=self.staff)
            foreign_reviewer.force_login(self.outside)
            self.assertEqual(foreign_reviewer.get(path, {"cursor":next_cursor}).status_code, 400)
            # Revocation between page navigation and decision never carries authority.
            self.mandate.revoked_at = timezone.now()
            self.mandate.status = "revoked"
            self.mandate.save(update_fields=["status", "revoked_at", "updated_at"])
            self.assertEqual(reviewer.get(path, {"cursor":next_cursor}).status_code, 403)
            self.assertEqual(reviewer.get(reverse("account:relation-review", kwargs={"review_id": rows[0][3].pk})).status_code, 403)


@skipUnless(connection.vendor == "postgresql", "Verrous PostgreSQL requis.")
class RelationReviewConcurrencyTests(TransactionTestCase):
    serialized_rollback = True

    def test_same_revision_two_reviewer_decisions_one_write(self):
        import_module("authorization.migrations.0020_account_relation_review_capability").define_relation_review(apps, None)
        User = get_user_model()
        source, target, reviewer = [User.objects.create_user(
            username=f"q07-relation-concurrent-{name}", password=PASSWORD)
            for name in ("source", "target", "reviewer")]
        grant_platform_role(profile=reviewer, role=SystemRoleCode.ACCOUNT_RELATION_REVIEWER, source="synthetic-fixture")
        req = create_merge_request(actor=target, source_user_ids=[source.pk], password=PASSWORD)
        accept_merge_request(actor=source, request_id=req.pk, password=PASSWORD)
        review = propose_relation_review(actor=source, request_id=req.pk, reviewer_id=reviewer.pk,
            revision=own_relation_review(actor=source, request_id=req.pk)["proposal_revision"])
        for actor in (source, target):
            state = own_relation_review(actor=actor, request_id=req.pk)
            record_relation_audience(actor=actor, request_id=req.pk, review_id=review.pk,
                                     revision=state["choice_revision"], disposition="approve")
        revision = reviewer_relation_review(actor=reviewer, review_id=review.pk)["revision"]
        barrier = Barrier(2)

        def submit(disposition):
            close_old_connections()
            try:
                actor = User.objects.get(pk=reviewer.pk)
                barrier.wait(timeout=10)
                record_relation_decision(actor=actor, review_id=review.pk, revision=revision,
                                         disposition=disposition)
                return "recorded"
            except ValidationError:
                return "stale"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(submit, ("accepted", "insufficient")))
        self.assertCountEqual(outcomes, ["recorded", "stale"])
        self.assertEqual(AccountMergeRelationDecision.objects.filter(review=review).count(), 1)
