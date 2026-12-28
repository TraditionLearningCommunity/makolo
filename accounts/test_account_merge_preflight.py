from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from accounts.merge_consents import accept_merge_request, create_merge_request, withdraw_merge_request
from accounts.merge_preflight import build_merge_preflight
from accounts.merge_indirect_inventory import INDIRECT_RULES
from goals.models import PersonalGoal, PersonalGoalType


PASSWORD = "Local-preflight-test-password-2026!"


class AccountMergePreflightTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.target = User.objects.create_user(username="dry-target", password=PASSWORD)
        self.source = User.objects.create_user(username="dry-source", password=PASSWORD)
        self.third = User.objects.create_user(username="dry-third", password=PASSWORD)
        self.outsider = User.objects.create_user(username="dry-outsider", password=PASSWORD)
        self.request = create_merge_request(
            actor=self.target,
            source_user_ids=[self.source.pk, self.third.pk],
            password=PASSWORD,
        )

    def accept_all(self):
        for member in (self.source, self.third):
            accept_merge_request(actor=member, request_id=self.request.pk, password=PASSWORD)

    def preflight(self, actor=None):
        return build_merge_preflight(actor=actor or self.target, request_id=self.request.pk)

    def goal(self, owner):
        return PersonalGoal.objects.create(
            profile=owner,
            goal_type=PersonalGoalType.JOURNEYS_COMPLETED,
            target_value=1,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 12, 31),
        )

    def test_all_consents_required_and_non_member_denied(self):
        with self.assertRaises(ValidationError):
            self.preflight()
        with self.assertRaises(PermissionDenied):
            self.preflight(self.outsider)
        self.accept_all()
        self.assertFalse(self.preflight()["execution_available"])
        with self.assertRaises(PermissionDenied):
            self.preflight(self.outsider)

    def test_exact_direct_counts_are_advisory_without_any_transfer(self):
        first = self.goal(self.source)
        second = self.goal(self.third)
        retained = self.goal(self.target)
        unrelated = self.goal(self.outsider)
        self.accept_all()
        report = self.preflight()
        self.assertEqual(report["source_count"], 2)
        self.assertEqual(report["unclassified"], [])
        self.assertTrue(report["indirect_review"])
        self.assertIn("owner_transfer_policies", report["blockers"])
        self.assertFalse(report["execution_available"])
        rows = {row["key"]: row for row in report["direct"]}
        self.assertEqual(rows["goals.personalgoal.profile"]["source_reference_count"], 2)
        self.assertEqual(report["references_by_owner"]["goals"], 2)
        self.assertNotIn("accounts.user.groups", rows)  # Through-table mirror.
        self.assertEqual(self.preflight(), report)
        self.goal(self.source)
        changed = self.preflight()
        self.assertNotEqual(changed["inventory_fingerprint"], report["inventory_fingerprint"])
        for goal, owner in (
            (first, self.source), (second, self.third),
            (retained, self.target), (unrelated, self.outsider),
        ):
            goal.refresh_from_db()
            self.assertEqual(goal.profile_id, owner.pk)
        for owner in (self.target, self.source, self.third):
            owner.refresh_from_db()
            self.assertTrue(owner.is_active)
        self.assertEqual(self.request.status, "open")

    def test_security_change_invalidates_preflight(self):
        self.accept_all()
        self.source.set_password("Local-changed-preflight-password-2026!")
        self.source.save(update_fields=["password"])
        with self.assertRaises(ValidationError):
            self.preflight()

    def test_withdrawal_blocks_preflight(self):
        self.accept_all()
        withdraw_merge_request(actor=self.source, request_id=self.request.pk)
        with self.assertRaises(ValidationError):
            self.preflight()

    def test_direct_django_privilege_blocks_preparation_even_without_staff(self):
        self.accept_all()
        self.source.user_permissions.add(Permission.objects.first())
        with self.assertRaises(ValidationError):
            self.preflight()
        self.source.user_permissions.clear()
        self.source.groups.add(Group.objects.create(name="technical-group"))
        with self.assertRaises(ValidationError):
            self.preflight()

    def test_indirect_schema_drift_changes_advisory_and_blocks(self):
        self.accept_all()
        report = self.preflight()
        self.assertEqual(report["version"], 2)
        self.assertEqual(report["unclassified_indirect"], [])
        self.assertEqual(report["stale_indirect_candidates"], [])
        self.assertIn("indirect_reference_closure", report["blockers"])
        self.assertNotIn("unclassified_indirect_references", report["blockers"])
        self.assertTrue(all(row["closure"] == "OWNER_REVIEW_REQUIRED" for row in report["indirect_review"]))
        updated = dict(INDIRECT_RULES)
        updated.pop(("accounts.user.metadata", "JSONField"))
        with patch.dict(INDIRECT_RULES, updated, clear=True):
            changed = self.preflight()
        self.assertNotEqual(changed["inventory_fingerprint"], report["inventory_fingerprint"])
        self.assertIn("unclassified_indirect_references", changed["blockers"])
        self.assertFalse(changed["execution_available"])

    def test_preflight_preserves_opaque_private_metadata_instead_of_copying(self):
        token_like_value = "synthetic-private-value-not-for-projection"
        sample = {"nested": [str(self.source.pk), token_like_value]}
        self.source.metadata = sample
        self.source.save(update_fields=["metadata"])
        self.accept_all()
        report = self.preflight()
        self.source.refresh_from_db()
        self.target.refresh_from_db()
        self.assertEqual(self.source.metadata, sample)
        self.assertNotEqual(self.target.metadata, sample)
        self.assertNotIn(token_like_value, str(report))
        self.assertIn("indirect_reference_closure", report["blockers"])
        self.assertFalse(report["execution_available"])
