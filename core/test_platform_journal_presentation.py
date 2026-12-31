"""R9 journal: human labels and progressive historical traces without fusing rows."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from operations.models import OperationsAuditLog
from organizations.models import Organization


class PlatformJournalPresentationTests(TestCase):
    def setUp(self):
        user = get_user_model()
        self.operator = user.objects.create_user(username="journal-operator", password="test-only",
                                                 first_name="Aline", last_name="Kasongo")
        self.visitor = user.objects.create_user(username="journal-visitor", password="test-only", is_staff=True)
        grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN,
                            granted_by=self.operator)
        self.org = Organization.objects.create(
            name="Organisation synthétique", slug="organisation-synthetique", created_by=self.operator,
        )
        for code in ("organization.lifecycle_changed", "platform.space_lifecycle_decision"):
            OperationsAuditLog.objects.create(
                actor=self.operator, target_type="organization", target_id=str(self.org.pk),
                action=code, before={"lifecycle": "active"}, after={"lifecycle": "suspended"},
                summary="Changement historique synthétique",
                metadata={"reason": "Motif de recette", "private": "non-projected-fixture"},
            )

    def test_journal_human_labels_trace_rows_preserved_and_gate(self):
        url = reverse("platform_web:audit")
        self.client.force_login(self.visitor)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.operator)
        response = self.client.get(url)
        self.assertContains(response, "Suspension d’une organisation", count=2)
        self.assertContains(response, "Aline Kasongo")
        self.assertContains(response, "<summary>Trace d’intervention</summary>", count=2, html=True)
        self.assertContains(response, "organization.lifecycle_changed")
        self.assertContains(response, "platform.space_lifecycle_decision")
        self.assertContains(response, "Motif de recette")
        self.assertNotContains(response, "non-projected-fixture")
        self.assertNotContains(response, "<td>organization.lifecycle_changed</td>", html=True)
        self.assertEqual(OperationsAuditLog.objects.filter(target_id=str(self.org.pk)).count(), 2)

    def test_investigation_detail_reuses_same_journal_and_human_state(self):
        self.client.force_login(self.operator)
        response = self.client.get(reverse("platform_web:investigation-space", args=[self.org.pk]))
        self.assertContains(response, self.org.name)
        self.assertContains(response, self.org.get_lifecycle_display())
        self.assertContains(response, "Suspension d’une organisation", count=2)
        self.assertContains(response, "Examiner une décision sur l’organisation")
        self.assertNotContains(response, "non-projected-fixture")
