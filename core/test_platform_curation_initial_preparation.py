from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import can, revoke_mandate
from operations.models import OperationsAuditLog
from opportunities.models import Opportunity, OpportunityKind, OpportunityPublicationStatus


class PlatformCurationInitialPreparationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.curator = User.objects.create_user(username="curation-create-operator")
        self.mandate = grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.client.force_login(self.curator)

    @property
    def url(self):
        return reverse("platform_web:curation-create")

    def test_specialized_curator_creates_only_draft_and_remains_in_platform(self):
        self.assertTrue(can(self.curator, PermissionCode.OPPORTUNITIES_MANAGE))
        self.assertFalse(can(self.curator, PermissionCode.PLATFORM_MANAGE))
        landing = self.client.get(reverse("platform_web:curation"))
        self.assertContains(landing, self.url)
        result = self.client.post(self.url, {"kind": OpportunityKind.JOB})
        draft = Opportunity.objects.get(created_by=self.curator)
        self.assertRedirects(result, reverse("platform_web:curation-detail", args=[draft.pk]))
        self.assertEqual(draft.publication_status, OpportunityPublicationStatus.DRAFT)
        self.assertIsNone(draft.current_revision_id)
        self.assertIsNone(draft.published_at)
        self.assertFalse(draft.revisions.exists())
        self.assertFalse(draft.sources.exists())
        self.assertEqual(self.client.get(reverse("opportunities:detail", args=[draft.pk])).status_code, 404)
        log = OperationsAuditLog.objects.get(action="platform.opportunity.create", target_id=str(draft.pk))
        self.assertEqual(log.actor_id, self.curator.pk)
        self.assertEqual(log.after["state"], OpportunityPublicationStatus.DRAFT)

    def test_invalid_forged_and_unauthorized_creation_refused(self):
        self.assertEqual(self.client.post(self.url, {"kind": "invented"}).status_code, 400)
        self.assertEqual(self.client.post(self.url, {"kind": OpportunityKind.JOB, "publication_status": "published"}).status_code, 400)
        self.assertFalse(Opportunity.objects.filter(created_by=self.curator).exists())
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.OPPORTUNITIES_REVIEW_SUBMISSIONS,
        ).delete()
        self.assertNotContains(self.client.get(reverse("platform_web:curation")), self.url)
        self.assertEqual(self.client.post(self.url, {"kind": OpportunityKind.JOB}).status_code, 403)
        revoke_mandate(mandate=self.mandate, actor=self.curator)
        self.assertEqual(self.client.post(self.url, {"kind": OpportunityKind.JOB}).status_code, 403)
        self.assertFalse(Opportunity.objects.filter(created_by=self.curator).exists())

    def test_audit_failure_rolls_back_creation_legacy_route_unchanged(self):
        with patch("core.platform_curation_views.audit_action", side_effect=RuntimeError("fixture rollback")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.url, {"kind": OpportunityKind.JOB})
        self.assertFalse(Opportunity.objects.filter(created_by=self.curator).exists())
        legacy = self.client.post(reverse("opportunities:staff-create"), {"kind": OpportunityKind.JOB})
        draft = Opportunity.objects.get(created_by=self.curator)
        self.assertRedirects(legacy, reverse("opportunities:staff-detail", args=[draft.pk]))
