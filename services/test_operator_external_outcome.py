"""PP14 owner observations remain separate from Submission and Journey."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from importlib import import_module
from threading import Barrier
from unittest import skipUnless

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from access.models import Access
from activities.services import create_activity
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, grant_space_role, revoke_mandate
from journeys.collaboration_models import JourneyAssignmentResponsibility
from journeys.collaboration_services import assign_journey
from organizations.models import Organization
from payments.models import PaymentObligation
from subscriptions.catalog_defaults import ensure_default_catalog

from .models import ServiceCurrentOutcome, ServiceKind, ServiceOutcomeEventType
from .services import create_service_details, create_service_journey


class OperatorExternalOutcomeTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.manager = users.create_user(username="external-outcome-manager")
        self.beneficiary = users.create_user(username="external-outcome-beneficiary")
        self.other = users.create_user(username="external-outcome-other")
        self.space = Organization.objects.create(
            name="External outcome fixture", created_by=self.manager,
        )
        grant_space_role(profile=self.manager, space=self.space, role=SystemRoleCode.SPACE_OWNER)
        self.personal, self.personal_mandate = self._case()
        self.collective, self.collective_mandate = self._case(space=self.space)

    def _case(self, space=None):
        activity = create_activity(
            title="Observation du tiers",
            created_by=self.manager, owner_profile=None if space else self.manager,
            space=space,
        )
        mandate = grant_activity_role(
            profile=self.manager, activity=activity, role=SystemRoleCode.ACTIVITY_SERVICE_MANAGER,
        )
        service = create_service_details(
            activity=activity, actor=self.manager, service_kind=ServiceKind.CAREER_SUPPORT,
        )
        journey = create_service_journey(
            service=service, initiated_by=self.beneficiary, beneficiary=self.beneficiary,
            objective="Dossier de recette",
        )
        return journey, mandate

    def _page(self, journey):
        return self.client.get(reverse("services:operator-case", args=[journey.pk]))

    def _action(self, journey):
        return reverse("services:operator-case", args=[journey.pk]) + "outcomes/new/"

    def _command(self, page, event_type=ServiceOutcomeEventType.SUCCESSFUL, instant=None):
        self.assertContains(page, "Enregistrer un constat externe")
        version = page.context["outcome_form"].initial["expected_version"]
        return {
            "expected_version": version, "confirm": "on", "event_type": event_type,
            "occurred_at": (instant or timezone.now() - timedelta(days=1)).isoformat(),
            "note": "Constat de recette", "external_reference": "SYNTH-001",
        }

    def test_personal_observed_outcome_is_real_chronological_and_replay_safe(self):
        self.client.force_login(self.manager)
        initial_status = self.personal.status
        context = self.personal.service_context
        now = timezone.now()
        recent = now - timedelta(days=1)
        old = now - timedelta(days=3)
        page = self._page(self.personal)
        self.assertIn("no-store", page["Cache-Control"])
        command = self._command(page, instant=recent)
        self.assertEqual(context.outcome_events.count(), 0)
        self.assertEqual(self.client.post(self._action(self.personal), command).status_code, 302)
        event = context.outcome_events.get()
        self.assertEqual(event.event_type, ServiceOutcomeEventType.SUCCESSFUL)
        self.assertEqual(event.occurred_at, recent)
        self.assertGreater(event.created_at, event.occurred_at)
        self.assertEqual(event.recorded_by_id, self.manager.pk)
        self.assertEqual(event.note, command["note"])
        self.assertEqual(event.external_reference, command["external_reference"])
        replay = self.client.post(self._action(self.personal), command)
        self.assertEqual(replay.status_code, 409)
        self.assertContains(replay, "Relisez", status_code=409)
        self.assertEqual(context.outcome_events.count(), 1)
        page = self._page(self.personal)
        self.assertContains(page, command["note"])
        self.assertContains(page, command["external_reference"])
        late = self._command(page, ServiceOutcomeEventType.UNSUCCESSFUL, old)
        self.assertEqual(self.client.post(self._action(self.personal), late).status_code, 302)
        # Appending an older external fact does not change current_outcome;
        # replay must nevertheless become stale because the timeline grew.
        self.assertEqual(self.client.post(self._action(self.personal), late).status_code, 409)
        context.refresh_from_db()
        self.personal.refresh_from_db()
        self.assertEqual(context.current_outcome, ServiceCurrentOutcome.SUCCESSFUL)
        self.assertEqual(self.personal.status, initial_status)
        self.assertEqual(context.outcome_events.count(), 2)
        self.assertEqual(context.submissions.count(), 0)
        self.assertFalse(PaymentObligation.objects.filter(journey=self.personal).exists())
        self.assertFalse(Access.objects.filter(journey=self.personal).exists())

    def test_collective_owner_scope_refuses_forgery_beneficiary_and_revocation(self):
        self.client.force_login(self.manager)
        journey = self.collective
        context = journey.service_context
        command = self._command(self._page(journey), ServiceOutcomeEventType.INTERVIEW)
        foreign_version = self._command(self._page(self.personal))["expected_version"]
        self.assertEqual(self.client.post(self._action(journey), dict(command, expected_version=foreign_version)).status_code, 409)
        self.assertEqual(self.client.post(self._action(journey), dict(command, event_type="submitted")).status_code, 400)
        self.assertEqual(self.client.post(self._action(journey), dict(command, confirm="")).status_code, 400)
        self.assertEqual(self.client.post(self._action(journey), dict(command, occurred_at="")).status_code, 400)
        self.assertEqual(context.outcome_events.count(), 0)
        for actor in (self.beneficiary, self.other):
            self.client.force_login(actor)
            self.assertEqual(self._page(journey).status_code, 404)
            self.assertEqual(self.client.post(self._action(journey), command).status_code, 404)
        # Existing reviewer can read the case but cannot create observations.
        grant_activity_role(
            profile=self.other, activity=journey.activity, role=SystemRoleCode.ACTIVITY_SERVICE_REVIEWER,
        )
        assign_journey(
            journey=journey, profile=self.other,
            responsibility=JourneyAssignmentResponsibility.REVIEWER, assigned_by=self.manager,
        )
        self.client.force_login(self.other)
        self.assertNotContains(self._page(journey), "Enregistrer un constat externe")
        self.assertEqual(self.client.post(self._action(journey), command).status_code, 403)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(self._action(journey), command).status_code, 302)
        self.client.force_login(self.other)
        self.assertNotContains(self._page(journey), command["note"])
        self.client.force_login(self.manager)
        self.assertEqual(context.outcome_events.count(), 1)
        refreshed = self._command(self._page(journey))
        revoke_mandate(mandate=self.collective_mandate, actor=self.manager)
        self.assertIn(self.client.post(self._action(journey), refreshed).status_code, (403, 404))
        self.assertEqual(context.outcome_events.count(), 1)


@skipUnless(connection.vendor == "postgresql", "Requires actual PostgreSQL context row locking.")
class OperatorExternalOutcomeConcurrencyTests(TransactionTestCase):
    def test_two_reviews_same_version_one_observation(self):
        ensure_default_catalog()
        import_module(
            "authorization.migrations.0006_activity_permissions"
        ).migrate_activity_permissions(apps, None)
        import_module(
            "authorization.migrations.0007_activity_roles"
        ).migrate_activity_roles(apps, None)
        import_module(
            "authorization.migrations.0012_services_opportunity_permissions"
        ).seed_t34b_authorization(apps, None)
        users = get_user_model().objects
        manager = users.create_user(username="outcome-race-manager")
        beneficiary = users.create_user(username="outcome-race-beneficiary")
        activity = create_activity(
            created_by=manager, owner_profile=manager, title="Concurrent observation",
        )
        grant_activity_role(
            profile=manager, activity=activity, role=SystemRoleCode.ACTIVITY_SERVICE_MANAGER,
        )
        service = create_service_details(
            activity=activity, actor=manager, service_kind=ServiceKind.CAREER_SUPPORT,
        )
        journey = create_service_journey(
            service=service, initiated_by=beneficiary, beneficiary=beneficiary, objective="Fixture",
        )
        initial_status = journey.status
        context = journey.service_context
        manager_id = manager.pk
        case = reverse("services:operator-case", args=[journey.pk])
        action = reverse("services:operator-outcome-record", args=[journey.pk])
        instant = timezone.now() - timedelta(days=1)
        barrier = Barrier(2, timeout=15)

        def submit():
            close_old_connections()
            try:
                client = Client()
                client.force_login(users.get(pk=manager_id))
                page = client.get(case)
                self.assertEqual(page.status_code, 200)
                version = page.context["outcome_form"].initial["expected_version"]
                barrier.wait()
                response = client.post(action, {
                    "expected_version": version, "confirm": "on",
                    "event_type": ServiceOutcomeEventType.INTERVIEW,
                    "occurred_at": instant.isoformat(),
                })
                return response.status_code, version
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as workers:
            first, second = [workers.submit(submit) for _ in range(2)]
            results = [first.result(timeout=60), second.result(timeout=60)]
        self.assertEqual(results[0][1], results[1][1])
        self.assertCountEqual([result[0] for result in results], [302, 409])
        event = context.outcome_events.get()
        self.assertEqual(event.event_type, ServiceOutcomeEventType.INTERVIEW)
        self.assertEqual(event.occurred_at, instant)
        self.assertEqual(event.recorded_by_id, manager_id)
        context.refresh_from_db()
        journey.refresh_from_db()
        self.assertEqual(context.current_outcome, ServiceCurrentOutcome.INTERVIEW)
        self.assertEqual(journey.status, initial_status)
        self.assertEqual(context.submissions.count(), 0)
