"""L7 cross-role integration: one Occurrence, independent owner permissions.

No switch between participant / organizer, and no Live without opt-in.
The server rechecks each Mandate after revocation, independent of Flutter.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from activities.models import Activity, Occurrence, OccurrenceStatus
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, revoke_mandate
from journeys.models import Journey, JourneyStatus, WorkflowKind


User = get_user_model()


class UnifiedOccurrenceCertificationTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            username="l7-organizer", email="l7-organizer@example.test",
        )
        self.viewer = User.objects.create_user(
            username="l7-multi", email="l7-multi@example.test",
        )
        self.outsider = User.objects.create_user(
            username="l7-outsider", email="l7-outsider@example.test",
        )
        self.activity = Activity.objects.create(
            owner_profile=self.organizer,
            created_by=self.organizer,
            title="Occurrence avec plusieurs obligations",
        )
        self.occurrence = Occurrence.objects.create(
            activity=self.activity,
            label="Session commune",
            start_at=timezone.now() - timedelta(minutes=5),
            end_at=timezone.now() + timedelta(hours=2),
            status=OccurrenceStatus.SCHEDULED,
            live_enabled=False,
        )
        self.journey = Journey.objects.create(
            initiated_by=self.viewer,
            beneficiary=self.viewer,
            activity=self.activity,
            occurrence=self.occurrence,
            workflow=WorkflowKind.REGISTRATION,
            status=JourneyStatus.CONFIRMED,
        )
        self.ops = grant_activity_role(
            profile=self.viewer,
            activity=self.activity,
            role=SystemRoleCode.ACTIVITY_OPERATIONS_MANAGER,
            granted_by=self.organizer,
        )
        self.scan = grant_activity_role(
            profile=self.viewer,
            activity=self.activity,
            role=SystemRoleCode.ACTIVITY_SCANNER,
            granted_by=self.organizer,
        )
        self.finance = grant_activity_role(
            profile=self.viewer,
            activity=self.activity,
            role=SystemRoleCode.ACTIVITY_FINANCE,
            granted_by=self.organizer,
        )
        self.day = (
            f"/api/v1/operations/occurrences/{self.occurrence.pk}/experience/day-of/"
        )
        self.live = (
            f"/api/v1/operations/occurrences/{self.occurrence.pk}/experience/live/"
        )
        self.finance_depth = (
            f"/api/v1/operations/occurrences/{self.occurrence.pk}"
            "/experience/insights/finance/"
        )

    def _read_day(self):
        self.client.force_login(self.viewer)
        result = self.client.get(self.day)
        self.assertEqual(result.status_code, 200)
        return result.json()["data"]

    def test_one_profile_is_participant_and_three_role_organizer_without_switch(self):
        data = self._read_day()
        self.assertTrue(data["relations"]["participant"])
        self.assertTrue(data["relations"]["organizer"])
        self.assertIn("participant", data["sections"])
        self.assertIn("organizer", data["sections"])
        self.assertEqual(data["presentation"]["role_switch_required"], False)
        self.assertEqual(data["context"]["viewer_profile_id"], str(self.viewer.pk))
        self.assertEqual(
            {"operations_manage", "scanner", "finance_view"}
            - set(data["capabilities"]),
            set(),
        )
        depth_kinds = {item["kind"] for item in data["depths"]}
        self.assertTrue({"scanner", "finance", "operator_queue"}.issubset(depth_kinds))
        self.assertEqual(Journey.objects.filter(pk=self.journey.pk).count(), 1)
        self.assertFalse(data["live"]["available"])
        self.assertNotIn("live", data["links"])
        self.assertEqual(self.client.get(self.live).status_code, 404)

    def test_revoking_one_mandate_does_not_erase_other_legitimate_work(self):
        self._read_day()
        revoke_mandate(mandate=self.finance, actor=self.organizer)
        result = self._read_day()
        self.assertNotIn("finance_view", result["capabilities"])
        self.assertNotIn("finance", {item["kind"] for item in result["depths"]})
        self.assertIn("scanner", result["capabilities"])
        self.assertIn("operations_manage", result["capabilities"])
        self.assertEqual(self.client.get(self.finance_depth).status_code, 404)
        revoke_mandate(mandate=self.scan, actor=self.organizer)
        result = self._read_day()
        self.assertNotIn("scanner", result["capabilities"])
        self.assertIn("operations_manage", result["capabilities"])
        revoke_mandate(mandate=self.ops, actor=self.organizer)
        # Participation continues independently after all organizer mandates end.
        result = self._read_day()
        self.assertTrue(result["relations"]["participant"])
        self.assertFalse(result["relations"]["organizer"])
        self.assertNotIn("organizer", result["sections"])

    def test_outsider_receives_no_profile_or_organizer_facts(self):
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(self.day).status_code, 404)
        self.assertEqual(self.client.get(self.live).status_code, 404)
        self.assertEqual(self.client.get(self.finance_depth).status_code, 404)
