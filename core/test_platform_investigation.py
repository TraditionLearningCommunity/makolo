"""Platform investigation: bounded owner-authorized result pages."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from organizations.models import Organization


class PlatformInvestigationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model()
        cls.operator = user.objects.create_user(
            username="investigation-operator",
            email="investigation-operator@example.test",
            password="fixture-only",
        )
        cls.curator = user.objects.create_user(
            username="investigation-curator",
            email="investigation-curator@example.test",
            password="fixture-only",
        )
        grant_platform_role(profile=cls.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        cls.curator_mandate = grant_platform_role(
            profile=cls.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR,
        )
        for number in range(21):
            Organization.objects.create(
                name=f"Recette Investigation Probe {number:02}",
                slug=f"fixture-space-{number:02}",
                created_by=cls.operator,
            )

    def get_page(self, actor, q, page=None):
        self.client.force_login(actor)
        params = {"q": q}
        if page is not None:
            params["page"] = page
        return self.client.get(reverse("platform_web:investigate"), params)

    def test_space_name_and_slug_and_stable_page_boundary(self):
        first = self.get_page(self.operator, "Recette Investigation Probe")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.context["investigation_page"], 1)
        self.assertEqual(
            [row.name for row in first.context["investigation_spaces"]],
            [f"Recette Investigation Probe {number:02}" for number in range(20)],
        )
        self.assertEqual(first.context["investigation_next"], 2)
        self.assertContains(first, "Page suivante")
        self.assertIn("no-store", first["Cache-Control"])
        second = self.get_page(self.operator, "Recette Investigation Probe", 2)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            [row.name for row in second.context["investigation_spaces"]],
            ["Recette Investigation Probe 20"],
        )
        self.assertEqual(second.context["investigation_previous"], 1)
        self.assertIsNone(second.context.get("investigation_next"))
        self.assertContains(second, "Page précédente")
        self.assertNotContains(second, "Recette Investigation Probe 00")
        slug = self.get_page(self.operator, "fixture-space-04")
        self.assertEqual(
            [row.slug for row in slug.context["investigation_spaces"]],
            ["fixture-space-04"],
        )

    def test_empty_and_invalid_page_are_explicit(self):
        empty = self.get_page(self.operator, "not-present-in-this-fixture", "invalid")
        self.assertEqual(empty.status_code, 200)
        self.assertEqual(empty.context["investigation_page"], 1)
        self.assertEqual(empty.context["investigation_spaces"], [])
        self.assertContains(empty, "Aucune correspondance sur cette page.")
        self.assertNotContains(empty, "Page suivante")
        outside = self.get_page(self.operator, "Recette Investigation Probe", "99999")
        self.assertEqual(outside.context["investigation_page"], 100)
        self.assertEqual(outside.context["investigation_spaces"], [])
        self.assertContains(outside, "Page précédente")

    def test_limited_role_receives_no_other_owner_results_or_pages(self):
        limited = self.get_page(self.curator, "Recette Investigation Probe")
        self.assertEqual(limited.status_code, 200)
        self.assertTrue(limited.context["opportunity_search_allowed"])
        self.assertFalse(limited.context["operations_search_allowed"])
        self.assertIsNone(limited.context.get("investigation_spaces"))
        self.assertIsNone(limited.context.get("investigation_events"))
        self.assertNotContains(limited, "Recette Investigation Probe 00")
        self.assertNotContains(limited, "Page suivante")
        revoke_mandate(mandate=self.curator_mandate, actor=self.operator)
        refused = self.get_page(self.curator, "Recette Investigation Probe")
        self.assertEqual(refused.status_code, 403)
