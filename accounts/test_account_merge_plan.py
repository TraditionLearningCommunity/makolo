from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from accounts.merge_consents import accept_merge_request, create_merge_request, withdraw_merge_request
from accounts.merge_plan import build_merge_dry_run_plan
from accounts.models import UserProfile
from groups.models import GroupSnapshot, GroupSnapshotMember
from groups.services import add_member, create_group, create_snapshot
from sharing.models import PassportSnapshot
from sharing.passport import build_profile_passport
from sharing.passport_documents import issue_passport_snapshot
from topics.models import ProfileInterest, Topic

PASSWORD = "Synthetic-plan-password-2026!"


class MergeDryRunPlanTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.target = users.objects.create_user(username="plan-target", password=PASSWORD)
        self.source = users.objects.create_user(username="plan-source", password=PASSWORD, bio="SECRET-PRIVATE-BIO")
        self.other = users.objects.create_user(username="plan-other", password=PASSWORD)
        UserProfile.objects.create(user=self.source, public_profile=False, searchable=False)
        row = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        self.request_id = row.pk

    def accept(self):
        accept_merge_request(actor=self.source, request_id=self.request_id, password=PASSWORD)

    def plan(self, actor=None):
        return build_merge_dry_run_plan(actor=actor or self.target, request_id=self.request_id)

    def test_partial_plan_preserves_actual_owner_originals_and_target_rows(self):
        group = create_group(actor=self.source, name="SECRET-GROUP")
        add_member(actor=self.source, group=group, profile=self.source)
        snapshot = create_snapshot(actor=self.source, group=group, name="SECRET-SNAPSHOT")
        member = snapshot.members.get(profile=self.source)
        passport = issue_passport_snapshot(build_profile_passport(self.source, variant="public"))
        other_group = create_group(actor=self.other, name="Unrelated")
        unrelated = create_snapshot(actor=self.other, group=other_group)
        topic = Topic.objects.create(code="equal", label="SECRET-TOPIC")
        source_interest = ProfileInterest.objects.create(profile=self.source, topic=topic, is_public=False)
        target_interest = ProfileInterest.objects.create(profile=self.target, topic=topic, is_public=False)
        conflict = Topic.objects.create(code="conflict", label="Different")
        ProfileInterest.objects.create(profile=self.source, topic=conflict, is_public=False)
        ProfileInterest.objects.create(profile=self.target, topic=conflict, is_public=True)
        before = [list(model.objects.order_by("pk").values()) for model in (GroupSnapshot, GroupSnapshotMember, PassportSnapshot, ProfileInterest)]
        self.accept()
        plan = self.plan()
        self.assertEqual(plan, self.plan())
        self.assertFalse(plan["execution_available"])
        self.assertFalse(plan["final_confirmation_available"])
        self.assertEqual(plan["mutations"], [])
        self.assertIn("owner_transfer_policies", plan["unresolved_owner_decisions"])
        rows = {item["relation"]: item["records"] for item in plan["immutable_originals"]}
        for relation, item in (("groups.groupsnapshot.created_by", snapshot),
                               ("groups.groupsnapshotmember.profile", member),
                               ("sharing.passportsnapshot.profile", passport)):
            self.assertEqual(rows[relation], [{
                "record_id": str(item.pk), "original_actor_id": str(self.source.pk),
                "disposition": "retain_original_reference", "rewrite_authorized": False,
            }])
        self.assertNotIn(str(unrelated.pk), str(plan))
        self.assertNotIn("SECRET-", str(plan))
        compatible = {item["relation"]: item["records"] for item in plan["compatible_target_declarations"]}
        self.assertEqual(compatible["topics.profileinterest.profile"], [{
            "business_key": {"topic_id": str(topic.pk)},
            "target_record_id": str(target_interest.pk), "source_record_ids": [str(source_interest.pk)],
            "disposition": "retain_existing_target_declaration_unchanged",
            "source_disposition": "owner_review_required", "target_access": "not_assessed",
        }])
        self.assertEqual(before, [list(model.objects.order_by("pk").values()) for model in (GroupSnapshot, GroupSnapshotMember, PassportSnapshot, ProfileInterest)])
        for user in (self.target, self.source):
            user.refresh_from_db()
            self.assertTrue(user.is_active)
        new_group = create_group(actor=self.source, name="Another")
        create_snapshot(actor=self.source, group=new_group)
        self.assertNotEqual(plan["observation_fingerprint"], self.plan()["observation_fingerprint"])

    def test_refusal_and_cap(self):
        with self.assertRaises(ValidationError):
            self.plan()
        self.accept()
        with self.assertRaises(PermissionDenied):
            self.plan(self.source)
        with self.assertRaises(PermissionDenied):
            self.plan(self.other)
        group = create_group(actor=self.source, name="A")
        create_snapshot(actor=self.source, group=group)
        with patch("accounts.merge_plan.MAX_ROWS_PER_OWNER_RELATION", 0):
            result = self.plan()
        self.assertIn("historical_original_scope_incomplete", result["unresolved_owner_decisions"])
        self.assertEqual(result["immutable_originals"][0]["records"], [])
        withdraw_merge_request(actor=self.source, request_id=self.request_id)
        with self.assertRaises(ValidationError):
            self.plan()
