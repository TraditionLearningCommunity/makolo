"""Reviewed designation without duplicate provenance, publication, or implicit reactivation."""
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from opportunities.models import OpportunityKind, OpportunityPublicationStatus
from opportunities.services import (
    create_opportunity, create_opportunity_revision, create_opportunity_source,
    promote_opportunity_source, publish_opportunity_revision, record_source_check,
)


class PlatformPrimarySourceTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.curator = users.objects.create_user(username="primary-source-curator")
        self.reader = users.objects.create_user(username="primary-source-reader")
        self.mandate = grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.op = create_opportunity(actor=self.curator, kind=OpportunityKind.JOB)
        self.rev = create_opportunity_revision(opportunity=self.op, actor=self.curator, title="Première", issuer_name="Fixture")
        self.old = self.source("Ancienne principale", is_primary=True)
        self.new = self.source("Référence secondaire", verified=True)
        self.other = self.source("Autre secondaire")
        self.detail = reverse("platform_web:curation-detail", args=[self.op.pk])
        self.action = reverse("platform_web:curation-decision", args=[self.op.pk])
        self.public = reverse("opportunities:detail", args=[self.op.pk])
        self.client.force_login(self.curator)

    def source(self, title, **kwargs):
        return create_opportunity_source(opportunity=self.op, actor=self.curator, source_type="official",
            source_name=title, url="https://example.test/private?token=synthetic-private", **kwargs)

    def payload(self, action, target, **kwargs):
        self.op.refresh_from_db()
        target.refresh_from_db()
        return {"action": action, "expected_state": self.op.publication_status,
                "expected_version": self.op.updated_at.isoformat(), "target_id": target.pk,
                "target_version": target.updated_at.isoformat(), "reason": "Motif de recette", "confirm": "1", **kwargs}

    def publication(self):
        self.op.refresh_from_db()
        return {"action": "publish_revision", "expected_state": self.op.publication_status,
                "expected_version": self.op.updated_at.isoformat(), "target_id": self.rev.pk,
                "target_version": self.rev.created_at.isoformat(), "reason": "Publication de recette", "confirm": "1"}

    def test_existing_secondary_preserves_provenance_and_requires_separate_publication(self):
        self.assertNotContains(self.client.get(self.detail), "Désigner comme source principale")
        record_source_check(source=self.old, result="removed", checked_by=self.curator)
        check = record_source_check(source=self.new, result="unchanged", checked_by=self.curator)
        self.new.refresh_from_db()
        before = (self.new.pk, self.new.verified_at, self.new.verified_by_id,
                  self.new.discovered_at, self.new.last_checked_at, self.new.url)
        self.assertContains(self.client.get(self.detail), "Désigner comme source principale")
        self.assertNotContains(self.client.get(self.detail), "synthetic-private")
        old_review = self.publication()
        payload = self.payload("promote_source", self.new)
        self.assertRedirects(self.client.post(self.action, payload), self.detail)
        self.assertEqual(self.client.post(self.action, payload).status_code, 409)
        self.new.refresh_from_db()
        self.old.refresh_from_db()
        self.op.refresh_from_db()
        self.assertEqual((self.new.pk, self.new.verified_at, self.new.verified_by_id,
                          self.new.discovered_at, self.new.last_checked_at, self.new.url), before)
        self.assertTrue(self.new.is_primary)
        self.assertTrue(self.old.is_primary)
        self.assertEqual(self.old.status, "removed")
        self.assertEqual(self.op.sources.count(), 3)
        self.assertEqual(list(self.new.checks.values_list("pk", flat=True)), [check.pk])
        self.assertEqual(self.op.publication_status, OpportunityPublicationStatus.DRAFT)
        self.assertEqual(self.client.get(self.public).status_code, 404)
        self.assertEqual(self.client.post(self.action, old_review).status_code, 409)
        self.assertRedirects(self.client.post(self.action, self.publication()), self.detail)
        self.client.force_login(self.reader)
        self.assertContains(self.client.get(self.public), self.new.source_name)
        audit = OperationsAuditLog.objects.get(action="platform.opportunity.promote_source")
        self.assertEqual(audit.target_id, str(self.op.pk))
        self.assertEqual(audit.after["owner_target"], str(self.new.pk))
        self.assertFalse(audit.before["source_primary"])
        self.assertTrue(audit.after["source_primary"])
        self.assertEqual(audit.after["source_status"], "active")

    def test_published_reference_changes_only_with_explicit_designation_and_reactivation_refused(self):
        publish_opportunity_revision(opportunity=self.op, revision=self.rev, actor=self.curator)
        self.rev.refresh_from_db()
        previous_published = self.rev.published_at
        record_source_check(source=self.old, result="unreachable", checked_by=self.curator)
        self.assertContains(self.client.get(self.public), "Aucune source principale active")
        focus = f"{self.detail}?source={self.other.pk}#sources"
        action = f"{self.action}?source={self.other.pk}"
        self.assertContains(self.client.get(focus), "Elle deviendra la source présentée")
        self.assertEqual(self.client.post(action, self.payload("promote_source", self.new)).status_code, 404)
        self.assertEqual(self.client.post(action, self.payload("promote_source", self.other))["Location"], focus)
        self.assertContains(self.client.get(self.public), self.other.source_name)
        self.other.refresh_from_db()
        self.rev.refresh_from_db()
        self.assertEqual(self.rev.published_at, previous_published)
        self.assertIsNone(self.other.verified_at)
        self.assertFalse(self.other.checks.exists())
        previous_checks = self.old.checks.count()
        response = self.client.post(self.action, self.payload("check_source", self.old, source_result="unchanged"))
        self.assertEqual(response.status_code, 409)
        self.assertContains(response, "La réactivation exige un arbitrage", status_code=409)
        self.old.refresh_from_db()
        self.assertEqual(self.old.status, "unreachable")
        self.assertEqual(self.old.checks.count(), previous_checks)
        self.assertTrue(self.old.is_primary)
        self.assertEqual(self.op.sources.filter(is_primary=True, status="active").count(), 1)

    def test_no_active_replacement_wrong_parent_or_permission(self):
        self.assertEqual(self.client.post(self.action, self.payload("promote_source", self.new)).status_code, 409)
        record_source_check(source=self.old, result="removed", checked_by=self.curator)
        record_source_check(source=self.new, result="changed", checked_by=self.curator)
        self.assertEqual(self.client.post(self.action, self.payload("promote_source", self.new)).status_code, 409)
        foreign_op = create_opportunity(actor=self.curator, kind=OpportunityKind.JOB)
        foreign = create_opportunity_source(opportunity=foreign_op, actor=self.curator, source_type="official",
            source_name="Autre", url="https://example.test/other")
        self.assertEqual(self.client.post(self.action, self.payload("promote_source", foreign)).status_code, 404)
        payload = self.payload("promote_source", self.other)
        RolePermission.objects.filter(role=self.mandate.role).exclude(permission__code=PermissionCode.OPPORTUNITIES_SOURCES_VERIFY).delete()
        self.assertEqual(self.client.get(self.detail).status_code, 200)
        self.assertNotContains(self.client.get(self.detail), "Désigner comme source principale")
        self.assertEqual(self.client.post(self.action, payload).status_code, 403)
        with self.assertRaises(PermissionDenied):
            promote_opportunity_source(opportunity=self.op, source=self.other, actor=self.curator,
                expected_opportunity_version=payload["expected_version"], expected_source_version=payload["target_version"])
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.action, payload).status_code, 403)
        self.assertFalse(OperationsAuditLog.objects.filter(action="platform.opportunity.promote_source").exists())
        self.other.refresh_from_db()
        self.assertFalse(self.other.is_primary)
