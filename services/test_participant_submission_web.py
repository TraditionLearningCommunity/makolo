"""Owner-backed manual external transmission, without a real provider."""
from concurrent.futures import ThreadPoolExecutor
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
from authorization.services import grant_activity_role
from payments.models import PaymentObligation
from subscriptions.catalog_defaults import ensure_default_catalog

from .models import ServiceCurrentOutcome, ServiceKind, ServiceOutcomeEventType, ServiceSubmissionStatus
from . import t33_services
from .services import create_service_details, create_service_journey


class ParticipantSubmissionWebTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.provider = users.create_user(username="transmission-provider")
        self.participant = users.create_user(username="transmission-participant")
        self.other = users.create_user(username="transmission-other")
        activity = create_activity(
            created_by=self.provider, owner_profile=self.provider,
            title="Service de recette",
        )
        grant_activity_role(
            profile=self.provider, activity=activity, role=SystemRoleCode.ACTIVITY_SERVICE_MANAGER,
        )
        service = create_service_details(
            activity=activity, actor=self.provider, service_kind=ServiceKind.CAREER_SUPPORT,
        )
        self.journey = create_service_journey(
            service=service, initiated_by=self.participant,
            beneficiary=self.participant, objective="Transmission de recette",
        )
        self.context = self.journey.service_context
        self.prepare_url = reverse("services:participant-submission-prepare", args=[self.journey.pk])
        self.client.force_login(self.participant)

    def test_preparation_and_declaration_are_distinct_real_owner_facts(self):
        original = self.journey.status
        detail_url = reverse("core:participant-journey-detail", args=[self.journey.pk])
        self.assertContains(self.client.get(detail_url), self.prepare_url)
        page = self.client.get(self.prepare_url)
        self.assertEqual(page.status_code, 200)
        self.assertIn("no-store", page["Cache-Control"])
        version = page.context["form"].initial["version"]
        command = {"version": version, "mode": "email", "confirm": "on"}
        self.assertEqual(self.client.post(self.prepare_url, dict(command, mode="makolo_integrated")).status_code, 400)
        self.assertEqual(self.client.post(self.prepare_url, dict(command, confirm="")).status_code, 400)
        self.assertEqual(self.context.submissions.count(), 0)
        self.assertEqual(self.client.post(self.prepare_url, command).status_code, 302)
        attempt = self.context.submissions.get()
        self.assertEqual(attempt.status, ServiceSubmissionStatus.PREPARED)
        self.assertIsNone(attempt.submitted_at)
        self.assertFalse(self.context.outcome_events.exists())
        self.assertEqual(self.client.post(self.prepare_url, command).status_code, 409)
        self.assertEqual(self.context.submissions.count(), 1)

        declare_url = reverse("services:participant-submission-declare", args=[self.journey.pk, attempt.pk])
        self.assertContains(self.client.get(detail_url), declare_url)
        page = self.client.get(declare_url)
        self.assertEqual(page.status_code, 200)
        declaration = {
            "version": page.context["form"].initial["version"],
            "confirm": "on", "external_reference": "SYNTH-TRANSMITTED",
        }
        self.assertEqual(self.client.post(declare_url, dict(declaration, confirm="")).status_code, 400)
        self.assertEqual(self.client.post(declare_url, declaration).status_code, 302)
        self.assertEqual(self.client.post(declare_url, declaration).status_code, 409)
        attempt.refresh_from_db()
        self.context.refresh_from_db()
        self.journey.refresh_from_db()
        self.assertEqual(attempt.status, ServiceSubmissionStatus.SUBMITTED)
        self.assertEqual(attempt.external_reference, "SYNTH-TRANSMITTED")
        self.assertIsNotNone(attempt.submitted_at)
        self.assertEqual(self.context.current_outcome, ServiceCurrentOutcome.SUBMITTED)
        self.assertEqual(self.context.outcome_events.count(), 1)
        self.assertEqual(self.context.submissions.count(), 1)
        self.assertEqual(self.journey.status, original)
        self.assertFalse(Access.objects.filter(journey=self.journey).exists())
        self.assertFalse(PaymentObligation.objects.filter(journey=self.journey).exists())

    def test_participant_only_and_exact_review_context(self):
        page = self.client.get(self.prepare_url)
        version = page.context["form"].initial["version"]
        command = {"version": version, "mode": "email", "confirm": "on"}
        for actor in (self.other, self.provider):
            self.client.force_login(actor)
            self.assertEqual(self.client.get(self.prepare_url).status_code, 404)
            self.assertEqual(self.client.post(self.prepare_url, command).status_code, 404)
        self.client.force_login(self.participant)
        self.assertEqual(self.client.post(self.prepare_url, command).status_code, 302)
        attempt = self.context.submissions.get()
        url = reverse("services:participant-submission-declare", args=[self.journey.pk, attempt.pk])
        self.assertEqual(self.client.post(url, {"version": version, "confirm": "on"}).status_code, 409)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(url, {"version": version, "confirm": "on"}).status_code, 404)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, ServiceSubmissionStatus.PREPARED)
        self.assertFalse(self.context.outcome_events.exists())


    def test_review_changes_without_new_attempt_invalidate_both_commands(self):
        old_version = self.client.get(self.prepare_url).context["form"].initial["version"]
        self.context.objective = "Objectif de recette modifié"
        self.context.save(update_fields=["objective", "updated_at"])
        command = {"version": old_version, "mode": "email", "confirm": "on"}
        self.assertEqual(self.client.post(self.prepare_url, command).status_code, 409)
        self.assertFalse(self.context.submissions.exists())
        command["version"] = self.client.get(self.prepare_url).context["form"].initial["version"]
        self.assertEqual(self.client.post(self.prepare_url, command).status_code, 302)
        attempt = self.context.submissions.get()
        url = reverse("services:participant-submission-declare", args=[self.journey.pk, attempt.pk])
        declaration = {
            "version": self.client.get(url).context["form"].initial["version"],
            "confirm": "on",
        }
        t33_services.record_service_outcome(
            context=self.context, actor=self.provider, event_type=ServiceOutcomeEventType.INTERVIEW,
            occurred_at=timezone.now(),
        )
        self.assertEqual(self.client.post(url, declaration).status_code, 409)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, ServiceSubmissionStatus.PREPARED)
        self.assertEqual(self.context.outcome_events.count(), 1)
        self.assertEqual(self.context.submissions.count(), 1)


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locking.")
class ParticipantSubmissionRaceTests(TransactionTestCase):
    def test_same_reviews_prepare_and_declare_at_most_once(self):
        ensure_default_catalog()
        import_module("authorization.migrations.0006_activity_permissions").migrate_activity_permissions(apps, None)
        import_module("authorization.migrations.0007_activity_roles").migrate_activity_roles(apps, None)
        import_module("authorization.migrations.0012_services_opportunity_permissions").seed_t34b_authorization(apps, None)
        users = get_user_model().objects
        provider = users.create_user(username="transmission-race-provider")
        participant = users.create_user(username="transmission-race-participant")
        activity = create_activity(created_by=provider, owner_profile=provider, title="Service de recette")
        grant_activity_role(profile=provider, activity=activity, role=SystemRoleCode.ACTIVITY_SERVICE_MANAGER)
        service = create_service_details(activity=activity, actor=provider, service_kind=ServiceKind.CAREER_SUPPORT)
        journey = create_service_journey(service=service, initiated_by=participant, beneficiary=participant)
        context = journey.service_context
        initial_status = journey.status
        participant_id = participant.pk
        from .participant_submission_web import review_version

        def race(url, version, **fields):
            gate = Barrier(2, timeout=15)

            def worker():
                close_old_connections()
                try:
                    client = Client()
                    client.force_login(users.get(pk=participant_id))
                    gate.wait()
                    return client.post(url, {"version": version, "confirm": "on", **fields}).status_code
                finally:
                    connections.close_all()

            with ThreadPoolExecutor(max_workers=2) as workers:
                a, b = [workers.submit(worker) for _ in range(2)]
                self.assertCountEqual([a.result(timeout=60), b.result(timeout=60)], [302, 409])

        prepare_url = reverse("services:participant-submission-prepare", args=[journey.pk])
        race(prepare_url, review_version(participant, context), mode="email")
        attempt = context.submissions.get()
        self.assertEqual(attempt.status, ServiceSubmissionStatus.PREPARED)
        self.assertFalse(context.outcome_events.exists())
        declare_url = reverse("services:participant-submission-declare", args=[journey.pk, attempt.pk])
        race(declare_url, review_version(participant, context, submission=attempt))
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, ServiceSubmissionStatus.SUBMITTED)
        self.assertEqual(context.submissions.count(), 1)
        self.assertEqual(context.outcome_events.count(), 1)
        journey.refresh_from_db()
        self.assertEqual(journey.status, initial_status)
