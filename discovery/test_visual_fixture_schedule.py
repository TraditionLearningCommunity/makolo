from datetime import date

from django.core.management.base import CommandError
from django.test import SimpleTestCase

from discovery.management.commands.prepare_discovery_e2e import (
    VISUAL_DISCOVERY_DAY, discovery_fixture_days,
)


class VisualDiscoveryFixtureScheduleTests(SimpleTestCase):
    def test_ordinary_fixture_has_two_clock_relative_dates(self):
        self.assertEqual(discovery_fixture_days(today=date(2026, 12, 31)),
                         (date(2027, 1, 1), date(2027, 1, 2)))
        self.assertEqual(discovery_fixture_days(today=date(2027, 1, 2)),
                         (date(2027, 1, 3), date(2027, 1, 4)))

    def test_visual_fixture_date_and_cohort_do_not_shift(self):
        self.assertEqual(discovery_fixture_days(today=date(2026, 12, 31), visual_fixture=True),
                         (VISUAL_DISCOVERY_DAY,))
        self.assertEqual(discovery_fixture_days(today=date(2027, 1, 2), visual_fixture=True),
                         (VISUAL_DISCOVERY_DAY,))
        self.assertLess(VISUAL_DISCOVERY_DAY, date(2031, 6, 15))

    def test_visual_fixture_fails_when_fixed_date_is_no_longer_future(self):
        with self.assertRaises(CommandError):
            discovery_fixture_days(today=VISUAL_DISCOVERY_DAY, visual_fixture=True)
