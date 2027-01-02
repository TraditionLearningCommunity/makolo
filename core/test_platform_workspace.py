"""Platform R3/R5: operator's real account and owner work routes."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from operations.models import IncidentCategory, IncidentSeverity, OperationsIncident


class OperatorWorkspaceTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="platform-recipe", password="local-test",
                                                first_name="Marie", last_name="Mbuyi")
        self.curator = User.objects.create_user(username="curation-recipe", password="local-test")
        grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN,
                            granted_by=self.operator)
        grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR,
                            granted_by=self.operator)

    def test_shell_identity_account_and_logout_are_actual_routes(self):
        self.client.force_login(self.operator)
        response = self.client.get(reverse("platform_web:home"))
        self.assertContains(response, "Marie Mbuyi")
        self.assertContains(response, "@platform-recipe")
        self.assertContains(response, 'href="' + reverse("account:home") + '"')
        self.assertContains(response, 'href="' + reverse("account:switcher") + '"')
        self.assertContains(response, 'action="' + reverse("core:logout") + '"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, "Mes responsabilités")
        self.assertContains(response, "makolo-mark-white.svg")
        self.assertNotContains(response, "Les droits sont vérifiés côté serveur")
        self.assertNotContains(response, "Le Profile humain demeure l’acteur")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(self.client.get(reverse("core:logout")).status_code, 405)
        self.assertEqual(self.client.post(reverse("core:logout")).status_code, 302)
        self.assertEqual(self.client.get(reverse("platform_web:home")).status_code, 302)

    def test_limited_operator_has_no_operations_or_foreign_identity(self):
        self.client.force_login(self.curator)
        response = self.client.get(reverse("platform_web:home"))
        self.assertContains(response, "@curation-recipe")
        self.assertContains(response, "Ouvrir Curation")
        self.assertNotContains(response, "Marie Mbuyi")
        self.assertNotContains(response, 'href="' + reverse("platform_web:operations") + '"')
        self.assertNotContains(response, "Attention opérationnelle")
        self.assertEqual(self.client.get(reverse("platform_web:operations")).status_code, 403)

    def test_overview_signal_leads_to_existing_queue_and_operation_to_incident(self):
        incident = OperationsIncident.objects.create(
            title="Incident synthétique de recette", category=IncidentCategory.OTHER,
            severity=IncidentSeverity.CRITICAL, description="Données synthétiques.",
            opened_by=self.operator,
        )
        self.client.force_login(self.operator)
        overview = self.client.get(reverse("platform_web:home"))
        self.assertContains(overview, "Incidents critiques ouverts")
        self.assertContains(
            overview,
            'href="' + reverse("operations:incidents") + '?status=active&amp;severity=critical&amp;population=operational"',
        )
        self.assertContains(overview, "Examiner les incidents")
        self.assertNotContains(overview, "owner existant")
        work = self.client.get(reverse("platform_web:operations"))
        self.assertContains(work, incident.title)
        self.assertContains(work, 'href="' + reverse("operations:incident-detail", args=[incident.pk]) + '"')
        self.assertContains(work, "Incidents ouverts récemment")
        self.assertEqual(self.client.get(reverse("operations:incident-detail", args=[incident.pk])).status_code, 200)
