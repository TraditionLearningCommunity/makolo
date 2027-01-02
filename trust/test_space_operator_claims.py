from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from authorization.services import grant_space_role, revoke_mandate
from authorization.constants import SystemRoleCode
from .models import VerificationClaim, VerificationStatus, VerificationDisclosure
from .tests import TrustFixtureMixin


class SpaceOperatorClaimTests(TrustFixtureMixin, TestCase):
    def setUp(self):
        self.build_fixture()
        self.api = APIClient()
        self.path = f"/api/v1/trust/spaces/{self.space.pk}/operator/"

    def test_owner_claims_are_distinct_from_public_results(self):
        now = timezone.now()
        for status in VerificationStatus.values:
            VerificationClaim.objects.create(
                subject_space=self.space, claim_type="organization_identity",
                status=status, disclosure=VerificationDisclosure.PRIVATE,
                decision_note_private="private review note",
                valid_until=now - timedelta(days=1) if status == "verified" else None,
            )
        self.api.force_authenticate(self.owner)
        result = self.api.get(self.path)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result["Cache-Control"], "private, no-store")
        self.assertEqual(result.data["subject"]["id"], str(self.space.pk))
        self.assertEqual(set(row["status"] for row in result.data["claims"]), set(VerificationStatus.values))
        self.assertEqual(result.data["verification"], [])
        self.assertTrue(all(not row["currently_verified"] for row in result.data["claims"]))
        self.assertNotIn("private review note", str(result.data))
        self.assertFalse(result.data["claims_coverage"]["has_more"])
        self.api.force_authenticate(self.outsider)
        self.assertEqual(self.api.get(self.path).status_code, 404)
        self.api.force_authenticate(self.staff)
        self.assertEqual(self.api.get(self.path).status_code, 404)

    def test_bounded_history_and_revocation(self):
        for _ in range(51):
            VerificationClaim.objects.create(subject_space=self.space,
                claim_type="organization_identity", status=VerificationStatus.REQUESTED)
        mandate = grant_space_role(profile=self.outsider, space=self.space,
            role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        self.api.force_authenticate(self.outsider)
        result = self.api.get(self.path)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.data["claims"]), 50)
        self.assertTrue(result.data["claims_coverage"]["has_more"])
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.api.get(self.path).status_code, 404)
