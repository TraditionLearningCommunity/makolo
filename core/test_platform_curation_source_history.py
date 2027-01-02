"""F09: exact source observation history does not alter owner lifecycle."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from opportunities.models import OpportunityKind
from opportunities.services import (
    create_opportunity, create_opportunity_source, record_source_check,
)


class PlatformSourceHistoryTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.curator = User.objects.create_user(username="source-history-curator")
        self.reader = User.objects.create_user(username="source-history-reader")
        self.mandate = grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.client.force_login(self.curator)
        self.op = create_opportunity(actor=self.curator, kind=OpportunityKind.SCHOLARSHIP)
        self.source = create_opportunity_source(opportunity=self.op, actor=self.curator,
            source_type="official", source_name="Référence synthétique",
            url="https://example.test/private-path?token=synthetic-secret-token")
        self.detail = reverse("platform_web:curation-detail", args=[self.op.pk])

    def history(self, op, source):
        # Literal route makes absence of the owner page reproducible before implementation.
        return f"{reverse('platform_web:curation-detail', args=[op.pk])}sources/{source.pk}/"

    def test_exact_paginated_observations_preserve_current_status(self):
        old = record_source_check(source=self.source, result="unreachable", checked_by=self.curator,
            note="synthetic-private-check-note", fingerprint="synthetic-private-check-fingerprint")
        for i in range(30):
            record_source_check(source=self.source, result="unchanged" if i==29 else "changed")
        self.source.refresh_from_db()
        self.op.refresh_from_db()
        state = (self.op.updated_at, self.op.publication_status, self.source.status, self.source.updated_at)
        count = OperationsAuditLog.objects.count()
        path = self.history(self.op, self.source)
        self.assertContains(self.client.get(self.detail), path)
        ids = []
        for number, length in ((1,25),(2,6)):
            response = self.client.get(path, {"page": number})
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Référence synthétique")
            self.assertContains(response, "État actuel de la source")
            self.assertContains(response, "Historique des contrôles enregistrés")
            self.assertNotContains(response, "synthetic-secret-token")
            self.assertNotContains(response, "synthetic-private-check-note")
            self.assertNotContains(response, "synthetic-private-check-fingerprint")
            self.assertIn("no-store", response["Cache-Control"])
            self.assertEqual(response.context["checks"].paginator.count, 31)
            self.assertEqual(len(response.context["checks"]), length)
            ids.extend(row.pk for row in response.context["checks"])
        self.assertEqual(len(set(ids)),31)
        self.assertIn(old.pk, ids)
        self.assertEqual(ids[-1],old.pk)
        self.op.refresh_from_db()
        self.source.refresh_from_db()
        self.assertEqual((self.op.updated_at,self.op.publication_status,self.source.status,self.source.updated_at),state)
        self.assertEqual(OperationsAuditLog.objects.count(),count)

    def test_matching_dossier_only_empty_history_and_explicit_authority(self):
        other = create_opportunity(actor=self.curator, kind=OpportunityKind.SCHOLARSHIP)
        foreign = create_opportunity_source(opportunity=other, actor=self.curator,
            source_type="official", source_name="Autre référence", url="https://example.test/other")
        record_source_check(source=foreign, result="removed", checked_by=self.curator)
        path = self.history(self.op, self.source)
        response = self.client.get(path)
        self.assertContains(response, "Aucun contrôle enregistré")
        self.assertNotContains(response, foreign.source_name)
        self.assertEqual(self.client.get(self.history(self.op, foreign)).status_code, 404)
        self.assertEqual(self.client.post(path, {}).status_code,405)
        # The canonical curator detail contract allows specialized curation authorities.
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.OPPORTUNITIES_SOURCES_VERIFY).delete()
        self.assertContains(self.client.get(self.detail),path)
        self.assertEqual(self.client.get(path).status_code,200)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(path).status_code,403)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(path).status_code,403)
