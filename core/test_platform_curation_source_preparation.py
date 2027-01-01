"""F09: reviewed source preparation is one step of canonical publication."""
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
    create_opportunity, create_opportunity_revision, create_opportunity_source, record_source_check,
)


class PlatformCurationSourcePreparationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.curator = User.objects.create_user(username="f09-source-curator")
        cls.reader = User.objects.create_user(username="f09-source-reader")
        cls.mandate = grant_platform_role(profile=cls.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)

    def setUp(self):
        self.client.force_login(self.curator)
        self.op = create_opportunity(actor=self.curator, kind=OpportunityKind.SCHOLARSHIP)
        self.rev = create_opportunity_revision(opportunity=self.op, actor=self.curator,
                                               title="Bourse F09 de recette", issuer_name="Émetteur fictif")
        self.detail = reverse("platform_web:curation-detail", args=[self.op.pk])
        self.decision = reverse("platform_web:curation-decision", args=[self.op.pk])
        self.public = reverse("opportunities:detail", args=[self.op.pk])

    def _payload(self, action, **kwargs):
        response = self.client.get(self.detail)
        self.assertEqual(response.status_code, 200)
        return {"action": action, "expected_state": response.context["opportunity"].publication_status,
                "expected_version": response.context["version_token"], "reason": "Recette synthétique F09",
                "confirm": "1", **kwargs}

    def _source_payload(self, **kwargs):
        return self._payload("create_source", source_type="official", source_name="Source de recette",
                             url="https://example.test/f09-source", is_primary="on", **kwargs)

    def _publish_payload(self):
        return self._payload("publish_revision", target_id=self.rev.pk, target_version=self.rev.created_at.isoformat())

    def test_source_preparation_from_operator_dossier_then_distinct_publication(self):
        old_publication = self._publish_payload()
        response = self.client.get(self.detail)
        self.assertContains(response, 'value="create_source"')
        self.assertNotContains(response, 'name="verified"')
        self.assertEqual(self.client.get(self.public).status_code, 404)
        self.assertEqual(self.client.post(self.decision, old_publication).status_code, 409)
        source_payload = self._source_payload(verified="on")  # no claim of verification can be made here
        with self.assertRaises(ValidationError):
            create_opportunity_source(opportunity=self.op, actor=self.curator, source_type="official",
                source_name="Source non contrôlée", url="https://example.test/f09-unchecked", verified=True,
                expected_opportunity_version=source_payload["expected_version"])
        self.assertEqual(self.op.sources.count(), 0)
        self.assertRedirects(self.client.post(self.decision, source_payload), self.detail)
        source = self.op.sources.get()
        self.assertTrue(source.is_primary)
        self.assertIsNone(source.verified_at)
        self.assertIsNone(source.verified_by)
        self.assertIsNone(source.last_checked_at)
        self.assertEqual(source.checks.count(), 0)
        self.op.refresh_from_db()
        self.rev.refresh_from_db()
        self.assertEqual(self.op.publication_status, OpportunityPublicationStatus.DRAFT)
        self.assertIsNone(self.rev.published_at)
        self.assertEqual(self.client.get(self.public).status_code, 404)
        self.assertEqual(self.client.post(self.decision, source_payload).status_code, 409)
        self.assertEqual(self.op.sources.count(), 1)
        self.assertEqual(self.client.post(self.decision, old_publication).status_code, 409)
        fresh_publication = self._publish_payload()
        self.assertRedirects(self.client.post(self.decision, fresh_publication), self.detail)
        self.client.force_login(self.reader)
        public = self.client.get(self.public)
        self.assertContains(public, self.rev.title)
        self.assertEqual(public.context["opportunity"].pk, self.op.pk)
        audit = OperationsAuditLog.objects.get(action="platform.opportunity.create_source", target_id=str(self.op.pk))
        self.assertEqual(audit.after["owner_target"], str(source.pk))
        self.assertNotIn(source.url, str(audit.metadata))

    def test_legacy_source_create_invalidates_review_without_mutating_revision(self):
        previous_review = self._publish_payload()
        self.assertEqual(self.client.post(reverse("opportunities:staff-source-create", args=[self.op.pk]), {
            "source_type": "official", "source_name": "Source historique compatible",
            "url": "https://example.test/legacy-f09", "is_primary": "on",
        }).status_code, 302)
        self.assertEqual(self.op.sources.count(), 1)
        self.assertEqual(self.client.post(self.decision, previous_review).status_code, 409)
        self.rev.refresh_from_db()
        self.assertIsNone(self.rev.published_at)
        self.assertRedirects(self.client.post(self.decision, self._publish_payload()), self.detail)

    def test_validation_duplicate_primary_and_limited_or_revoked_authority(self):
        invalid = self._source_payload()
        invalid["url"] = "not-a-url"
        self.assertEqual(self.client.post(self.decision, invalid).status_code, 400)
        no_confirmation = self._source_payload()
        no_confirmation["confirm"] = ""
        self.assertEqual(self.client.post(self.decision, no_confirmation).status_code, 400)
        self.assertEqual(self.op.sources.count(), 0)
        self.assertRedirects(self.client.post(self.decision, self._source_payload()), self.detail)
        duplicate = self._source_payload()
        duplicate["source_name"] = "Autre source primaire"
        duplicate["url"] = "https://example.test/f09-second"
        self.assertEqual(self.client.post(self.decision, duplicate).status_code, 409)
        self.assertEqual(self.op.sources.count(), 1)
        self.assertEqual(OperationsAuditLog.objects.filter(action="platform.opportunity.create_source").count(), 1)
        prepared = self._source_payload()
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code__in=(PermissionCode.OPPORTUNITIES_SOURCES_VERIFY, PermissionCode.PLATFORM_MANAGE)).delete()
        self.assertNotContains(self.client.get(self.detail), 'value="create_source"')
        self.assertEqual(self.client.post(self.decision, prepared).status_code, 403)
        with self.assertRaises(PermissionDenied):
            create_opportunity_source(opportunity=self.op, actor=self.curator, source_type="official",
                                      source_name="Source limitée", url="https://example.test/f09-limited",
                                      expected_opportunity_version=prepared["expected_version"])
        # The older authority contract is not changed here. A verify-only
        # actor (without the historical platform authority) is still refused.
        RolePermission.objects.filter(role=self.mandate.role, permission__code=PermissionCode.PLATFORM_MANAGE).delete()
        self.assertEqual(self.client.post(reverse("opportunities:staff-source-create", args=[self.op.pk]), {
            "source_type": "official", "source_name": "Source limitée", "url": "https://example.test/f09-limited",
        }).status_code, 302)
        self.assertEqual(self.op.sources.count(), 1)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.decision, prepared).status_code, 403)
        self.assertEqual(self.op.sources.count(), 1)

    def test_new_secondary_source_preserves_existing_publication_checks_and_history(self):
        primary = create_opportunity_source(opportunity=self.op, actor=self.curator, source_type="official",
            source_name="Provenance initiale", url="https://example.test/f09-initial", is_primary=True)
        check = record_source_check(source=primary, result="unchanged", checked_by=self.curator, note="Constat historique")
        self.assertRedirects(self.client.post(self.decision, self._publish_payload()), self.detail)
        self.rev.refresh_from_db()
        old_publication = self.rev.published_at
        primary.refresh_from_db()
        old_source = (primary.updated_at, primary.status, primary.url, primary.last_checked_at)
        payload = self._source_payload()
        payload.pop("is_primary")
        self.assertRedirects(self.client.post(self.decision, payload), self.detail)
        self.op.refresh_from_db()
        self.rev.refresh_from_db()
        primary.refresh_from_db()
        check.refresh_from_db()
        self.assertEqual(self.op.current_revision_id, self.rev.pk)
        self.assertEqual(self.op.publication_status, OpportunityPublicationStatus.PUBLISHED)
        self.assertEqual(self.rev.published_at, old_publication)
        self.assertEqual((primary.updated_at, primary.status, primary.url, primary.last_checked_at), old_source)
        self.assertEqual(check.note, "Constat historique")
        self.assertEqual(primary.checks.count(), 1)
        self.assertEqual(self.op.sources.count(), 2)
        self.assertEqual(self.op.sources.filter(is_primary=True, status="active").count(), 1)
        self.client.force_login(self.reader)
        self.assertContains(self.client.get(self.public), self.rev.title)

    def test_reviewed_management_right_is_sufficient_without_general_platform_manage(self):
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.OPPORTUNITIES_MANAGE).delete()
        self.assertContains(self.client.get(self.detail), 'value="create_source"')
        self.assertRedirects(self.client.post(self.decision, self._source_payload()), self.detail)
        self.assertEqual(self.op.sources.count(), 1)

    def test_legacy_source_check_refreshes_dossier_before_publication(self):
        primary = create_opportunity_source(opportunity=self.op, actor=self.curator, source_type="official",
            source_name="Source à relire", url="https://example.test/f09-review", is_primary=True)
        previous_review = self._publish_payload()
        result = self.client.post(reverse("opportunities:staff-source-check", args=[self.op.pk, primary.pk]),
            {"result": "unchanged", "note": "Observation synthétique"})
        self.assertEqual(result.status_code, 302)
        self.assertEqual(primary.checks.count(), 1)
        self.op.refresh_from_db()
        self.assertNotEqual(self.op.updated_at.isoformat(), previous_review["expected_version"])
        self.assertEqual(self.client.post(self.decision, previous_review).status_code, 409)
        self.rev.refresh_from_db()
        self.assertIsNone(self.rev.published_at)
        self.assertRedirects(self.client.post(self.decision, self._publish_payload()), self.detail)

    def test_owner_background_observation_updates_only_its_dossier(self):
        primary = create_opportunity_source(opportunity=self.op, actor=self.curator, source_type="official",
            source_name="Source publique", url="https://example.test/f09-background", is_primary=True)
        self.assertRedirects(self.client.post(self.decision, self._publish_payload()), self.detail)
        self.op.refresh_from_db()
        before = (self.op.updated_at, self.op.publication_status, self.op.current_revision_id)
        other = create_opportunity(actor=self.curator, kind=OpportunityKind.SCHOLARSHIP)
        other_version = other.updated_at
        check = record_source_check(source=primary, result="changed", note="Constat de recette")
        self.op.refresh_from_db()
        other.refresh_from_db()
        primary.refresh_from_db()
        self.assertNotEqual(self.op.updated_at, before[0])
        self.assertEqual((self.op.publication_status, self.op.current_revision_id), before[1:])
        self.assertEqual(other.updated_at, other_version)
        self.assertEqual(primary.status, "changed")
        self.assertIsNone(check.checked_by_id)
        self.assertEqual(primary.checks.count(), 1)
