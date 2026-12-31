"""Synthetic end-to-end tests of the Dossier-owned current Now signal."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, grant_space_role, revoke_mandate
from journeys.models import JourneyStatus, WorkflowKind
from journeys.services import create_journey, fulfill_journey
from organizations.models import Organization
from readiness.types import ReadinessStatus

from .models import DossierLifecycle
from .readiness import resolve_dossier_readiness
from .services import add_dependency, create_dossier, link_journey, set_dossier_lifecycle


class SpaceDossierNowTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.actor = User.objects.create_user(username="now-dossier-space-manager")
        self.other = User.objects.create_user(username="now-dossier-space-other")
        self.beneficiary = User.objects.create_user(username="now-dossier-beneficiary")
        self.space = Organization.objects.create(name="Espace dossier actuel", created_by=self.actor)
        self.foreign = Organization.objects.create(name="Espace étranger", created_by=self.actor)
        self.mandate = grant_space_role(
            profile=self.actor, space=self.space, role=SystemRoleCode.SPACE_OWNER,
            granted_by=self.actor,
        )
        grant_space_role(profile=self.actor, space=self.foreign, role=SystemRoleCode.SPACE_OWNER)
        self.activity = Activity.objects.create(
            title="Activité admissible", space=self.space, created_by=self.actor,
        )
        self.required = self._journey(self.activity)
        self.dependent = self._journey(self.activity)
        self.api = APIClient()

    def _journey(self, activity, beneficiary=None):
        return create_journey(
            initiated_by=self.actor, beneficiary=beneficiary or self.beneficiary,
            activity=activity, workflow=WorkflowKind.REGISTRATION,
            status=JourneyStatus.CONFIRMED,
        )

    def _blocked_dossier(self, *, space=None, personal=False, dependency=None, active=True, title="Objectif composé"):
        dossier = create_dossier(
            actor=self.actor, owning_space=None if personal else (space or self.space),
            owner_profile=self.actor if personal else None, title=title,
        )
        first = link_journey(actor=self.actor, dossier=dossier, journey=self.dependent)
        second = link_journey(actor=self.actor, dossier=dossier, journey=dependency or self.required)
        add_dependency(actor=self.actor, dossier=dossier, dependent_link=first, required_link=second)
        if active:
            dossier = set_dossier_lifecycle(actor=self.actor, dossier=dossier, lifecycle=DossierLifecycle.ACTIVE)
        return dossier

    def _now(self, *, actor=None, **query):
        self.api.force_authenticate(actor or self.actor)
        return self.api.get(f"/api/v1/organizations/workspaces/{self.space.slug}/now/", query)

    def _dossiers(self, response):
        self.assertEqual(response.status_code, 200, response.data)
        return [row for row in response.data["items"] if row["source"]["kind"] == "dossier"]

    def test_canonical_blocker_handoff_and_fulfillment_exit(self):
        dossier = self._blocked_dossier()
        owner = resolve_dossier_readiness(dossier, viewer=self.actor)
        self.assertEqual(owner.status, ReadinessStatus.BLOCKED)
        self.assertEqual(len(owner.visible_dependencies), 1)
        response = self._now()
        item = self._dossiers(response)[0]
        self.assertEqual(item["source"], {"kind": "dossier", "id": str(dossier.pk)})
        self.assertEqual(item["why_now"]["reason"], "dossier_collective_dependency_unsatisfied")
        self.assertEqual(item["dimension"], "adaptation")
        self.assertEqual(item["turn"], {"type": "none"})
        self.assertEqual(item["handoffs"][0]["target"], "dossier")
        self.assertIn(f"?context=space&space={self.space.slug}", item["links"]["web"])
        self.assertNotIn(str(self.required.pk), str(item))
        self.assertNotIn(str(self.dependent.pk), str(item))
        self.assertNotIn("Activité admissible", str(item))
        detail = reverse("objectives_api:dossier-detail", args=[dossier.pk])
        owner_response = self.api.get(detail, {"context": "space", "space": self.space.slug})
        self.assertEqual(owner_response.status_code, 200, owner_response.data)
        self.assertEqual(owner_response.data["data"]["readiness"]["state"], "blocked")
        self.assertEqual(owner_response.data["data"]["actor_context"]["space"]["id"], str(self.space.pk))
        self.assertEqual(self.api.get(detail, {
            "context": "space", "space": self.foreign.slug,
        }).status_code, 404)
        self.client.force_login(self.actor)
        self.assertEqual(self.client.get(item["links"]["web"]).status_code, 200)
        fulfill_journey(journey=self.required, actor=self.actor)
        self.assertNotEqual(resolve_dossier_readiness(dossier, viewer=self.actor).status, ReadinessStatus.BLOCKED)
        self.assertEqual(self._dossiers(self._now()), [])
        self.assertEqual(response.data["coverage_state"], "partial")

    def test_no_foreign_or_personal_or_draft_or_hidden_link_inference(self):
        admitted = self._blocked_dossier(title="Objectif admissible")
        self._blocked_dossier(personal=True, title="PERSONAL SECRET")
        self._blocked_dossier(space=self.foreign, title="OTHER SPACE SECRET")
        self._blocked_dossier(active=False, title="DRAFT SECRET")
        private = Activity.objects.create(
            owner_profile=self.actor, created_by=self.actor, title="PRIVATE PREREQUISITE SECRET",
        )
        private_journey = self._journey(private, beneficiary=self.actor)
        hidden = self._blocked_dossier(dependency=private_journey, title="Objectif hors contexte")
        # The person can see this linked fact privately, but not infer a
        # collective Now signal from it in the active Space context.
        self.assertEqual(resolve_dossier_readiness(hidden, viewer=self.actor).status, ReadinessStatus.BLOCKED)
        rows = self._dossiers(self._now())
        self.assertEqual([row["source"]["id"] for row in rows], [str(admitted.pk)])
        for secret in ("PERSONAL SECRET", "OTHER SPACE SECRET", "DRAFT SECRET", "PRIVATE PREREQUISITE SECRET",
                       str(private_journey.pk)):
            self.assertNotIn(secret, str(rows))

    def test_selected_responsibility_and_actual_revocation(self):
        dossier = self._blocked_dossier()
        activity_mandate = grant_activity_role(
            profile=self.actor, activity=self.activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER,
        )
        self.assertEqual(len(self._dossiers(self._now(responsibility=f"mandate:{self.mandate.pk}"))), 1)
        self.assertEqual(self._dossiers(self._now(responsibility=f"mandate:{activity_mandate.pk}")), [])
        self.assertEqual(self._now(actor=self.other).status_code, 404)
        # Establish a second legitimate owner before revoking ownership.
        grant_space_role(profile=self.other, space=self.space, role=SystemRoleCode.SPACE_OWNER)
        revoke_mandate(mandate=self.mandate, actor=self.other)
        self.assertEqual(self._dossiers(self._now()), [])
        self.assertEqual(self.api.get(reverse("objectives_api:dossier-detail", args=[dossier.pk]),
            {"context": "space", "space": self.space.slug}).status_code, 404)

    def test_owner_acquisition_continues_past_first_dossier_window(self):
        expected = {str(self._blocked_dossier(title=f"Objectif {i}").pk) for i in range(14)}
        seen = []
        response = self._now()
        for _ in range(4):
            rows = self._dossiers(response)
            seen.extend(row["source"]["id"] for row in rows)
            continuation = response.data["continuation"]
            self.assertEqual(response.data["coverage_state"], "partial")
            if continuation["state"] == "end":
                break
            response = self._now(continuation=continuation["token"])
        self.assertEqual(continuation["state"], "end")
        self.assertEqual(set(seen), expected)
        self.assertEqual(len(seen), len(expected))
