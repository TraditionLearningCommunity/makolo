"""Ordinary Trust work, history and continuation through its Web entry point."""
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from core.platform_trust_queue import build_trust_queue
from organizations.models import Organization
from trust.models import ReportCategory, VerificationClaimType
from trust.services import create_report, decide_verification, request_verification, resolve_report


class PlatformTrustQueueTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        model = get_user_model()
        cls.owner = model.objects.create_user(username="trust-queue-owner")
        cls.reviewer = model.objects.create_user(username="trust-queue-reviewer")
        cls.space = Organization.objects.create(name="Espace Recife synthétique", slug="trust-queue-space", created_by=cls.owner)
        grant_space_role(profile=cls.owner, space=cls.space, role=SystemRoleCode.SPACE_OWNER)
        cls.mandate = grant_platform_role(profile=cls.reviewer, role=SystemRoleCode.PLATFORM_ADMIN)

    def test_completed_verification_remains_findable_for_owner_revoke_workflow(self):
        claim = request_verification(actor=self.owner, subject_space=self.space,
                                     claim_type=VerificationClaimType.ORGANIZATION_IDENTITY)
        decide_verification(claim=claim, actor=self.reviewer, verified=True,
                            reason_code="fixture", private_note="NOT-A-QUEUE-FIELD")
        case = reverse("platform_web:trust-case", kwargs={"case_type": "verification", "pk": claim.pk})
        current = render_to_string("platform/trust_queue.html", build_trust_queue(self.reviewer, {}))
        self.assertNotIn(case, current)
        history = render_to_string("platform/trust_queue.html", build_trust_queue(
            self.reviewer, {"scope": "history", "q": "Recife"}))
        self.assertIn(case, history)
        self.assertIn("Vérifiée", history)
        self.assertNotIn("NOT-A-QUEUE-FIELD", history)
        self.client.force_login(self.reviewer)
        detail = self.client.get(case)
        self.assertEqual([value for value, _ in detail.context["decision_form"].fields["action"].choices], ["revoke"])
        absent = render_to_string("platform/trust_queue.html", build_trust_queue(
            self.reviewer, {"scope": "history", "q": "absent"}))
        self.assertNotIn(case, absent)
        revoke_mandate(mandate=self.mandate)
        with self.assertRaises(PermissionDenied):
            build_trust_queue(self.reviewer, {"scope": "history"})

    def test_more_than_forty_reports_remain_reachable_and_closed_history_is_distinct(self):
        closed = create_report(actor=self.owner, space=self.space, category=ReportCategory.OTHER,
                               description="Fixture history")
        resolve_report(report=closed, actor=self.reviewer, resolution_code="fixture")
        reports = [create_report(actor=self.owner, space=self.space, category=ReportCategory.OTHER,
                                 description="Fixture work") for _ in range(41)]
        first = build_trust_queue(self.reviewer, {})
        lanes = {lane["kind"]: lane["page"] for lane in first["trust_lanes"]}
        self.assertEqual(len(lanes["report"]), 40)
        self.assertTrue(lanes["report"].has_next())
        second = build_trust_queue(self.reviewer, {"kind": "report", "page": 2})
        second_page = second["trust_lanes"][0]["page"]
        self.assertEqual(len(second_page), 1)
        self.assertEqual({item.pk for item in lanes["report"]} | {item.pk for item in second_page},
                         {report.pk for report in reports})
        history = build_trust_queue(self.reviewer, {"scope": "history", "kind": "report"})
        self.assertEqual([item.pk for item in history["trust_lanes"][0]["page"]], [closed.pk])
