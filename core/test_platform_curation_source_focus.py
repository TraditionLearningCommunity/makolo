"""Focus exactly the source selected from the existing curator attention queue."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from opportunities.models import OpportunityKind
from opportunities.services import create_opportunity, create_opportunity_source, record_source_check


class PlatformSourceFocusTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.curator = User.objects.create_user(username="source-focus-curator")
        self.mandate = grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.client.force_login(self.curator)
        self.op = create_opportunity(actor=self.curator, kind=OpportunityKind.SCHOLARSHIP)
        for index in range(30):
            create_opportunity_source(opportunity=self.op, actor=self.curator,
                source_type="official", source_name=f"A reference {index:02}", url=f"https://example.test/{index}")
        self.source = create_opportunity_source(opportunity=self.op, actor=self.curator,
            source_type="official", source_name="Z target reference", url="https://example.test/synthetic?token=fixture-private")
        record_source_check(source=self.source, result="unreachable", checked_by=self.curator)
        self.op.refresh_from_db()
        self.source.refresh_from_db()
        self.detail = reverse("platform_web:curation-detail", args=[self.op.pk])
        self.focus = f"{self.detail}?source={self.source.pk}#sources"
        self.action = f"{reverse('platform_web:curation-decision', args=[self.op.pk])}?source={self.source.pk}"
        self.history = reverse("platform_web:curation-source-history", args=[self.op.pk,self.source.pk])

    def payload(self):
        page = self.client.get(self.focus)
        self.assertEqual(page.status_code, 200)
        return {"action": "check_source", "expected_state": page.context["opportunity"].publication_status,
                "expected_version": page.context["version_token"], "target_id": self.source.pk,
                "target_version": page.context["source_rows"][0]["version"], "source_result": "unchanged",
                "reason": "Constat synthétique de source", "confirm": "1"}

    def test_queue_focus_controls_source_beyond_first_page_and_preserves_history(self):
        normal = self.client.get(self.detail)
        self.assertEqual(normal.context["source_page"].paginator.count, 31)
        self.assertNotContains(normal, self.source.source_name)
        queue = self.client.get(reverse("platform_web:curation"), {"lane": "sources"})
        self.assertContains(queue, self.focus)
        page = self.client.get(self.focus)
        self.assertEqual([row["item"].pk for row in page.context["source_rows"]], [self.source.pk])
        self.assertContains(page, self.source.source_name)
        self.assertContains(page, self.action)
        self.assertNotContains(page, "A reference 00")
        self.assertNotContains(page, "fixture-private")
        self.assertContains(page, "Voir toutes les sources")
        self.assertIn("no-store",page["Cache-Control"])
        self.assertContains(self.client.get(self.history), self.focus)
        payload = self.payload()
        publication_status = self.op.publication_status
        response = self.client.post(self.action, payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], self.focus)
        self.assertEqual(self.client.post(self.action, payload).status_code, 409)
        self.source.refresh_from_db()
        self.op.refresh_from_db()
        self.assertEqual(self.source.status, "active")
        self.assertEqual(self.source.checks.count(), 2)
        self.assertEqual(self.op.publication_status, publication_status)
        self.assertEqual(OperationsAuditLog.objects.filter(action="platform.opportunity.check_source",
            target_id=str(self.op.pk)).count(), 1)
        self.assertEqual(self.op.sources.exclude(pk=self.source.pk).filter(checks__isnull=False).count(), 0)
        self.assertContains(self.client.get(self.history), "Historique des contrôles enregistrés")

    def test_exact_parent_target_and_authority_without_new_right(self):
        foreign_op = create_opportunity(actor=self.curator, kind=OpportunityKind.SCHOLARSHIP)
        foreign = create_opportunity_source(opportunity=foreign_op, actor=self.curator,
            source_type="official", source_name="Autre source", url="https://example.test/foreign")
        self.assertEqual(self.client.get(self.detail, {"source": foreign.pk}).status_code, 404)
        self.assertEqual(self.client.get(self.detail, {"source": "invalid"}).status_code, 404)
        payload = self.payload()
        sibling = self.op.sources.exclude(pk=self.source.pk).first()
        self.assertEqual(self.client.post(self.action, {**payload, "target_id": sibling.pk,
            "target_version": sibling.updated_at.isoformat()}).status_code, 404)
        self.assertEqual(sibling.checks.count(), 0)
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.OPPORTUNITIES_REVIEW_SUBMISSIONS).delete()
        self.assertEqual(self.client.get(self.focus).status_code, 200)
        self.assertNotContains(self.client.get(self.focus), "Enregistrer le contrôle")
        self.assertEqual(self.client.post(self.action, payload).status_code, 403)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(self.focus).status_code, 403)
        self.assertEqual(self.source.checks.count(),1)
