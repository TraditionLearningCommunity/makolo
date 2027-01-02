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

    def test_profile_category_only_uses_occurrence_candidates_and_live_opt_in(self):
        from operations.checkpoint_models import OccurrenceCheckpoint, CheckpointStatus

        ordinary = self.journey(self.profile, "Démarche seule")

        def with_occurrence(title, *, enabled, start=None, actor=None, status=OccurrenceStatus.SCHEDULED):
            actor = actor or self.profile
            journey = self.journey(actor, title)
            occurrence = Occurrence.objects.create(
                activity=journey.activity, status=status, live_enabled=enabled,
                start_at=start or self.now - timedelta(minutes=10),
                end_at=(start or self.now) + timedelta(hours=2),
                timezone="Africa/Lubumbashi",
            )
            journey.occurrence = occurrence
            journey.save(update_fields=["occurrence"])
            return journey, occurrence

        day, _ = with_occurrence("Concert simple", enabled=False)
        live, occurrence = with_occurrence("Concert live", enabled=True)
        future, _ = with_occurrence("Concert avenir", enabled=True, start=self.now + timedelta(days=3))
        draft, _ = with_occurrence("Concert brouillon", enabled=True, status=OccurrenceStatus.DRAFT)
        foreign, _ = with_occurrence("Concert privé", enabled=True, actor=self.foreign)
        OccurrenceCheckpoint.objects.create(
            occurrence=occurrence, key="entree", label="Entrée",
            required=True, status=CheckpointStatus.OPEN,
        )
        url = reverse("personal-projections:now")
        scans = {}
        window = SourceAcquisition.window

        def measured(instance, source, queryset, **kwargs):
            rows = window(instance, source, queryset, **kwargs)
            scans[source] = instance.scanned[source]
            return rows

        with patch.object(SourceAcquisition, "window", measured):
            result = self.client.get(url, {"category": "live"})
        self.assertEqual(result.status_code, 200, result.data)
        data = result.data["data"]
        self.assertEqual(data["coverage_scope"]["kind"], "owner_category_search")
        self.assertEqual(data["coverage_scope"]["category"], "live")
        self.assertEqual(data["coverage_scope"]["query"], "")
        self.assertEqual(data["coverage_state"], "partial")
        self.assertIn(str(live.pk), {row["source"]["id"] for row in data["items"]})
        self.assertTrue(all("live" in row["quick_filters"] for row in data["items"]))
        self.assertLessEqual(scans["journey"], 2)
        self.assertTrue(all(count == 0 for source, count in scans.items()
                            if source not in {"journey", "personal_occurrence"}))
        day_result = self.client.get(url, {"category": "day_of"}).data["data"]
        ids = {row["source"]["id"] for row in day_result["items"]}
        self.assertTrue({str(day.pk), str(live.pk), str(future.pk)} <= ids)
        self.assertFalse({str(draft.pk), str(foreign.pk), str(ordinary.pk)} & ids)
        combo = self.client.get(url, {"category": "day_of", "q": "Concert simple"}).data["data"]
        self.assertEqual({row["source"]["id"] for row in combo["items"]}, {str(day.pk)})
        self.assertEqual(self.client.get(url, {"category": "unknown"}).status_code, 400)

    def test_category_continuation_is_not_an_ordinary_or_other_category_cursor(self):
        for index in range(16):
            journey = self.journey(self.profile, f"Concert {index}")
            occurrence = Occurrence.objects.create(
                activity=journey.activity, status=OccurrenceStatus.SCHEDULED,
                start_at=self.now - timedelta(minutes=10), end_at=self.now + timedelta(hours=1),
                live_enabled=True,
            )
            journey.occurrence = occurrence
            journey.save(update_fields=["occurrence"])
        url = reverse("personal-projections:now")
        first = self.client.get(url, {"category": "live"}).data["data"]
        token = first["continuation"]["token"]
        self.assertEqual(first["continuation"]["state"], "more")
        for params in ({}, {"category": "day_of"}, {"category": "live", "q": "Concert"}):
            self.assertEqual(self.client.get(url, {**params, "continuation": token}).status_code, 400)
        subsequent = self.client.get(url, {"category": "live", "continuation": token})
        self.assertEqual(subsequent.status_code, 200)
        self.assertFalse({row["id"] for row in first["items"]} &
                         {row["id"] for row in subsequent.data["data"]["items"]})
