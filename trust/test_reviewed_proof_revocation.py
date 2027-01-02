"""F17/F23: reviewed revocation preserves the proof fact and its owner boundary."""
from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.test import Client, TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.models import Mandate
from authorization.services import revoke_mandate
from journeys.models import Journey, JourneyStatus, WorkflowKind
from notifications.models import Notification
from operations.models import OperationsAuditLog

from .models import ProofStatus, ProofType
from .proof_review import revoke_reviewed_proof
from .services import issue_proof
from .tests import TrustFixtureMixin


class ReviewedProofRevocationTests(TrustFixtureMixin, TestCase):
    def setUp(self):
        self.build_fixture()
        self.client.force_login(self.staff)
        self.proof = issue_proof(journey=self.fulfilled, proof_type=ProofType.JOURNEY_COMPLETED,
                                 actor=self.staff, is_public=True)
        self.action = reverse("trust:staff-proof-revoke", args=[self.proof.pk])

    def payload(self, **overrides):
        response = self.client.get(self.action)
        self.assertEqual(response.status_code, 200)
        return {"reason": "Raison de recette strictement privée", "confirmed": "yes",
                "expected_revision": response.context["revision"], **overrides}

    def audit(self):
        return OperationsAuditLog.objects.filter(target_type="trust_proof", target_id=str(self.proof.pk),
                                                  action="platform.trust.proof.revoke")

    def notices(self):
        return Notification.objects.filter(dedup_key=f"trust:proof:{self.proof.pk}:revoked")

    def test_confirmation_stale_replay_and_public_verification(self):
        old = self.payload()
        self.assertEqual(self.client.post(self.action, {"reason": "Ancienne route"}).status_code, 400)
        self.assertEqual(self.client.post(self.action, {**old, "reason": "x" * 241}).status_code, 400)
        self.assertEqual(self.client.post(self.action, {**old, "confirmed": ""}).status_code, 400)
        self.assertEqual(self.client.post(self.action, {**old, "status_override": "revoked"}).status_code, 400)
        self.proof.refresh_from_db()
        self.assertEqual(self.proof.status, ProofStatus.ACTIVE)
        self.assertFalse(self.audit().exists())
        # Synthetic concurrent visibility change, not a new product permission.
        self.proof.is_public = False
        self.proof.save(update_fields=["is_public", "updated_at"])
        self.assertEqual(self.client.post(self.action, old).status_code, 409)
        self.proof.refresh_from_db()
        self.assertEqual(self.proof.status, ProofStatus.ACTIVE)
        self.assertFalse(self.audit().exists())
        self.assertFalse(self.notices().exists())

        self.proof.is_public = True
        self.proof.save(update_fields=["is_public", "updated_at"])
        page = self.client.get(self.action)
        self.assertIn("no-store", page["Cache-Control"])
        self.assertContains(page, str(self.proof.pk))
        self.assertContains(page, self.activity.title)
        self.assertContains(page, "Après la révocation")
        self.assertNotContains(page, self.participant.email)
        self.assertNotContains(page, str(self.proof.public_id))
        self.assertFalse(self.audit().exists())
        payload = self.payload(q=self.activity.title, status="active", page=1)
        self.assertRedirects(self.client.post(self.action, payload),
            reverse("trust:staff-proof-queue") + "?status=active&q=Trust+Activity&page=1")
        self.proof.refresh_from_db()
        self.fulfilled.refresh_from_db()
        self.assertEqual(self.proof.status, ProofStatus.REVOKED)
        self.assertEqual(self.fulfilled.status, JourneyStatus.FULFILLED)
        self.assertTrue(self.proof.is_public)
        self.assertEqual(self.proof.revoke_reason, payload["reason"])
        self.assertEqual(self.proof.revoked_by_id, self.staff.pk)
        audit = self.audit().get()
        self.assertEqual(audit.before, {"status": ProofStatus.ACTIVE})
        self.assertEqual(audit.after, {"status": ProofStatus.REVOKED})
        self.assertNotIn(payload["reason"], repr(audit.metadata))
        self.assertEqual(self.notices().count(), 1)
        self.assertNotIn(payload["reason"], self.notices().get().message)
        client = Client()
        verify = reverse("trust:proof-verify", args=[self.proof.public_id])
        self.assertContains(client.get(verify), "révoquée")
        self.assertEqual(self.client.post(self.action, {**payload, "reason": "Rejeu divergent"}).status_code, 409)
        self.proof.refresh_from_db()
        self.assertEqual(self.proof.revoke_reason, payload["reason"])
        self.assertEqual(self.audit().count(), 1)
        self.assertEqual(self.notices().count(), 1)
        self.assertNotContains(self.client.get(self.action), 'name="expected_revision"')

    def test_token_bound_to_exact_proof_and_actor_and_private_visibility_preserved(self):
        other_journey = Journey.objects.create(activity=self.activity, initiated_by=self.participant,
            beneficiary=self.participant, workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.FULFILLED,
            fulfilled_at=self.fulfilled.fulfilled_at)
        other = issue_proof(journey=other_journey, proof_type=ProofType.JOURNEY_COMPLETED, actor=self.staff)
        other_url = reverse("trust:staff-proof-revoke", args=[other.pk])
        payload = self.payload()
        self.assertEqual(self.client.post(other_url, payload).status_code, 409)
        other.refresh_from_db()
        self.assertEqual(other.status, ProofStatus.ACTIVE)
        self.assertEqual(self.client.get(other_url).context["proof"].pk, other.pk)
        self.assertNotContains(self.client.get(other_url), str(other.public_id))
        self.assertEqual(self.client.post(other_url, {**payload,
            "expected_revision": self.client.get(other_url).context["revision"]}).status_code, 302)
        other.refresh_from_db()
        self.assertEqual(other.status, ProofStatus.REVOKED)
        self.assertFalse(other.is_public)
        self.assertEqual(Client().get(reverse("trust:proof-verify", args=[other.public_id])).status_code, 404)
        self.proof.refresh_from_db()
        self.assertEqual(self.proof.status, ProofStatus.ACTIVE)

        # A different authorized reviewer must separately review the same proof.
        from django.contrib.auth import get_user_model
        from authorization.platform_services import grant_platform_role
        reviewer = get_user_model().objects.create_user(username="second-proof-reviewer")
        grant_platform_role(profile=reviewer, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(reviewer)
        self.assertEqual(self.client.post(self.action, payload).status_code, 409)
        self.proof.refresh_from_db()
        self.assertEqual(self.proof.status, ProofStatus.ACTIVE)
        self.assertFalse(self.audit().exists())

    def test_rollback_and_revoked_authority_no_mutations_or_notice(self):
        payload = self.payload()
        with patch("operations.services.audit_action", side_effect=RuntimeError("fixture audit failure")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.action, payload)
        self.proof.refresh_from_db()
        self.assertEqual(self.proof.status, ProofStatus.ACTIVE)
        self.assertFalse(self.audit().exists())
        self.assertFalse(self.notices().exists())
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(self.action).status_code, 403)
        self.assertEqual(self.client.post(self.action, payload).status_code, 403)
        with self.assertRaises(PermissionDenied):
            revoke_reviewed_proof(actor=self.outsider, proof_id=self.proof.pk, reason="Refus",
                                  expected_revision=payload["expected_revision"], confirmed=True)
        mandate = Mandate.objects.get(profile=self.staff, role__code=SystemRoleCode.PLATFORM_ADMIN)
        revoke_mandate(mandate=mandate)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.action).status_code, 403)
        self.assertEqual(self.client.post(self.action, payload).status_code, 403)
        self.proof.refresh_from_db()
        self.assertEqual(self.proof.status, ProofStatus.ACTIVE)
        self.assertFalse(self.audit().exists())
        self.assertFalse(self.notices().exists())
