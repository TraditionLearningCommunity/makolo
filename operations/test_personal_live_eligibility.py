"""Personal, combined, and Space occurrence eligibility through actual owner APIs."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from access.models import AccessUse, AccessStatus
from access.services import issue_access
from access.selectors import access_credential_is_presentable_to
from organizations.models import Organization
from organizations.api.space_work_projection import _occurrence_item, _activity_capability_sets
from activities.models import ActivityStatus, OccurrenceStatus, OccurrenceTimingKind
from activities.services import create_activity, create_occurrence, set_occurrence_live_enabled
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, revoke_mandate
from journeys.models import Journey, JourneyStatus, WorkflowKind

from .occurrence_live import occurrence_live_phase


class PersonalLiveEligibilityTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="personal-live-owner")
        self.participant = User.objects.create_user(username="personal-live-participant")
        self.outsider = User.objects.create_user(username="personal-live-outsider")
        self.activity = create_activity(
            created_by=self.owner, owner_profile=self.owner, title="Occurrence personnelle",
            status=ActivityStatus.PUBLISHED,
        )
        self.now = timezone.now()
        self.api = APIClient()

    def occurrence(self, status):
        occurrence = create_occurrence(activity=self.activity, timezone="Africa/Lubumbashi",
                                       start_at=self.now-timedelta(minutes=5), end_at=self.now+timedelta(hours=1),
                                       status=status)
        set_occurrence_live_enabled(occurrence=occurrence, actor=self.owner, enabled=True)
        occurrence.refresh_from_db()
        return occurrence

    def journey(self, occurrence, profile=None):
        profile = profile or self.participant
        return Journey.objects.create(initiated_by=profile, beneficiary=profile, activity=self.activity,
                                      occurrence=occurrence, workflow=WorkflowKind.REGISTRATION,
                                      status=JourneyStatus.CONFIRMED)

    def common(self, occurrence, surface):
        return reverse("operations_api:occurrence-experience-" + surface, kwargs={"occurrence_id": occurrence.pk})

    def test_draft_is_not_jour_j_or_live_even_with_timestamps_opt_in_and_mandate(self):
        occurrence = self.occurrence(OccurrenceStatus.DRAFT)
        self.journey(occurrence)  # historical inconsistent relation cannot publish a draft.
        grant_activity_role(profile=self.owner, activity=self.activity, role=SystemRoleCode.ACTIVITY_OPERATIONS_MANAGER)
        self.api.force_authenticate(self.owner)
        self.assertEqual(occurrence_live_phase(occurrence, now=self.now), "before")
        self.assertEqual(self.api.get(self.common(occurrence, "day-of")).status_code, 404)
        self.assertEqual(self.api.get(self.common(occurrence, "live")).status_code, 404)
        scanner = self.api.get(f"/api/v1/scanner/occurrences/{occurrence.pk}/context/")
        self.assertEqual(scanner.status_code, 200)
        self.assertNotIn("scan", scanner.json()["data"]["capabilities"])
        self.assertNotIn("day_of", scanner.json()["data"]["links"])
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("core:participant-occurrence-day-of", args=[occurrence.pk])).status_code, 404)
        self.api.force_authenticate(self.participant)
        self.assertEqual(self.api.get(f"/api/v1/me/occurrences/{occurrence.pk}/day-of/").status_code, 404)
        self.assertEqual(self.api.get(f"/api/v1/me/occurrences/{occurrence.pk}/live/").status_code, 404)

    def test_completed_status_closes_live_and_scanner_but_keeps_history_and_rights(self):
        occurrence = self.occurrence(OccurrenceStatus.COMPLETED)
        journey = self.journey(occurrence, self.owner)
        access = issue_access(beneficiary=self.owner, activity=self.activity, occurrence=occurrence, journey=journey)
        grant_activity_role(profile=self.owner, activity=self.activity, role=SystemRoleCode.ACTIVITY_OPERATIONS_MANAGER)
        self.api.force_authenticate(self.owner)
        self.assertEqual(occurrence_live_phase(occurrence, now=self.now), "after")
        day = self.api.get(self.common(occurrence, "day-of"))
        self.assertEqual(day.status_code, 200)
        data = day.json()["data"]
        self.assertTrue(data["relations"]["participant"])
        self.assertTrue(data["relations"]["organizer"])
        self.assertFalse(data["live"]["available"])
        self.assertNotIn("live", data["links"])
        self.assertNotIn("scanner", data["links"])
        self.assertEqual(self.api.get(self.common(occurrence, "live")).status_code, 404)
        self.assertEqual(self.api.get(f"/api/v1/me/occurrences/{occurrence.pk}/live/").status_code, 404)
        scanner = self.api.get(f"/api/v1/scanner/occurrences/{occurrence.pk}/context/")
        self.assertEqual(scanner.status_code, 200)
        self.assertNotIn("scan", scanner.json()["data"]["capabilities"])
        self.assertEqual(scanner.json()["data"]["next_scan"]["reason"], "occurrence_completed")
        self.assertFalse(access_credential_is_presentable_to(self.owner, access, at=self.now))
        credential_url = reverse("personal-projections:access-credential", kwargs={"pk": access.pk})
        self.assertEqual(self.api.get(credential_url).status_code, 404)
        access.refresh_from_db()
        self.assertEqual(access.status, AccessStatus.VALID)
        self.assertFalse(AccessUse.objects.exists())

    def test_scheduled_and_cancelled_combined_roles_keep_distinct_authority(self):
        occurrence = self.occurrence(OccurrenceStatus.SCHEDULED)
        journey = self.journey(occurrence, self.participant)
        access = issue_access(beneficiary=self.participant, activity=self.activity, occurrence=occurrence, journey=journey)
        scanner = grant_activity_role(profile=self.participant, activity=self.activity, role=SystemRoleCode.ACTIVITY_SCANNER)
        operations = grant_activity_role(profile=self.participant, activity=self.activity, role=SystemRoleCode.ACTIVITY_OPERATIONS_MANAGER)
        self.api.force_authenticate(self.participant)
        day = self.api.get(self.common(occurrence, "day-of")).json()["data"]
        self.assertTrue(day["relations"]["participant"])
        self.assertTrue(day["relations"]["organizer"])
        self.assertIn("scanner", day["links"])
        self.assertIn("live", day["links"])
        self.assertTrue(access_credential_is_presentable_to(self.participant, access, at=self.now))
        self.assertFalse(access_credential_is_presentable_to(self.owner, access, at=self.now))
        revoke_mandate(mandate=scanner, actor=self.owner)
        revoke_mandate(mandate=operations, actor=self.owner)
        day = self.api.get(self.common(occurrence, "day-of")).json()["data"]
        self.assertTrue(day["relations"]["participant"])
        self.assertFalse(day["relations"]["organizer"])
        self.assertNotIn("scanner", day["links"])
        self.api.force_authenticate(self.outsider)
        self.assertEqual(self.api.get(self.common(occurrence, "day-of")).status_code, 404)
        self.api.force_authenticate(self.participant)
        occurrence.status = OccurrenceStatus.CANCELLED
        occurrence.save(update_fields=["status", "updated_at"])
        history = self.api.get(self.common(occurrence, "day-of")).json()["data"]
        self.assertEqual(history["phase"], "cancelled")
        self.assertFalse(history["live"]["available"])
        self.assertNotIn("scanner", history["links"])
        self.assertEqual(self.api.get(self.common(occurrence, "live")).status_code, 404)
        self.assertFalse(access_credential_is_presentable_to(self.participant, access, at=self.now))
        self.assertFalse(AccessUse.objects.exists())

    def test_space_work_live_link_is_opt_in_not_day_of(self):
        space = Organization.objects.create(name="Space PP Jour J", created_by=self.owner)
        activity = create_activity(created_by=self.owner, space=space, title="Date collective")
        occurrence = create_occurrence(activity=activity, timezone="Africa/Lubumbashi",
                                       start_at=self.now + timedelta(minutes=15), end_at=self.now+timedelta(hours=1),
                                       status=OccurrenceStatus.SCHEDULED)
        # Explicit activity-scoped operations view for the fixture's owner.
        grant_activity_role(profile=self.owner, activity=activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER)
        grant_activity_role(profile=self.owner, activity=activity, role=SystemRoleCode.ACTIVITY_OPERATIONS_MANAGER)
        caps = _activity_capability_sets(self.owner)
        self.assertIn(activity.pk, caps["operations"])
        item = _occurrence_item(occurrence, caps)
        self.assertIn("day_of", item["links"])
        self.assertNotIn("live", item["links"])
        set_occurrence_live_enabled(occurrence=occurrence, actor=self.owner, enabled=True)
        occurrence.refresh_from_db()
        self.assertIn("live", _occurrence_item(occurrence, caps)["links"])
        occurrence.status = OccurrenceStatus.COMPLETED
        occurrence.save(update_fields=["status", "updated_at"])
        row = _occurrence_item(occurrence, caps)
        self.assertNotIn("day_of", row["links"])
        self.assertNotIn("live", row["links"])
