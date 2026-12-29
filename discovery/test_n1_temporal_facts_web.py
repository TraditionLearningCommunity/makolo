"""N1 cannot expose machine timestamps in ordinary practical facts."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity, ActivityStatus, ActivityVisibility, Occurrence, OccurrenceStatus


class DiscoveryN1TemporalFactsTests(TestCase):
    def test_occurrence_end_is_rendered_in_the_same_local_time_as_start(self):
        owner = get_user_model().objects.create_user(username="n1-temporal-owner")
        activity = Activity.objects.create(
            created_by=owner, owner_profile=owner, title="Session de qualification locale",
            status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC,
        )
        start = (timezone.now() + timedelta(days=2)).replace(hour=11, minute=30, second=0, microsecond=0)
        occurrence = Occurrence.objects.create(
            activity=activity, start_at=start, end_at=start + timedelta(hours=1),
            timezone="Africa/Lubumbashi", status=OccurrenceStatus.SCHEDULED,
        )
        response = self.client.get(reverse("discovery:home"), {"q": activity.title})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, activity.title)
        self.assertContains(response, "13:30")
        self.assertContains(response, "14:30")
        self.assertContains(response, f"{occurrence.end_date:%d/%m/%Y} · 14:30")
        occurrence.refresh_from_db()
        self.assertEqual(occurrence.end_at, start + timedelta(hours=1))


class DiscoveryTemporalLabelTests(SimpleTestCase):
    def test_date_only_unknown_time_and_non_occurrence_offset_are_not_invented(self):
        from discovery.views import _discovery_temporal_label

        self.assertEqual(_discovery_temporal_label("2030-09-20", zone="Africa/Lubumbashi"), "20/09/2030")
        self.assertEqual(_discovery_temporal_label("2030-09-20T14:00:00+00:00", zone="Africa/Lubumbashi"), "20/09/2030 · 16:00")
        self.assertEqual(_discovery_temporal_label("2030-09-20T14:00:15+05:30"), "20/09/2030 · 14:00:15 UTC+05:30")
        self.assertIsNone(_discovery_temporal_label(None))
