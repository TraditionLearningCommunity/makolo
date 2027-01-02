"""Platform Trust must report actual owner effects, including no-op outcomes."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from operations.models import OperationsAuditLog
from organizations.models import Organization
from trust.models import Dispute, ReportCategory, ReportStatus, VerificationClaimType
from trust.services import create_report, resolve_report, request_verification, decide_dispute, close_dispute


class PlatformTrustOwnerEffectTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model()
        cls.owner = user.objects.create_user(
            username="trust-effect-owner", email="trust-effect-owner@example.test",
            password="fixture-only",
        )
        cls.reviewer = user.objects.create_user(
            username="trust-effect-reviewer", email="trust-effect-reviewer@example.test",
            password="fixture-only",
        )
        cls.space = Organization.objects.create(
            name="Trust owner-effect fixture", slug="trust-effect-space",
            created_by=cls.owner,
        )
        grant_space_role(profile=cls.owner, space=cls.space, role=SystemRoleCode.SPACE_OWNER)
        cls.mandate = grant_platform_role(profile=cls.reviewer, role=SystemRoleCode.PLATFORM_ADMIN)

    def create_report(self):
        return create_report(
            actor=self.owner, space=self.space, category=ReportCategory.OTHER,
            description="Synthetic report for Platform verification",
        )

    def path(self, report):
        return reverse("platform_web:trust-case", kwargs={"case_type": "report", "pk": report.pk})

    def payload(self, report, action):
        opened = self.client.get(self.path(report))
        self.assertEqual(opened.status_code, 200)
        self.assertIn("no-store", opened["Cache-Control"])
        return {"action": action, "reason": "Human review fixture", "confirm": "1",
                "version_token": opened.context["version_token"]}

    def report_audit(self, report):
        return OperationsAuditLog.objects.filter(target_type="trust_report", target_id=str(report.pk))

    def test_terminal_report_triage_and_investigation_do_not_create_false_success(self):
        self.client.force_login(self.reviewer)
        for dismissed in (False, True):
            report = resolve_report(
                report=self.create_report(), actor=self.reviewer, resolution_code="fixture_final",
                dismissed=dismissed, private_note="PRIVATE-OWNER-NOTE",
            )
            state = report.status
            timestamp = report.updated_at
            for action in ("triage", "investigate"):
                with self.subTest(state=state, action=action):
                    before = self.report_audit(report).count()
                    response = self.client.post(self.path(report), self.payload(report, action))
                    self.assertEqual(response.status_code, 409)
                    self.assertContains(response, "Aucune nouvelle décision", status_code=409)
                    self.assertNotContains(response, "Décision Trust appliquée", status_code=409)
                    self.assertNotContains(response, "PRIVATE-OWNER-NOTE", status_code=409)
                    report.refresh_from_db()
                    self.assertEqual(report.status, state)
                    self.assertEqual(report.updated_at, timestamp)
                    self.assertEqual(self.report_audit(report).count(), before)

    def test_real_triage_audits_once_and_revocation_prevents_next_decision(self):
        self.client.force_login(self.reviewer)
        report = self.create_report()
        payload = self.payload(report, "triage")
        self.assertEqual(self.client.post(self.path(report), payload).status_code, 302)
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.TRIAGED)
        audit = self.report_audit(report).get(action="platform.trust.report.triage")
        self.assertEqual(audit.actor, self.reviewer)
        self.assertEqual(audit.before["status"], ReportStatus.OPEN)
        self.assertEqual(audit.after["status"], ReportStatus.TRIAGED)
        self.assertEqual(self.client.post(self.path(report), payload).status_code, 409)
        self.assertEqual(self.report_audit(report).count(), 1)
        next_action = self.payload(report, "investigate")
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.path(report), next_action).status_code, 403)
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.TRIAGED)
        self.assertEqual(self.report_audit(report).count(), 1)

    def test_operator_case_offers_only_current_work_and_returns_to_related_case(self):
        self.client.force_login(self.reviewer)
        report = resolve_report(
            report=self.create_report(), actor=self.reviewer, resolution_code="fixture_final",
        )
        opened = self.client.get(self.path(report))
        self.assertEqual(opened.status_code, 200)
        self.assertEqual(list(opened.context["decision_form"].fields["action"].choices),
                         [("dispute", "Ouvrir un litige")])
        event = self.client.post(self.path(report), self.payload(report, "dispute"))
        dispute = Dispute.objects.get(report=report)
        dispute_path = reverse("platform_web:trust-case", kwargs={"case_type": "dispute", "pk": dispute.pk})
        self.assertRedirects(event, dispute_path, fetch_redirect_response=False)
        detail = self.client.get(dispute_path)
        self.assertContains(detail, "Litige ouvert")
        self.assertEqual([value for value, _ in detail.context["decision_form"].fields["action"].choices],
                         ["request_info", "decide"])
        report_detail = self.client.get(self.path(report))
        self.assertContains(report_detail, dispute_path)
        self.assertNotContains(report_detail, 'name="confirm"')
        self.assertContains(report_detail, "Aucune décision à prendre ici")

        decide_dispute(dispute=dispute, actor=self.reviewer, decision_code="fixture",
                       decision_summary="Décision de recette synthétique")
        detail = self.client.get(dispute_path)
        self.assertEqual([value for value, _ in detail.context["decision_form"].fields["action"].choices],
                         ["close"])
        close_dispute(dispute=dispute, actor=self.reviewer)
        self.assertNotContains(self.client.get(dispute_path), 'name="confirm"')

    def test_verification_labels_follow_owner_state_and_review_responsibility(self):
        claim = request_verification(actor=self.owner, subject_profile=self.owner,
                                     claim_type=VerificationClaimType.PROFILE_IDENTITY)
        path = reverse("platform_web:trust-case", kwargs={"case_type": "verification", "pk": claim.pk})
        self.client.force_login(self.reviewer)
        opened = self.client.get(path)
        self.assertEqual([value for value, _ in opened.context["decision_form"].fields["action"].choices],
                         ["review", "verify", "reject"])
        report = self.create_report()
        opened = self.client.get(self.path(report))
        self.assertContains(opened, "Trier")
        self.assertNotContains(opened, "Cible et état owner")

    def test_distinct_dispute_is_owner_effect_even_when_report_is_unchanged(self):
        self.client.force_login(self.reviewer)
        report = self.create_report()
        timestamp = report.updated_at
        payload = self.payload(report, "dispute")
        self.assertEqual(self.client.post(self.path(report), payload).status_code, 302)
        report.refresh_from_db()
        self.assertEqual(report.updated_at, timestamp)
        self.assertEqual(report.status, ReportStatus.OPEN)
        dispute = Dispute.objects.get(report=report)
        audit = self.report_audit(report).get(action="platform.trust.report.dispute")
        self.assertEqual(audit.after["related_id"], str(dispute.pk))
        self.assertEqual(self.client.post(self.path(report), payload).status_code, 409)
        self.assertEqual(Dispute.objects.filter(report=report).count(), 1)
        self.assertEqual(self.report_audit(report).count(), 1)
