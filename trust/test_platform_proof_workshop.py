"""F17: historical and active attestations remain accessible in their owner workshop."""
from django.test import TestCase
from django.urls import reverse

from journeys.models import Journey, JourneyStatus, WorkflowKind

from .models import ProofStatus, ProofType
from .services import issue_proof, revoke_proof
from .tests import TrustFixtureMixin


class PlatformProofWorkshopTests(TrustFixtureMixin, TestCase):
    def setUp(self):
        self.build_fixture()
        self.client.force_login(self.staff)
        self.url = reverse("trust:staff-proof-queue")

    def test_full_history_pagination_and_visible_filter(self):
        # Actual owner issuance over separate synthetic fulfilled Journeys.
        proofs = []
        for _ in range(101):
            journey = Journey.objects.create(
                activity=self.activity,
                initiated_by=self.participant,
                beneficiary=self.participant,
                workflow=WorkflowKind.REGISTRATION,
                status=JourneyStatus.FULFILLED,
                fulfilled_at=self.fulfilled.fulfilled_at,
            )
            proofs.append(issue_proof(journey=journey, proof_type=ProofType.JOURNEY_COMPLETED, actor=self.staff))
        revoke_proof(proof=proofs[0], actor=self.staff, reason="Correction fixture")
        seen = []
        for page in (1, 2, 3):
            result = self.client.get(self.url, {"q": self.activity.title, "page": page})
            self.assertEqual(result.status_code, 200)
            seen += [proof.pk for proof in result.context["page_obj"]]
        self.assertEqual(len(seen), 101)
        self.assertEqual(set(seen), {proof.pk for proof in proofs})
        revoked = self.client.get(self.url, {"status": ProofStatus.REVOKED})
        self.assertEqual([proof.pk for proof in revoked.context["page_obj"]], [proofs[0].pk])
        self.assertContains(revoked, "Révoquée le")
        self.assertNotContains(revoked, 'name="reason"')
        self.assertEqual(self.client.get(self.url, {"q": self.participant.username}).context["page_obj"].paginator.count, 0)

    def test_owner_transition_preserves_search_and_source(self):
        proof = issue_proof(journey=self.fulfilled, proof_type=ProofType.JOURNEY_COMPLETED, actor=self.staff)
        result = self.client.get(self.url, {"q": self.activity.title, "status": ProofStatus.ACTIVE})
        self.assertContains(result, 'aria-label="Navigation Platform"')
        self.assertContains(result, reverse("platform_web:trust"))
        self.assertContains(result, 'hx-history="false"')
        self.assertNotContains(result, 'id="mobile-primary-nav"')
        self.assertNotContains(result, 'js/workspace-runtime.js')
        self.assertIn("no-store", result["Cache-Control"])
        action = reverse("trust:staff-proof-revoke", args=[proof.pk])
        self.assertContains(result, action)
        review = self.client.get(action, {"status": ProofStatus.ACTIVE, "q": self.activity.title, "page": 1})
        self.assertContains(review, "Je confirme la révocation")
        self.assertIn("no-store", review["Cache-Control"])
        outcome = self.client.post(action, {
            "reason": "Correction fixture", "status": ProofStatus.ACTIVE, "q": self.activity.title, "page": 1,
            "expected_revision": review.context["revision"], "confirmed": "yes",
        }, follow=True)
        self.assertEqual(outcome.context["proof_filters"], {"status": ProofStatus.ACTIVE, "q": self.activity.title})
        self.assertEqual(outcome.context["page_obj"].paginator.count, 0)
        self.assertIn("no-store", outcome["Cache-Control"])
        proof.refresh_from_db()
        self.fulfilled.refresh_from_db()
        self.assertEqual(proof.status, ProofStatus.REVOKED)
        self.assertEqual(self.fulfilled.status, JourneyStatus.FULFILLED)
