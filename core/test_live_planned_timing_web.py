"""Makolo Live renders planned owner timing without manufacturing observed facts."""
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity, Occurrence, OccurrenceStatus, OccurrenceTimingKind
from journeys.models import Journey, JourneyStatus, WorkflowKind


class LivePlannedTimingWebTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="live-timing-owner")
        self.beneficiary = User.objects.create_user(username="live-timing-participant")
        self.activity = Activity.objects.create(
            title="Atelier", owner_profile=self.owner, created_by=self.owner,
        )
        self.client.force_login(self.beneficiary)

    def read_live(self, **fields):
        occurrence = Occurrence.objects.create(
            activity=self.activity, status=OccurrenceStatus.SCHEDULED, live_enabled=True,
            timezone="Africa/Lubumbashi", **fields,
        )
        Journey.objects.create(
            initiated_by=self.beneficiary, beneficiary=self.beneficiary,
            activity=self.activity, occurrence=occurrence,
            workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED,
        )
        response = self.client.get(reverse("core:participant-occurrence-live", args=[occurrence.pk]))
        occurrence.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        knowledge = response.context["projection"]["knowledge"]
        self.assertEqual(knowledge["temporal_observation"]["truth"], "unknown")
        self.assertEqual(knowledge["planned_timing"]["truth"], "planned")
        self.assertContains(response, "Début réellement observé")
        self.assertContains(response, "Inconnu")
        return occurrence, response, knowledge["planned_timing"]

    def test_exact_planned_times_use_occurrence_timezone_and_machine_dates(self):
        now = timezone.now()
        occurrence, response, planned = self.read_live(
            start_at=now - timedelta(minutes=5), end_at=now + timedelta(hours=2),
        )
        for instant, key in ((occurrence.start_at, "start_at"), (occurrence.end_at, "end_at")):
            self.assertEqual(planned[key], instant.isoformat())
            human = instant.astimezone(ZoneInfo(occurrence.timezone)).strftime("%d/%m/%Y à %H:%M")
            self.assertContains(response, f'<time datetime="{planned[key]}">{human}</time>', html=True)
        self.assertContains(response, "Africa/Lubumbashi")

    def test_exact_start_with_missing_end_remains_open(self):
        occurrence, response, planned = self.read_live(
            start_at=timezone.now() - timedelta(minutes=5),
        )
        self.assertIsNone(planned["end_at"])
        self.assertIsNone(planned["end_date"])
        self.assertContains(response, "À préciser")

    def test_all_day_has_date_without_invented_midnight(self):
        today = timezone.localdate(timezone=ZoneInfo("Africa/Lubumbashi"))
        occurrence, response, planned = self.read_live(
            start_date=today, timing_kind=OccurrenceTimingKind.ALL_DAY,
        )
        self.assertIsNone(planned["start_at"])
        self.assertIsNone(planned["end_at"])
        self.assertContains(response, f'<time datetime="{today.isoformat()}">{today:%d/%m/%Y}</time>', html=True)
        self.assertContains(response, "Toute la journée")
