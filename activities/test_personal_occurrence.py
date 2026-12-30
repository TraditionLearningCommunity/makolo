from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, revoke_mandate
from journeys.models import Journey, JourneyStatus, WorkflowKind

from .models import ActivityStatus, Occurrence, OccurrenceStatus
from .services import create_activity, create_occurrence, update_activity_common


class PersonalOccurrenceContinuityTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="pp04-owner", email="pp04-owner@example.test", password="Synthetic-Only!")
        self.other = User.objects.create_user(username="pp04-delegate", email="pp04-delegate@example.test", password="Synthetic-Only!")
        self.third = User.objects.create_user(username="pp04-outsider", email="pp04-outsider@example.test", password="Synthetic-Only!")
        self.activity = create_activity(created_by=self.owner, owner_profile=self.owner, title="Date personnelle")
        self.api = APIClient()
        self.api.force_authenticate(self.owner)
        self.timing = {"timing_kind": "exact", "timezone": "Africa/Lubumbashi", "start_date": "2027-01-03", "start_time": "14:30", "end_date": "2027-01-03", "end_time": "16:00"}

    def test_api_prepare_retime_cancel_and_refusal(self):
        draft = self.api.get(reverse("activities_api:personal-draft", kwargs={"pk": self.activity.pk}))
        url = draft.json()["links"]["occurrences"]
        self.assertEqual(self.api.post(url, {**self.timing, "status": "scheduled"}, format="json").status_code, 400)
        self.assertEqual(self.api.post(url, {**self.timing, "timezone": "Not/AZone"}, format="json").status_code, 400)
        self.assertFalse(Occurrence.objects.filter(activity=self.activity).exists())
        created = self.api.post(url, self.timing, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        occurrence = Occurrence.objects.get(pk=created.json()["id"])
        self.assertEqual(occurrence.status, OccurrenceStatus.DRAFT)
        self.assertFalse(occurrence.live_enabled)
        self.assertEqual(occurrence.start_time.hour, 14)
        change = {"timing_kind": "date_only", "timezone": "Africa/Lubumbashi", "start_date": "2027-01-04"}
        draft_url = created.json()["links"]["draft"]
        cancel_url = created.json()["links"]["cancel"]
        response = self.api.put(draft_url, change, format="json")
        self.assertEqual(response.status_code, 200)
        occurrence.refresh_from_db()
        self.assertIsNone(occurrence.start_at)
        self.assertIsNone(occurrence.start_time)
        self.api.force_authenticate(self.other)
        self.assertEqual(self.api.put(draft_url, self.timing, format="json").status_code, 403)
        self.assertEqual(self.api.post(cancel_url, {}, format="json").status_code, 403)
        self.api.force_authenticate(self.owner)
        self.assertEqual(self.api.post(cancel_url, {}, format="json").status_code, 200)
        self.assertEqual(self.api.post(cancel_url, {}, format="json").status_code, 200)
        occurrence.refresh_from_db()
        self.assertEqual(occurrence.status, OccurrenceStatus.CANCELLED)
        self.assertEqual(self.api.put(draft_url, self.timing, format="json").status_code, 400)
        data = self.api.get(url).json()
        self.assertEqual(data["page"]["count"], 1)
        self.assertIsNone(data["items"][0]["links"]["draft"])

    def test_web_dates_from_personal_draft(self):
        self.client.force_login(self.owner)
        draft = reverse("activities:personal-draft", kwargs={"pk": self.activity.pk})
        collection = reverse("activities:personal-occurrences", kwargs={"activity_id": self.activity.pk})
        new = reverse("activities:personal-occurrence-new", kwargs={"activity_id": self.activity.pk})
        self.assertContains(self.client.get(draft), collection)
        self.assertContains(self.client.get(collection), new)
        created = self.client.post(new, self.timing)
        occurrence = Occurrence.objects.get(activity=self.activity)
        edit = reverse("activities:personal-occurrence-draft", kwargs={"activity_id": self.activity.pk, "pk": occurrence.pk})
        self.assertRedirects(created, edit)
        self.assertContains(self.client.get(collection), edit)
        self.assertRedirects(self.client.post(edit, {**self.timing, "start_time": "14:45"}), edit)
        occurrence.refresh_from_db()
        self.assertEqual(occurrence.start_time.minute, 45)
        mandate = grant_activity_role(profile=self.other, activity=self.activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(edit).status_code, 200)
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.client.get(edit).status_code, 404)
        self.assertEqual(self.client.post(edit, {"action": "cancel"}).status_code, 404)
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(edit, {"action": "cancel"}), collection)

    def test_ordinary_occurrence_hands_off_cumulative_q06_without_inventing_live(self):
        update_activity_common(activity=self.activity, status=ActivityStatus.PUBLISHED)
        occurrence = create_occurrence(
            activity=self.activity, timezone="Africa/Lubumbashi",
            start_at=timezone.now() - timedelta(minutes=5), end_at=timezone.now()+timedelta(hours=2),
            status=OccurrenceStatus.SCHEDULED,
        )
        manager = grant_activity_role(profile=self.other, activity=self.activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        operations = grant_activity_role(profile=self.other, activity=self.activity, role=SystemRoleCode.ACTIVITY_OPERATIONS_MANAGER, granted_by=self.owner)
        Journey.objects.create(initiated_by=self.other, beneficiary=self.other, activity=self.activity, occurrence=occurrence, workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED)
        detail = reverse("occurrences_api:detail", kwargs={"pk": occurrence.pk})
        self.api.force_authenticate(self.other)
        data = self.api.get(detail).json()["data"]
        links = data["links"]
        self.assertIn("day_of", links)
        self.assertIn("owner_day_of", links)
        self.assertIn("owner_scanner", links)
        self.assertNotIn("owner_live", links)
        experience = self.api.get(links["owner_day_of"]).json()["data"]
        self.assertTrue(experience["relations"]["participant"])
        self.assertTrue(experience["relations"]["organizer"])
        self.assertIn("participant", experience["sections"])
        self.assertIn("organizer", experience["sections"])
        self.client.force_login(self.other)
        web = self.client.get(reverse("core:participant-occurrence-day-of", kwargs={"pk": occurrence.pk}))
        self.assertEqual(web.status_code, 200)
        self.assertContains(web, "Scanner les accès")
        # Only the existing owner Live opt-in command enables it.
        configure = reverse("operations_api:occurrence-experience-live-configuration", kwargs={"occurrence_id": occurrence.pk})
        self.assertEqual(self.api.post(configure, {"enabled": True}, format="json").status_code, 200)
        data = self.api.get(detail).json()["data"]
        self.assertIn("owner_live", data["links"])
        self.assertEqual(self.api.get(data["links"]["owner_live"]).status_code, 200)
        revoke_mandate(mandate=manager, actor=self.owner)
        revoke_mandate(mandate=operations, actor=self.owner)
        after = self.api.get(detail).json()["data"]
        self.assertIn("day_of", after["links"])
        self.assertNotIn("owner_day_of", after["links"])
        self.assertNotIn("owner_scanner", after["links"])
        self.assertEqual(self.api.post(configure, {"enabled": False}, format="json").status_code, 403)
        former = self.api.get(links["owner_day_of"]).json()["data"]
        self.assertTrue(former["relations"]["participant"])
        self.assertFalse(former["relations"]["organizer"])
        self.assertNotIn("organizer", former["sections"])
