"""F17/F23: scoped audit observations beside the already-authorized Trust dossier."""
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from operations.models import OperationsAuditLog
from operations.services import audit_action
from organizations.models import Organization
from trust.models import Dispute, ReportCategory, VerificationClaimType, VerificationStatus
from trust.services import create_report, request_verification, revoke_verification


class TrustDecisionHistoryTests(TestCase):
    def setUp(self):
        User=get_user_model()
        self.reviewer=User.objects.create_user(username="trust-history-reviewer")
        self.subject=User.objects.create_user(username="trust-history-subject")
        self.other=User.objects.create_user(username="trust-history-other")
        self.mandate=grant_platform_role(profile=self.reviewer,role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.reviewer)
        self.claim=request_verification(actor=self.subject,subject_profile=self.subject,
            claim_type=VerificationClaimType.PROFILE_IDENTITY)
        self.other_claim=request_verification(actor=self.other,subject_profile=self.other,
            claim_type=VerificationClaimType.PROFILE_IDENTITY)
        self.url=reverse("platform_web:trust-case",args=["verification",self.claim.pk])

    def review(self, action, **extra):
        page=self.client.get(self.url)
        return self.client.post(self.url,{"action":action, "reason":"synthetic-private-audit-reason",
            "confirm":"1","version_token":page.context["version_token"], **extra})

    def test_real_decisions_observed_without_reconstructing_or_exposing_private_notes(self):
        self.assertContains(self.client.get(self.url),"Aucune intervention Platform enregistrée")
        self.assertEqual(self.review("review").status_code,302)
        self.assertEqual(self.review("verify",reason_code="fixture",private_note="synthetic-private-trust-note").status_code,302)
        # Canonical owner may be called outside Platform; do not fabricate a Platform audit row.
        revoke_verification(claim=self.claim,actor=self.reviewer,reason_code="fixture-revoked")
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.status,VerificationStatus.REVOKED)
        response=self.client.get(self.url)
        self.assertContains(response,"Interventions Platform enregistrées")
        self.assertEqual(response.context["trust_history"].paginator.count,2)
        rows=list(response.context["trust_history"])
        self.assertEqual([row["action"] for row in rows],["Vérifier","Passer en revue"])
        self.assertEqual(rows[0]["before"],"En revue")
        self.assertEqual(rows[0]["after"],"Vérifiée")
        self.assertContains(response,"Révoquée")
        self.assertNotContains(response,"synthetic-private-trust-note")
        self.assertNotContains(response,"synthetic-private-audit-reason")
        self.assertIn("no-store",response["Cache-Control"])

    def test_exact_target_known_actions_pagination_and_double_authority(self):
        for _ in range(31):
            # Synthetic historical audit fixtures, not 31 user decisions.
            audit_action(actor=self.reviewer,action="platform.trust.verification.verify",target_type="trust_verification",
                target_id=self.claim.pk,summary="synthetic-private-summary",
                before={"status":"under_review","private":"synthetic-private-json"},
                after={"status":"verified","related_id":"synthetic-private-related"},
                metadata={"reason":"synthetic-private-metadata"})
        # Unknown action and another target cannot enter this scoped register.
        audit_action(actor=self.reviewer,action="platform.trust.verification.unknown",target_type="trust_verification",
            target_id=self.claim.pk,summary="synthetic-hidden-unknown")
        audit_action(actor=self.reviewer,action="platform.trust.verification.verify",target_type="trust_verification",
            target_id=self.other_claim.pk,summary="synthetic-hidden-other")
        ids=[]
        for number,length in ((1,30),(2,1)):
            with CaptureQueriesContext(connection) as captured:
                response=self.client.get(self.url,{"history_page":number})
            audit_queries=[row["sql"].lower() for row in captured.captured_queries if "operations_operationsauditlog" in row["sql"].lower()]
            self.assertTrue(audit_queries)
            for query in audit_queries:
                for field in ("metadata","summary","related_id","private_note"):
                    self.assertNotIn(field,query)
            self.assertEqual(response.status_code,200)
            page=response.context["trust_history"]
            self.assertEqual(page.paginator.count,31)
            self.assertEqual(len(page),length)
            for row in page:
                ids.append(row["id"])
            for value in ("synthetic-private-summary","synthetic-private-json","synthetic-private-related",
                          "synthetic-private-metadata","synthetic-hidden-unknown","synthetic-hidden-other"):
                self.assertNotContains(response,value)
        self.assertEqual(len(set(ids)),31)
        before=OperationsAuditLog.objects.count()
        # Retain Trust only: the dossier remains available but journal authority does not.
        RolePermission.objects.filter(role=self.mandate.role).exclude(permission__code=PermissionCode.PLATFORM_TRUST_REVIEW).delete()
        restricted=self.client.get(self.url,{"history_page":2})
        self.assertEqual(restricted.status_code,200)
        self.assertNotIn("trust_history",restricted.context)
        self.assertNotContains(restricted,"Interventions Platform enregistrées")
        self.assertEqual(OperationsAuditLog.objects.count(),before)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.client.force_login(self.subject)
        self.assertEqual(self.client.get(self.url).status_code,403)


    def test_report_and_dispute_histories_remain_distinct(self):
        space=Organization.objects.create(name="Trust history synthetic space",created_by=self.subject)
        grant_space_role(profile=self.subject,space=space,role=SystemRoleCode.SPACE_OWNER)
        report=create_report(actor=self.subject,category=ReportCategory.OTHER,
            description="Synthetic report",space=space)
        report_url=reverse("platform_web:trust-case",args=["report",report.pk])
        for action in ("triage","dispute"):
            page=self.client.get(report_url)
            result=self.client.post(report_url,{"action":action,"reason":"Synthetic human review",
                "confirm":"1","version_token":page.context["version_token"]})
            self.assertEqual(result.status_code,302)
        dispute=Dispute.objects.get(report=report)
        dispute_url=reverse("platform_web:trust-case",args=["dispute",dispute.pk])
        page=self.client.get(dispute_url)
        self.assertEqual(page.context["trust_history"].paginator.count,0)
        result=self.client.post(dispute_url,{"action":"decide","reason":"Synthetic human review",
            "confirm":"1","version_token":page.context["version_token"],
            "decision_code":"fixture","decision_summary":"Synthetic decision","remedy_code":"no_action"})
        self.assertEqual(result.status_code,302)
        report_rows=list(self.client.get(report_url).context["trust_history"])
        dispute_rows=list(self.client.get(dispute_url).context["trust_history"])
        self.assertEqual([row["action"] for row in report_rows],["Ouvrir un litige","Trier"])
        self.assertEqual([row["action"] for row in dispute_rows],["Décider"])
        self.assertEqual(report_rows[0]["before"],report_rows[0]["after"])
        self.assertEqual((dispute_rows[0]["before"],dispute_rows[0]["after"]),("Ouvert","Décidé"))
