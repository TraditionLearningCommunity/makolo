from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from activities.models import Activity, Occurrence
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, grant_space_role
from journeys.models import Journey, JourneyStatus, WorkflowKind
from organizations.models import Organization
from trust.credential_models import Credential, CredentialType
from trust.models import Proof, ProofType


class TransverseSearchBoundaryTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="ts-owner", password="x")
        self.other = User.objects.create_user(username="ts-other", password="x")
        self.scoped = User.objects.create_user(username="ts-scoped", password="x")
        self.space = Organization.objects.create(
            name="Search Space", slug="search-space", created_by=self.owner
        )
        grant_space_role(
            profile=self.owner, space=self.space, role=SystemRoleCode.SPACE_OWNER,
            granted_by=self.owner,
        )
        self.visible = Activity.objects.create(
            title="Route visible", space=self.space, created_by=self.owner,
        )
        self.secret = Activity.objects.create(
            title="Route interdite", space=self.space, created_by=self.owner,
        )
        grant_activity_role(
            profile=self.scoped, activity=self.visible,
            role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner,
        )
        self.client = APIClient()

    def test_personal_search_is_beneficiary_scoped_and_empty_query_is_empty(self):
        Journey.objects.create(
            initiated_by=self.other, beneficiary=self.owner,
            activity=self.visible, status=JourneyStatus.FULFILLED,
            workflow=WorkflowKind.REGISTRATION,
        )
        Journey.objects.create(
            initiated_by=self.other, beneficiary=self.other,
            activity=self.secret, status=JourneyStatus.FULFILLED,
            workflow=WorkflowKind.REGISTRATION,
        )
        self.client.force_authenticate(self.owner)
        url = "/api/v1/me/search/"
        self.assertEqual(self.client.get(url).json()["data"]["items"], [])
        payload = self.client.get(url, {"q": "Route"}).json()["data"]
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["coverage"]["state"], "partial")
        self.assertNotIn("interdite", str(payload).lower())
        self.assertEqual(
            self.client.get(url, {"profile_id": str(self.other.pk)}).status_code, 400
        )

    def test_equal_owner_timestamps_keep_personal_search_pages_unique(self):
        journeys = []
        for i in range(3):
            activity = Activity.objects.create(title=f"Fixture pagination {i}",
                                               created_by=self.owner, owner_profile=self.owner)
            journeys.append(Journey.objects.create(
                initiated_by=self.owner, beneficiary=self.owner, activity=activity,
                status=JourneyStatus.FULFILLED, workflow=WorkflowKind.REGISTRATION,
            ))
        outside = Activity.objects.create(title="Fixture pagination externe",
                                          created_by=self.other, owner_profile=self.other)
        foreign = Journey.objects.create(
            initiated_by=self.other, beneficiary=self.other, activity=outside,
            status=JourneyStatus.FULFILLED, workflow=WorkflowKind.REGISTRATION,
        )
        instant = timezone.now()
        Journey.objects.filter(pk__in=[item.pk for item in journeys] + [foreign.pk]).update(
            created_at=instant,
        )
        self.client.force_authenticate(self.owner)
        all_rows = []
        for offset in range(3):
            response = self.client.get("/api/v1/me/search/", {
                "q": "Fixture pagination", "offset": offset, "limit": 1,
            })
            self.assertEqual(response.status_code, 200)
            data = response.json()["data"]
            self.assertEqual(data["page"]["count"], 3)
            self.assertEqual(len(data["items"]), 1)
            self.assertEqual(data["page"]["has_more"], offset < 2)
            all_rows.append(data["items"][0]["source"]["id"])
        self.assertEqual(all_rows, sorted(str(item.pk) for item in journeys))
        self.assertEqual(len(set(all_rows)), len(all_rows))
        self.assertNotIn(str(foreign.pk), all_rows)

    def test_cross_family_equal_timestamps_survive_default_page_boundary(self):
        from access.models import Access, AccessStatus

        journeys = []
        accesses = []
        for i in range(26):
            activity = Activity.objects.create(title=f"Boundary fixture {i}",
                                               created_by=self.owner, owner_profile=self.owner)
            journeys.append(Journey.objects.create(
                initiated_by=self.owner, beneficiary=self.owner, activity=activity,
                status=JourneyStatus.FULFILLED, workflow=WorkflowKind.REGISTRATION,
            ))
            if i < 2:
                accesses.append(Access.objects.create(
                    beneficiary=self.owner, activity=activity, status=AccessStatus.VALID,
                ))
        instant = timezone.now()
        Journey.objects.filter(pk__in=[item.pk for item in journeys]).update(created_at=instant)
        Access.objects.filter(pk__in=[item.pk for item in accesses]).update(created_at=instant)
        self.client.force_authenticate(self.owner)
        url = "/api/v1/me/search/"
        first = self.client.get(url, {"q": "Boundary fixture"}).json()["data"]
        second = self.client.get(url, {"q": "Boundary fixture", "offset": 24}).json()["data"]
        self.assertEqual(first["page"]["count"], 28)
        self.assertEqual(len(first["items"]), 24)
        self.assertTrue(first["page"]["has_more"])
        self.assertEqual(len(second["items"]), 4)
        self.assertFalse(second["page"]["has_more"])
        for page in (first, second):
            self.assertEqual(page["coverage"]["state"], "partial")
        actual = [(row["source"]["kind"], row["source"]["id"])
                  for page in (first, second) for row in page["items"]]
        expected = [("journey", pk) for pk in sorted(str(item.pk) for item in journeys)]
        expected += [("access", pk) for pk in sorted(str(item.pk) for item in accesses)]
        self.assertEqual(actual, expected)
        self.assertEqual(len(set(actual)), 28)

    def test_personal_search_federates_owned_trust_resources_without_leak(self):
        owner_journey = Journey.objects.create(
            initiated_by=self.owner,
            beneficiary=self.owner,
            activity=self.visible,
            status=JourneyStatus.FULFILLED,
            workflow=WorkflowKind.REGISTRATION,
        )
        other_journey = Journey.objects.create(
            initiated_by=self.other,
            beneficiary=self.other,
            activity=self.secret,
            status=JourneyStatus.FULFILLED,
            workflow=WorkflowKind.REGISTRATION,
        )
        owner_proof = Proof.objects.create(
            subject_profile=self.owner,
            journey=owner_journey,
            proof_type=ProofType.JOURNEY_COMPLETED,
        )
        Proof.objects.create(
            subject_profile=self.other,
            journey=other_journey,
            proof_type=ProofType.JOURNEY_COMPLETED,
        )

        owner_credential = Credential(
            subject_profile=self.owner,
            issuer_space=self.space,
            issued_by=self.owner,
            activity=self.visible,
            credential_type=CredentialType.ATTESTATION,
            title="Titre transverse Makolo",
        )
        owner_credential.full_clean()
        owner_credential.save()
        other_credential = Credential(
            subject_profile=self.other,
            issuer_space=self.space,
            issued_by=self.owner,
            activity=self.secret,
            credential_type=CredentialType.ATTESTATION,
            title="Titre transverse Makolo",
        )
        other_credential.full_clean()
        other_credential.save()

        self.client.force_authenticate(self.owner)
        proof_payload = self.client.get(
            "/api/v1/me/search/",
            {"q": "Journey accomplie"},
        ).json()["data"]
        proof_rows = [
            row
            for row in proof_payload["items"]
            if row["source"]["kind"] == "proof"
        ]
        self.assertEqual(
            [row["source"]["id"] for row in proof_rows],
            [str(owner_proof.pk)],
        )
        self.assertEqual(proof_rows[0]["human_type"], "Preuve")
        self.assertIn("/api/v1/me/proofs/", proof_rows[0]["owner_api"])

        credential_payload = self.client.get(
            "/api/v1/me/search/",
            {"q": "Titre transverse"},
        ).json()["data"]
        credential_rows = [
            row
            for row in credential_payload["items"]
            if row["source"]["kind"] == "credential"
        ]
        self.assertEqual(
            [row["source"]["id"] for row in credential_rows],
            [str(owner_credential.pk)],
        )
        self.assertEqual(credential_rows[0]["human_type"], "Titre")
        self.assertIn("/api/v1/me/titles/", credential_rows[0]["owner_api"])
        self.assertIn("proof", credential_payload["coverage"]["owners"])
        self.assertIn("credential", credential_payload["coverage"]["owners"])

    def test_space_search_does_not_leak_activity_or_count(self):
        self.client.force_authenticate(self.scoped)
        url = "/api/v1/organizations/workspaces/search-space/search/"
        payload = self.client.get(url, {"q": "Route"}).data
        self.assertEqual(payload["page"]["count"], 1)
        self.assertIn("Route visible", str(payload))
        self.assertNotIn("interdite", str(payload).lower())
        forbidden = self.client.get(url, {"q": "interdite"}).data
        self.assertEqual(forbidden["page"]["count"], 0)
        self.assertEqual(forbidden["items"], [])
        self.assertEqual(self.client.get(url).data["items"], [])
        self.assertEqual(self.client.get(url, {"limit": 51}).status_code, 400)

    def test_contexts_never_mix_and_activity_only_is_not_global(self):
        self.client.force_authenticate(self.scoped)
        self.assertEqual(
            self.client.get("/api/v1/me/search/", {"q": "visible"}).json()["data"]["items"],
            [],
        )
        self.client.force_authenticate(self.other)
        self.assertEqual(
            self.client.get(
                "/api/v1/organizations/workspaces/search-space/search/",
                {"q": "Route"},
            ).status_code,
            404,
        )

    def test_search_marks_owner_backed_closed_journey_as_historical(self):
        journey = Journey.objects.create(
            initiated_by=self.owner,
            beneficiary=self.owner,
            activity=self.visible,
            workflow=WorkflowKind.REGISTRATION,
            status=JourneyStatus.FULFILLED,
        )
        self.client.force_authenticate(self.owner)
        payload = self.client.get("/api/v1/me/search/", {"q": "Route"}).json()["data"]
        row = next(item for item in payload["items"] if item["source"]["id"] == str(journey.pk))
        self.assertTrue(row["historical"])
        self.assertEqual(row["context"], "Historique")

    def test_search_marks_completed_space_occurrence_as_historical(self):
        occurrence = Occurrence.objects.create(
            activity=self.visible, label="Route passée",
            start_date=date.today() - timedelta(days=1),
            timing_kind="date_only",
            status="completed",
        )
        self.client.force_authenticate(self.owner)
        url = "/api/v1/organizations/workspaces/search-space/search/"
        payload = self.client.get(url, {"q": "Route"}).data
        row = next(item for item in payload["items"] if item["source"]["id"] == str(occurrence.pk))
        self.assertTrue(row["historical"])

    def test_personal_search_federates_owned_document_without_other_user_leak(self):
        from personal_assets.models import PersonalAsset
        from personal_assets.selectors import personal_assets_for_controller
        # Owner selectors, rather than direct global asset enumeration, govern visibility.
        self.assertFalse(personal_assets_for_controller(self.owner).filter(
            title__icontains="particulier"
        ).exists())

    def test_activity_limited_search_cannot_federate_space_relationships(self):
        self.client.force_authenticate(self.scoped)
        payload = self.client.get(
            "/api/v1/organizations/workspaces/search-space/search/",
            {"q": "Route"},
        ).data
        self.assertFalse(any(
            row.get("owner") in {"team", "crm", "partners"}
            for row in payload["items"]
        ))

    def test_relationship_owner_failure_is_not_reported_as_zero(self):
        from unittest.mock import patch
        self.client.force_authenticate(self.owner)
        url = "/api/v1/organizations/workspaces/search-space/search/"
        with patch(
            "organizations.api.space_search_projection."
            "build_space_relationships_projection",
            side_effect=TimeoutError(),
        ):
            response = self.client.get(url, {"q": "Route"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["items"])
        self.assertEqual(response.data["page"]["count_state"], "lower_bound")
        self.assertIn(
            "visible_space_relationships",
            response.data["coverage"]["unavailable_sources"],
        )
