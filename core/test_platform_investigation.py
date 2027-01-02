"""Platform investigation: bounded owner-authorized result pages."""
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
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

    def test_uuid_exact_preserves_owner_populations_and_handoffs(self):
        from events.models import Event
        from operations.models import IncidentCategory, OperationsIncident
        from opportunities.models import Opportunity, OpportunityKind
        from recognition.models import RecognitionPolicy

        space = Organization.objects.get(slug="fixture-space-04")
        Organization.objects.create(name=str(space.pk), slug="not-exact-reference", created_by=self.operator)
        incident = OperationsIncident.objects.create(
            title="Synthetic help request", category=IncidentCategory.SUPPORT,
            description="fixture-not-for-search", opened_by=self.operator, organization=space,
        )
        event = Event.objects.create(
            title="Synthetic event", organizer=self.operator, organization=space,
            start_at=timezone.now(),
        )
        draft = Opportunity.objects.create(kind=OpportunityKind.JOB, created_by=self.curator)
        policy = RecognitionPolicy.objects.create(code="fixture-policy", name="Synthetic policy")
        targets = [
            ("investigation_spaces", space, reverse("platform_web:investigation-space", args=[space.pk])),
            ("investigation_incidents", incident, reverse("operations:incident-detail", args=[incident.pk])),
            ("investigation_events", event, reverse("platform_web:investigation-event", args=[event.pk])),
            ("investigation_opportunities", draft, reverse("platform_web:curation-detail", args=[draft.pk])),
            ("investigation_policies", policy, reverse("platform_web:recognition") + f"?policy_q={policy.pk}"),
        ]
        for lane, target, destination in targets:
            with self.subTest(lane=lane):
                found = self.get_page(self.operator, str(target.pk).upper())
                self.assertEqual(found.status_code, 200)
                self.assertTrue(found.context["investigation_exact_reference"])
                self.assertEqual([row.pk for row in found.context[lane]], [target.pk])
                self.assertContains(found, destination)
                self.assertEqual(self.client.get(destination).status_code, 200)
                self.assertIn("no-store", found["Cache-Control"])
                self.assertNotContains(found, "fixture-not-for-search")
                if lane == "investigation_incidents":
                    result = found.context[lane][0]
                    self.assertIn("description", result.get_deferred_fields())
                    self.assertFalse(result._state.fields_cache)
                if lane == "investigation_events":
                    result = found.context[lane][0]
                    self.assertIn("description", result.activity.get_deferred_fields())
                    self.assertFalse(getattr(result.activity, "_prefetched_objects_cache", {}))
        self.assertContains(self.get_page(self.operator, str(draft.pk)), "Brouillon sans révision")
        from opportunities.services import archive_opportunity
        archive_opportunity(opportunity=draft, actor=self.curator)
        archived = self.get_page(self.operator, str(draft.pk))
        self.assertContains(archived, "Opportunité sans révision")
        self.assertNotContains(archived, "Brouillon sans révision")
        policy_page = self.client.get(reverse("platform_web:recognition"), {"policy_q": str(policy.pk)})
        self.assertEqual([row.pk for row in policy_page.context["policies"]], [policy.pk])

    def test_unknown_uuid_is_not_a_title_fallback_or_unbounded_search(self):
        missing = str(uuid4())
        Organization.objects.create(name=missing, slug="uuid-shaped-name", created_by=self.operator)
        result = self.get_page(self.operator, missing)
        self.assertTrue(result.context["investigation_exact_reference"])
        self.assertEqual(result.context["investigation_spaces"], [])
        self.assertNotContains(result, "Page suivante")

    def test_reference_is_not_authorization_and_policy_scope_matches_owner(self):
        from opportunities.models import Opportunity, OpportunityKind
        from recognition.models import RecognitionPolicy

        space = Organization.objects.get(slug="fixture-space-04")
        policy = RecognitionPolicy.objects.create(code="policy-owner-scope", name="Synthetic policy")
        draft = Opportunity.objects.create(kind=OpportunityKind.JOB, created_by=self.curator)
        limited = self.get_page(self.curator, str(space.pk))
        self.assertNotContains(limited, space.name)
        self.assertIsNone(limited.context.get("investigation_spaces"))
        allowed = self.get_page(self.curator, str(draft.pk))
        self.assertEqual([row.pk for row in allowed.context["investigation_opportunities"]], [draft.pk])
        revoke_mandate(mandate=self.curator_mandate, actor=self.operator)
        self.assertEqual(self.get_page(self.curator, str(draft.pk)).status_code, 403)

        # The economy-only role can enter the Recognition owner surface but has
        # no policy catalogue scope. Use a synthetic role subset for this test.
        RolePermission.objects.filter(role__code=SystemRoleCode.PLATFORM_ADMIN).exclude(
            permission__code=PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE,
        ).delete()
        economy = self.get_page(self.operator, str(policy.pk))
        self.assertEqual(economy.status_code, 200)
        self.assertFalse(economy.context["recognition_search_allowed"])
        self.assertIsNone(economy.context.get("investigation_policies"))
        self.assertNotContains(economy, policy.name)
        owner = self.client.get(reverse("platform_web:recognition"), {"policy_q": str(policy.pk)})
        self.assertEqual(owner.status_code, 200)
        self.assertFalse(owner.context["policy_allowed"])
