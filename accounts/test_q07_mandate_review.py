"""Synthetic advisory Q07 mandate review; no owner mutation or authority grant."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_mandate_review import review_existing_mandates
from accounts.merge_plan import build_merge_dry_run_plan, record_merge_review_checkpoint
from accounts.models import AccountMergeReviewCheckpoint
from activities.models import Activity
from authorization.models import AuthorityScope, Mandate, MandateStatus, Role
from groups.services import create_group
from notifications.models import Notification
from objectives.models import Dossier, Project
from organizations.services import create_organization

PASSWORD = "Synthetic-Q07-scope-review!"


class MandateReviewTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.source = User.objects.create_user(username="q07-scope-source", password=PASSWORD)
        self.target = User.objects.create_user(username="q07-scope-target", password=PASSWORD)
        self.other = User.objects.create_user(username="q07-scope-other", password=PASSWORD)
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        self.activity = Activity.objects.create(title="PRIVATE Activity", owner_profile=self.other, created_by=self.other)
        self.dossier = Dossier.objects.create(title="PRIVATE Dossier", owner_profile=self.other, created_by=self.other)
        self.project = Project.objects.create(title="PRIVATE Project", owner_profile=self.other, created_by=self.other)
        self.space = create_organization(creator=self.other, name="PRIVATE Space")
        self.group = create_group(actor=self.other, name="PRIVATE Group")

    def mandate(self, profile, scope, *, role=None, **kwargs):
        role = role or Role.objects.create(
            scope_type=scope, is_system=True, code=f"scope-{scope}-{Role.objects.count()}",
            name="PRIVATE synthetic role",
        )
        field = {AuthorityScope.PLATFORM: None, AuthorityScope.SPACE:"space",
                 AuthorityScope.GROUP:"group", AuthorityScope.ACTIVITY:"activity",
                 AuthorityScope.DOSSIER:"dossier", AuthorityScope.PROJECT:"project"}[scope]
        scope_kw = {field: getattr(self, field)} if field else {}
        return Mandate.objects.create(profile=profile, role=role, scope_type=scope, **scope_kw, **kwargs)

    def accept(self):
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)

    def plan(self, actor=None):
        return build_merge_dry_run_plan(actor=actor or self.target, request_id=self.req.pk)

    def records(self, at=None):
        return {r["source_mandate_id"]:r for r in review_existing_mandates(
            source_ids=[self.source.pk], target_id=self.target.pk, at=at)["records"]}

    def test_all_scopes_and_current_exact_counterparts_only(self):
        for scope in AuthorityScope:
            source = self.mandate(self.source, scope)
            target = self.mandate(self.target, scope, role=source.role)
            record = self.records()[str(source.pk)]
            self.assertEqual(record["current_target_counterpart"], str(target.pk))
            self.assertEqual(record["disposition"],
                "suspend_platform_owner_review" if scope == AuthorityScope.PLATFORM else
                "retain_existing_target_mandate_unchanged")
            self.assertFalse(record["source_transfer_authorized"])
        source = self.mandate(self.source, AuthorityScope.ACTIVITY)
        self.mandate(self.target, AuthorityScope.ACTIVITY)
        self.assertEqual(self.records()[str(source.pk)]["disposition"], "suspend_owner_policy_review")

    def test_noncurrent_and_revoked_target_are_not_reactivated(self):
        now = timezone.now()
        source = self.mandate(self.source, AuthorityScope.ACTIVITY)
        target = self.mandate(self.target, AuthorityScope.ACTIVITY, role=source.role,
                              status=MandateStatus.REVOKED, revoked_at=now)
        self.assertIsNone(self.records(now)[str(source.pk)]["current_target_counterpart"])
        self.assertEqual(self.records(now)[str(source.pk)]["disposition"], "suspend_owner_policy_review")
        source.status, source.revoked_at = MandateStatus.REVOKED, now
        source.save()
        self.assertEqual(self.records(now)[str(source.pk)]["disposition"], "retain_history_no_reactivation")
        expired = self.mandate(self.source, AuthorityScope.DOSSIER, valid_until=now)
        self.assertEqual(self.records(now)[str(expired.pk)]["source_state"], "expired")
        future = self.mandate(self.source, AuthorityScope.PROJECT, valid_from=now+timedelta(days=1))
        self.assertEqual(self.records(now)[str(future.pk)]["disposition"], "suspend_noncurrent_owner_review")
        inactive = self.mandate(self.source, AuthorityScope.SPACE)
        inactive.role.is_active = False
        inactive.role.save()
        self.assertEqual(self.records(now)[str(inactive.pk)]["source_state"], "not_current")
        self.assertEqual(target.status, MandateStatus.REVOKED)

    def test_opaque_preparation_checkpoint_revisions_and_no_mutation(self):
        source = self.mandate(self.source, AuthorityScope.DOSSIER)
        target = self.mandate(self.target, AuthorityScope.DOSSIER, role=source.role)
        with self.assertRaises(ValidationError):
            self.plan()
        self.accept()
        def snapshot():
            return list(Mandate.objects.order_by("pk").values()), Notification.objects.count()
        before = snapshot()
        old = AccountMergeReviewCheckpoint.objects.create(
            request=self.req, sequence=1, schema_version=7, observation_fingerprint="a"*64)
        observation = self.plan()["mandate_owner_observation"]
        self.assertEqual(set(observation), {"scope_complete", "opaque_revision"})
        for actor in (self.source, self.other):
            with self.assertRaises(PermissionDenied):
                self.plan(actor)
        first = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual((first.schema_version, first.sequence), (13, 2))
        self.assertEqual(record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk).pk, first.pk)
        for actor in (self.source, self.target, self.other):
            api = APIClient()
            api.force_authenticate(user=actor)
            response = api.get("/api/v1/accounts/account/merge/preparation/")
            self.assertEqual(response.status_code, 200)
            for value in (source.pk, target.pk, self.dossier.pk, source.role_id, "PRIVATE", observation["opaque_revision"]):
                self.assertNotIn(str(value), str(response.json()))
        self.assertEqual(snapshot(), before)
        target.status, target.revoked_at = MandateStatus.REVOKED, timezone.now()
        target.save()
        after_owner = snapshot()
        revised = self.plan()
        self.assertNotEqual(observation, revised["mandate_owner_observation"])
        self.assertEqual(revised["mutations"], [])
        self.assertFalse(revised["execution_available"])
        self.assertFalse(revised["final_confirmation_available"])
        self.assertEqual(snapshot(), after_owner)
        self.assertEqual(record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk).sequence, 3)
        old.refresh_from_db()
        self.assertEqual((old.schema_version, old.observation_fingerprint), (7, "a"*64))

    def test_cap_is_explicit_and_does_not_report_partial_inventory(self):
        self.mandate(self.source, AuthorityScope.DOSSIER)
        self.accept()
        with patch("accounts.merge_mandate_review.MAX_MANDATES", 0):
            records = review_existing_mandates(source_ids=[self.source.pk], target_id=self.target.pk)
            self.assertEqual(records, {"scope_complete":False,"records":[],"observations":[]})
            plan = self.plan()
            self.assertFalse(plan["mandate_owner_observation"]["scope_complete"])
            self.assertIn("mandate_owner_scope_incomplete", plan["unresolved_owner_decisions"])
            self.assertFalse(plan["execution_available"])
