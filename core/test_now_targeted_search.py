"""Contextual Now title complement does not traverse the unfiltered field."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from unittest.mock import patch

from activities.models import Activity, Occurrence, OccurrenceStatus
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from core.api.now_acquisition import SourceAcquisition
from journeys.models import Journey, JourneyStatus, WorkflowKind
from organizations.models import Organization


class NowTargetedSearchTests(TestCase):
    def setUp(self):
        self.profile = get_user_model().objects.create_user(username="now-search-owner")
        self.foreign = get_user_model().objects.create_user(username="now-search-foreign")
        self.client.force_login(self.profile)
        self.now = timezone.now()

    def journey(self, actor, title):
        activity = Activity.objects.create(owner_profile=actor, created_by=actor, title=title)
        return Journey.objects.create(
            activity=activity, beneficiary=actor, initiated_by=actor,
            workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.PENDING_APPROVAL,
            expires_at=self.now - timedelta(minutes=1),
        )

    def test_profile_finds_target_before_unfiltered_traversal_and_keeps_partial(self):
        target = self.journey(self.profile, "Concert Lubumbashi ancien")
        distractor = Activity.objects.create(owner_profile=self.profile, created_by=self.profile, title="Autre démarche")
        Journey.objects.bulk_create([
            Journey(
                activity=distractor, beneficiary=self.profile, initiated_by=self.profile,
                workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED,
            ) for _ in range(105)
        ])
        local = self.journey(self.profile, "Concert Lubumbashi récent")
        foreign = self.journey(self.foreign, "Concert Lubumbashi privé")
        url = reverse("personal-projections:now")
        initial = self.client.get(url).json()["data"]
        self.assertNotIn(str(target.pk), {item["source"]["id"] for item in initial["items"]})
        self.assertIn(str(local.pk), {item["source"]["id"] for item in initial["items"]})
        scans = {}
        window = SourceAcquisition.window

        def measured(instance, source, queryset, **kwargs):
            rows = window(instance, source, queryset, **kwargs)
            scans[source] = instance.scanned[source]
            return rows

        with patch.object(SourceAcquisition, "window", measured):
            response = self.client.get(url, {"q": "Concert Lubumbashi"})
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        ids = {item["source"]["id"] for item in data["items"]}
        self.assertEqual(ids, {str(target.pk), str(local.pk)})
        self.assertNotIn(str(foreign.pk), ids)
        self.assertEqual(scans["journey"], 2)
        self.assertEqual(data["coverage_state"], "partial")
        self.assertEqual(data["coverage_scope"]["kind"], "owner_title_search")
        self.assertEqual(data["coverage_scope"]["query"], "Concert Lubumbashi")
        self.assertEqual(data["continuation"]["state"], "end")

        empty = self.client.get(url, {"q": "aucun intitulé"}).json()["data"]
        self.assertEqual(empty["items"], [])
        self.assertEqual(empty["actor_attention_state"], "unknown")
        self.assertEqual(empty["terminal"]["state"], "ok")

    def test_title_search_cursor_cannot_be_reused_for_other_criteria(self):
        for index in range(15):
            self.journey(self.profile, f"Concert {index}")
        url = reverse("personal-projections:now")
        data = self.client.get(url, {"q": "Concert"}).json()["data"]
        self.assertEqual(data["continuation"]["state"], "more")
        token = data["continuation"]["token"]
        self.assertEqual(self.client.get(url, {"q": "Autre", "continuation": token}).status_code, 400)
        self.assertEqual(self.client.get(url, {"continuation": token}).status_code, 400)
        next_page = self.client.get(url, {"q": "Concert", "continuation": token})
        self.assertEqual(next_page.status_code, 200)
        self.assertFalse({row["id"] for row in data["items"]} & {row["id"] for row in next_page.json()["data"]["items"]})

    def test_space_title_scope_reuses_owner_projection(self):
        space = Organization.objects.create(name="Coordination", slug="now-search-space", created_by=self.profile)
        grant_space_role(profile=self.profile, space=space, role=SystemRoleCode.SPACE_OWNER)
        activity = Activity.objects.create(space=space, created_by=self.profile, title="Concert Lubumbashi")
        occurrence = Occurrence.objects.create(activity=activity, status=OccurrenceStatus.SCHEDULED,
            start_at=self.now - timedelta(minutes=15), end_at=self.now + timedelta(minutes=15))
        url = reverse("organizations_api:workspace-now", kwargs={"slug": space.slug})
        with patch("operations.occurrence_live.resolve_occurrence_live", return_value={
            "perspective": "space", "next_action": {"type": "check_access", "label": "Examiner les accès"}
        }):
            response = self.client.get(url, {"q": "Lubumbashi"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn(str(occurrence.pk), {item["source"]["id"] for item in data["items"]})
        self.assertEqual(data["coverage_scope"]["kind"], "owner_title_search")
        self.assertEqual(data["coverage_state"], "partial")
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(url, {"q": "Lubumbashi"}).status_code, 404)
