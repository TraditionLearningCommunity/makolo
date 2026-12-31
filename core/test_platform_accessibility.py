"""Semantic Web regression checks; rendered-browser checks remain in e2e."""
from html.parser import HTMLParser

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role


class _TableRegions(HTMLParser):
    def __init__(self):
        super().__init__()
        self.regions = []
        self.tables = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'table':
            self.tables += 1
        if tag == 'div' and 'tablebox' in attrs.get('class', '').split():
            self.regions.append(attrs)


class PlatformAccessibilityTests(TestCase):
    def setUp(self):
        operator = get_user_model().objects.create_user(username="l8-operator", password="test-only")
        grant_platform_role(
            profile=operator, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=operator,
        )
        self.client.force_login(operator)

    def test_system_tables_have_distinct_named_keyboard_regions(self):
        response = self.client.get(reverse("platform_web:system"))
        self.assertEqual(response.status_code, 200)
        parser = _TableRegions()
        parser.feed(response.content.decode())
        self.assertGreater(parser.tables, 0)
        self.assertEqual(len(parser.regions), parser.tables)
        self.assertTrue(all(region.get('role') == 'region' and region.get('tabindex') == '0'
                            and region.get('aria-label') for region in parser.regions))
        labels = [region['aria-label'] for region in parser.regions]
        self.assertEqual(len(labels), len(set(labels)))
        self.assertIn("Tableau des états de service", labels)
        self.assertNotIn("Services observés", labels)
        self.assertContains(response, 'aria-labelledby="services-heading"')
        self.assertContains(response, '<h2 id="services-heading">Services observés</h2>', html=True)

    def test_overview_capabilities_have_specific_visible_link_names(self):
        response = self.client.get(reverse("platform_web:home"))
        self.assertContains(response, '>Ouvrir Confiance</a>')
        self.assertContains(response, '>Ouvrir Abonnements</a>')
        self.assertNotContains(response, '>Ouvrir</a>')
