from datetime import timedelta
from pathlib import Path

from django.contrib.auth import get_user_model
from django.utils import timezone

from activities.models import Activity, ActivityStatus, ActivityVisibility, Occurrence, OccurrenceStatus

from django.conf import settings
from django.test import TestCase
from django.urls import reverse


class DiscoveryProductUxTests(TestCase):
    def test_discovery_uses_human_timezone_copy_and_external_ux_asset(self):
        owner = get_user_model().objects.create_user(
            username="discovery-local-time", email="discovery-local-time@example.test",
        )
        activity = Activity.objects.create(
            created_by=owner, owner_profile=owner, title="Atelier horaires locaux",
            status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC,
        )
        start = (timezone.now() + timedelta(days=2)).replace(
            hour=11, minute=30, second=0, microsecond=0,
        )
        occurrence = Occurrence.objects.create(
            activity=activity, start_at=start, end_at=start + timedelta(hours=1),
            timezone="Africa/Lubumbashi", status=OccurrenceStatus.SCHEDULED,
        )
        response = self.client.get(reverse("discovery:home"), {"q": activity.title})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, activity.title)
        # The canonical occurrence's local hour (UTC+02:00 in Lubumbashi)
        # is rendered in the card, not a generic explanatory banner.
        self.assertEqual(occurrence.start_time.strftime("%H:%M"), "13:30")
        self.assertContains(response, "13:30")
        self.assertEqual(response.context["result_count"], 1)
        detail = self.client.get(reverse("discovery:activity-detail", args=[occurrence.pk]))
        self.assertContains(detail, "13:30")
        self.assertContains(detail, "Africa/Lubumbashi")
        self.assertContains(response, "js/discovery-ux.js")
        self.assertNotContains(response, "Dates interprétées dans Africa/")

    def test_map_failure_keeps_discovery_usable_without_network(self):
        script = (Path(settings.BASE_DIR) / "static" / "js" / "discovery-ux.js").read_text(
            encoding="utf-8"
        )

        # The runtime preserves already-established map data on recoverable
        # raster errors, but initial map failure falls back to the search list.
        self.assertIn("map.on('error', () =>", script)
        self.assertIn("map.getSource('discovery-results')) return;", script)
        self.assertIn("if (!map || typeof map.on !== 'function')", script)
        self.assertIn("if (document.getElementById('discovery-map')) failGracefully();", script)
        self.assertIn("mapButton.disabled = true", script)
        self.assertIn("container.classList.add('hidden')", script)
        self.assertIn("fallback.classList.remove('hidden')", script)
        self.assertIn("listButton.click()", script)
        self.assertNotIn("fetch(", script)

    def test_geolocation_precision_is_limited_before_search_submission(self):
        script = (Path(settings.BASE_DIR) / "static" / "js" / "discovery-ux.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("value.toFixed(4)", script)
