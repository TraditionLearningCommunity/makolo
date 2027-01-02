"""F09: prepare a revision using the owner without publishing or losing history."""
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from opportunities.models import OpportunityKind, OpportunityPublicationStatus
from opportunities.services import create_opportunity, create_opportunity_revision, create_opportunity_source


class PlatformRevisionPreparationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.curator = User.objects.create_user(username="f09-revision-curator")
        self.reader = User.objects.create_user(username="f09-revision-reader")
        self.mandate = grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.client.force_login(self.curator)
        self.op = create_opportunity(actor=self.curator, kind=OpportunityKind.SCHOLARSHIP)
        self.detail = reverse("platform_web:curation-detail", args=[self.op.pk])
        self.decision = reverse("platform_web:curation-decision", args=[self.op.pk])
        self.public = reverse("opportunities:detail", args=[self.op.pk])

    def payload(self, action, **kwargs):
        page = self.client.get(self.detail)
        return {"action": action, "expected_state": page.context["opportunity"].publication_status,
                "expected_version": page.context["version_token"], "reason": "Préparer recette synthétique",
                "confirm": "1", **kwargs}

    def prepare(self, title):
        return self.payload("create_revision", title=title, issuer_name="Émetteur fictif",
                            timezone_name="Africa/Lubumbashi", remote_allowed="unknown",
                            change_summary="Résumé de recette")

    def publish(self, revision):
        return self.client.post(self.decision, self.payload("publish_revision", target_id=revision.pk,
                                                             target_version=revision.created_at.isoformat()))

    def test_platform_draft_then_publication_preserves_prior_revision(self):
        page = self.client.get(self.detail)
        self.assertContains(page, 'value="create_revision"')
        self.assertIn("no-store", page["Cache-Control"])
        payload = self.prepare("Première version de recette")
        self.assertRedirects(self.client.post(self.decision, payload), self.detail)
        first = self.op.revisions.get()
        self.op.refresh_from_db()
        self.assertEqual(self.op.publication_status, OpportunityPublicationStatus.DRAFT)
        self.assertIsNone(self.op.current_revision_id)
        self.assertIsNone(first.published_at)
        self.assertEqual(self.client.get(self.public).status_code, 404)
        self.assertEqual(self.client.post(self.decision, payload).status_code, 409)
        self.assertEqual(self.op.revisions.count(), 1)
        self.assertEqual(self.publish(first).status_code, 409)
        create_opportunity_source(opportunity=self.op, actor=self.curator, source_type="official",
                                  source_name="Source fictive", url="https://example.test/f09-revision", is_primary=True)
        self.assertRedirects(self.publish(first), self.detail)
        first.refresh_from_db()
        initial_publication = first.published_at
        self.assertRedirects(self.client.post(self.decision, self.prepare("Seconde version de recette")), self.detail)
        second = self.op.revisions.get(version=2)
        self.op.refresh_from_db()
        self.assertEqual(self.op.current_revision_id, first.pk)
        self.assertIsNone(second.published_at)
        self.client.force_login(self.reader)
        public = self.client.get(self.public)
        self.assertContains(public, first.title)
        self.assertNotContains(public, second.title)
        self.client.force_login(self.curator)
        self.assertRedirects(self.publish(second), self.detail)
        self.client.force_login(self.reader)
        self.assertContains(self.client.get(self.public), second.title)
        first.refresh_from_db()
        self.assertEqual(first.published_at, initial_publication)
        self.assertEqual(first.title, "Première version de recette")
        audit = OperationsAuditLog.objects.get(action="platform.opportunity.create_revision",
                                                after__owner_target=str(second.pk))
        self.assertEqual(audit.target_id, str(self.op.pk))
        self.assertEqual(audit.after["state"], OpportunityPublicationStatus.PUBLISHED)

    def test_legacy_revision_creation_invalidates_prior_publication_review(self):
        first = create_opportunity_revision(opportunity=self.op, actor=self.curator, title="Première", issuer_name="Fixture")
        create_opportunity_source(opportunity=self.op, actor=self.curator, source_type="official",
                                  source_name="Source fictive", url="https://example.test/f09-review", is_primary=True)
        old = self.payload("publish_revision", target_id=first.pk, target_version=first.created_at.isoformat())
        self.assertEqual(self.client.post(reverse("opportunities:staff-revision-create", args=[self.op.pk]), {
            "title": "Nouvelle", "issuer_name": "Fixture", "timezone_name": "Africa/Lubumbashi",
            "remote_allowed": "unknown",
        }).status_code, 302)
        result = self.client.post(self.decision, old)
        self.assertEqual(result.status_code, 409)
        first.refresh_from_db()
        self.assertIsNone(first.published_at)
        self.assertEqual(self.op.revisions.count(), 2)

    def test_invalid_and_limited_or_revoked_manage_are_refused(self):
        invalid = self.prepare("Titre")
        invalid["timezone_name"] = "Invalid/Zone"
        self.assertEqual(self.client.post(self.decision, invalid).status_code, 409)
        no_title = self.prepare("")
        self.assertEqual(self.client.post(self.decision, no_title).status_code, 400)
        permitted = self.prepare("Révision revue")
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code__in=(PermissionCode.OPPORTUNITIES_SOURCES_VERIFY, PermissionCode.PLATFORM_MANAGE)).delete()
        self.assertNotContains(self.client.get(self.detail), 'value="create_revision"')
        self.assertEqual(self.client.post(self.decision, permitted).status_code, 403)
        with self.assertRaises(PermissionDenied):
            create_opportunity_revision(opportunity=self.op, actor=self.curator, title="Fixture", issuer_name="Fixture",
                                        expected_opportunity_version=permitted["expected_version"])
        self.assertEqual(self.op.revisions.count(), 0)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.decision, permitted).status_code, 403)

    def test_exact_manage_authority_and_preparation_conflict_preserves_proposal(self):
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.OPPORTUNITIES_MANAGE).delete()
        old = self.prepare("Proposition en cours")
        fresh = self.prepare("Autre proposition")
        self.assertRedirects(self.client.post(self.decision, fresh), self.detail)
        result = self.client.post(self.decision, old)
        self.assertEqual(result.status_code, 409)
        self.assertContains(result, "Proposition en cours", status_code=409)
        self.assertTrue(result.context["revision_create_form"].is_bound)
        self.assertEqual(self.op.revisions.count(), 1)
        self.assertEqual(self.op.revisions.get().title, "Autre proposition")
