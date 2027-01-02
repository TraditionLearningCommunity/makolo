"""Protected Trust evidence continuity and reviewed-version invalidation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from journeys.storage import PrivateArtifactStorage
from operations.models import OperationsAuditLog
from organizations.models import Organization, OrganizationVerificationStatus
from trust.models import DisputeStatus, ReportCategory, TrustEvidence, VerificationClaimType, VerificationStatus
from trust.services import attach_trust_evidence, create_report, open_dispute, request_verification


class PlatformTrustEvidenceReviewTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.reviewer = User.objects.create_user(username="fixture-reviewer")
        self.mandate = grant_platform_role(profile=self.reviewer, role=SystemRoleCode.PLATFORM_ADMIN)
        self.owner = User.objects.create_user(username="fixture-trust-owner")
        self.other = User.objects.create_user(username="fixture-trust-outsider")
        self.curator = User.objects.create_user(username="fixture-unrelated-curator")
        grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.space = Organization.objects.create(name="Fixture Trust evidence Space", created_by=self.owner)
        grant_space_role(profile=self.owner, space=self.space, role=SystemRoleCode.SPACE_OWNER)
        self.client.force_login(self.reviewer)
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        with override_settings(MEDIA_ROOT=str(Path(temporary.name) / "public")):
            storage = PrivateArtifactStorage()
        patcher = patch.object(TrustEvidence._meta.get_field("file"), "storage", storage)
        patcher.start()
        self.addCleanup(patcher.stop)

    def file(self, index):
        return SimpleUploadedFile(f"fixture-private-name-{index}.pdf", b"%PDF-1.4\nprivate-fixture-content", content_type="application/pdf")

    def case(self, kind, obj):
        return reverse("platform_web:trust-case", kwargs={"case_type": kind, "pk": obj.pk})

    def attach(self, index, **parent):
        return attach_trust_evidence(actor=self.owner, uploaded_file=self.file(index), **parent)

    def payload(self, url, action, **extra):
        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        return {"action": action, "reason": "Fixture human review", "confirm": "1", "version_token": page.context["version_token"], **extra}

    def test_every_authorized_piece_and_stale_verification_after_attachment(self):
        claim = request_verification(actor=self.owner, subject_space=self.space, claim_type=VerificationClaimType.ORGANIZATION_IDENTITY)
        url = self.case("verification", claim)
        self.assertContains(self.client.get(url), "Aucune pièce associée")
        items = [self.attach(i, verification_claim=claim) for i in range(35)]
        page1 = self.client.get(url)
        page2 = self.client.get(url, {"evidence_page": 2})
        self.assertEqual(page1.context["evidence_page"].paginator.count, 35)
        self.assertEqual(len(page1.context["evidence_ids"]), 30)
        self.assertEqual(len(page2.context["evidence_ids"]), 5)
        ids = page1.context["evidence_ids"] + page2.context["evidence_ids"]
        self.assertEqual(len(set(ids)), 35)
        self.assertEqual(set(ids), {item.pk for item in items})
        self.assertContains(page2, "Consulter la pièce 31")
        self.assertContains(page1, "evidence_page=2#trust-evidence")
        for response in (page1, page2):
            self.assertIn("no-store", response["Cache-Control"])
            self.assertNotContains(response, "fixture-private-name")
            self.assertNotContains(response, "private-fixture-content")
            self.assertNotContains(response, "trust/private-evidence")
        download = reverse("trust:evidence-download", args=[ids[-1]])
        response = self.client.get(download)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), b"%PDF-1.4\nprivate-fixture-content")
        self.assertIn("no-store", response["Cache-Control"])
        for user in (self.other, self.curator):
            unauthorized = Client()
            unauthorized.force_login(user)
            self.assertEqual(unauthorized.get(url).status_code, 403)
            self.assertEqual(unauthorized.get(download).status_code, 403)
        claim.refresh_from_db()
        reviewed_at = claim.updated_at
        old = self.payload(url, "verify", reason_code="fixture_verified")
        with self.assertRaises(PermissionDenied):
            attach_trust_evidence(actor=self.other, uploaded_file=self.file("forbidden"), verification_claim=claim)
        claim.refresh_from_db()
        self.assertEqual(claim.updated_at, reviewed_at)
        self.attach("new", verification_claim=claim)
        claim.refresh_from_db()
        self.assertGreater(claim.updated_at, reviewed_at)
        self.assertEqual(claim.status, VerificationStatus.REQUESTED)
        self.assertEqual(self.client.post(url, old).status_code, 409)
        self.assertFalse(OperationsAuditLog.objects.filter(target_type="trust_verification", target_id=str(claim.pk), action="platform.trust.verification.verify").exists())
        self.assertEqual(self.client.post(url, self.payload(url, "verify", reason_code="fixture_verified")).status_code, 302)
        claim.refresh_from_db()
        self.space.refresh_from_db()
        self.assertEqual(claim.status, VerificationStatus.VERIFIED)
        self.assertEqual(self.space.verification_status, OrganizationVerificationStatus.VERIFIED)
        self.assertEqual(claim.evidence.count(), 36)
        self.assertEqual(OperationsAuditLog.objects.filter(target_type="trust_verification", target_id=str(claim.pk), action="platform.trust.verification.verify").count(), 1)
        # Existing attachment semantics do not silently reopen a final decision.
        self.attach("after-decision", verification_claim=claim)
        claim.refresh_from_db()
        self.assertEqual(claim.status, VerificationStatus.VERIFIED)
        self.assertEqual(claim.evidence.count(), 37)
        revoke_mandate(mandate=self.mandate, actor=self.reviewer)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(download).status_code, 403)
        owner = Client()
        owner.force_login(self.owner)
        self.assertEqual(owner.get(download).status_code, 200)

    def test_dispute_links_report_and_review_detects_new_report_evidence(self):
        report = create_report(actor=self.owner, category=ReportCategory.OTHER, description="Fixture report", space=self.space)
        first = self.attach("report-first", report=report)
        dispute = open_dispute(report=report, actor=self.reviewer)
        report_url = self.case("report", report)
        dispute_url = self.case("dispute", dispute)
        page = self.client.get(dispute_url)
        self.assertContains(page, report_url + "#trust-evidence")
        self.assertNotContains(page, "fixture-private-name")
        self.assertNotContains(page, reverse("trust:evidence-download", args=[first.pk]))
        self.assertContains(self.client.get(report_url), reverse("trust:evidence-download", args=[first.pk]))
        old = self.payload(dispute_url, "decide", decision_code="fixture_decision", decision_summary="Fixture decision", remedy_code="no_action")
        self.attach("report-new", report=report)
        self.assertEqual(self.client.post(dispute_url, old).status_code, 409)
        dispute.refresh_from_db()
        self.assertEqual(dispute.status, DisputeStatus.OPEN)
        self.assertFalse(OperationsAuditLog.objects.filter(action="platform.trust.dispute.decide", target_id=str(dispute.pk)).exists())
        self.assertEqual(self.client.post(dispute_url, self.payload(dispute_url, "decide",
            decision_code="fixture_decision", decision_summary="Fixture decision", remedy_code="no_action")).status_code, 302)
        dispute.refresh_from_db()
        self.assertEqual(dispute.status, DisputeStatus.DECIDED)
        self.assertEqual(dispute.report_id, report.pk)
        self.assertEqual(report.evidence.count(), 2)
        self.assertEqual(OperationsAuditLog.objects.filter(action="platform.trust.dispute.decide", target_id=str(dispute.pk)).count(), 1)
