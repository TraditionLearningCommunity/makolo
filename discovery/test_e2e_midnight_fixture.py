"""The browser tomorrow fixture remains valid across local midnight."""
from datetime import datetime, timedelta
from io import StringIO
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from activities.models import Activity, Occurrence
from events.models import EventCategory
from geography.models import Place
from organizations.models import Organization
from discovery.search import search_occurrences


LUB = ZoneInfo("Africa/Lubumbashi")


@override_settings(IS_E2E=True)
class DiscoveryE2EMidnightFixtureTests(TestCase):
    def test_tomorrow_search_keeps_owner_facts_after_midnight(self):
        User = get_user_model()
        owner = User.objects.create_user(username="e2e-owner")
        for username in ("e2e-event-manager", "e2e-finance", "e2e-scanner"):
            User.objects.create_user(username=username)
        Organization.objects.create(name="Makolo E2E Events", created_by=owner)
        EventCategory.objects.create(name="Culture E2E")
        Place.objects.create(name="Centre Makolo E2E", locality="Lubumbashi", country_code="CD",
                             timezone="Africa/Lubumbashi", created_by=owner)
        before = datetime(2026, 12, 31, 23, 55, tzinfo=LUB)
        after = before + timedelta(minutes=10)
        with timezone.override(LUB), patch("django.utils.timezone.now", return_value=before):
            call_command("prepare_transport_e2e", stdout=StringIO())
            call_command("prepare_discovery_e2e", stdout=StringIO())
        for moment in (before, after):
            with self.subTest(moment=moment):
                expected_date = moment.astimezone(LUB).date() + timedelta(days=1)
                result = search_occurrences({"place": "Lubumbashi", "when": "tomorrow"}, now=moment)
                by_title = {item.title: item for item in result.items}
                self.assertIn("Discovery Event E2E", by_title)
                self.assertIn("Lubumbashi → Kolwezi E2E", by_title)
                self.assertNotIn("Discovery Unlisted E2E", by_title)
                self.assertNotIn("Discovery Private E2E", by_title)
                for title, vertical in (("Discovery Event E2E", "event"), ("Lubumbashi → Kolwezi E2E", "transport")):
                    self.assertEqual(by_title[title].vertical, vertical)
                    item = by_title[title]
                    self.assertEqual(item.start_date, expected_date)
                    self.assertEqual(item.matching_count, 1)
                    self.assertEqual(item.matching_occurrence_ids, (item.occurrence_id,))
                    self.assertEqual(Occurrence.objects.get(pk=item.occurrence_id).start_date, expected_date)
                    self.assertEqual(sum(row.title == title for row in result.items), 1)
        fixture_dates = {before.date() + timedelta(days=1), before.date() + timedelta(days=2)}
        for title in ("Discovery Event E2E", "Discovery Unlisted E2E", "Discovery Private E2E"):
            activity = Activity.objects.get(title=title)
            self.assertEqual(set(activity.occurrences.values_list("start_date", flat=True)), fixture_dates)
            self.assertEqual(activity.occurrences.count(), 2)
