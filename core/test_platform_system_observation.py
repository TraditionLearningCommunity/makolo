"""System view: bounded read-only observations, never raw domain event contents."""
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from core.models import (
    DomainEventConsumption, DomainEventConsumptionStatus,
    DomainEventOutbox, DomainEventStatus,
)
from core.platform_system_projection import FAILURE_LIMIT, operator_event_status
from operations.models import WorkerHeartbeat


class PlatformSystemObservationTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.operator = user_model.objects.create_user(
            username="system-observer", email="system-observer@example.test", password="test-only",
        )
        self.staff = user_model.objects.create_user(
            username="system-staff", email="system-staff@example.test", password="test-only", is_staff=True,
        )
        grant_platform_role(
            profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=self.operator,
        )
        self.url = reverse("platform_web:system")

    def make_event(self, status):
        return DomainEventOutbox.objects.create(
            event_type="synthetic.observation", source_type="synthetic",
            source_id="synthetic-source-private", payload={"marker": "synthetic-payload-private"},
            status=status, last_error="synthetic-event-error-private",
            idempotency_key=f"synthetic-idempotency-private-{status}",
        )

    def test_permission_and_empty_observation(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        with self.assertRaises(PermissionDenied):
            operator_event_status(self.staff)
        self.client.force_login(self.operator)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertFalse(WorkerHeartbeat.objects.exists())
        self.assertContains(response, "état des services inconnu")
        self.assertFalse(response.context["domain_events"]["consumptions_observed"])
        self.assertFalse(response.context["domain_events"]["failures_truncated"])
        self.assertContains(response, "activité des services destinataires non établie")
        self.assertContains(response, "Une relance nécessite une vérification technique et n’est pas disponible depuis cet écran.")
        self.assertNotContains(response, 'class="status healthy"')

    def test_counts_and_bounded_failure_metadata_without_sensitive_columns(self):
        baseline = operator_event_status(self.operator)
        events = {status: self.make_event(status) for status in DomainEventStatus.values}
        for status in DomainEventConsumptionStatus.values:
            if status == DomainEventConsumptionStatus.FAILED:
                continue
            DomainEventConsumption.objects.create(
                event=events[DomainEventStatus.PROCESSED], consumer=f"synthetic-{status}", status=status,
            )
        for i in range(FAILURE_LIMIT + 1):
            DomainEventConsumption.objects.create(
                event=events[DomainEventStatus.FAILED], consumer=f"synthetic-failure-{i:02d}",
                status=DomainEventConsumptionStatus.FAILED, attempts=2,
                last_error="synthetic-consumption-error-private",
            )

        with CaptureQueriesContext(connection) as captured:
            projection = operator_event_status(self.operator)
        domain_queries = [row["sql"].lower() for row in captured.captured_queries
                          if "core_domainevent" in row["sql"].lower()]
        self.assertEqual(len(domain_queries), 3)
        for query in domain_queries:
            for forbidden in ("payload", "last_error", "idempotency_key", "source_id"):
                self.assertNotIn(forbidden, query)
        for status in DomainEventStatus.values:
            self.assertEqual(projection["event_counts"][status], baseline["event_counts"].get(status, 0) + 1)
        for status in DomainEventConsumptionStatus.values:
            increment = FAILURE_LIMIT + 1 if status == DomainEventConsumptionStatus.FAILED else 1
            self.assertEqual(projection["consumption_counts"][status],
                             baseline["consumption_counts"].get(status, 0) + increment)
        self.assertTrue(projection["events_observed"])
        self.assertTrue(projection["consumptions_observed"])
        self.assertTrue(projection["failures_truncated"])
        self.assertEqual(len(projection["failures"]), FAILURE_LIMIT)
        self.assertEqual(set(projection["failures"][0]), {
            "event_id", "event_type", "consumer", "attempts", "max_attempts", "status", "last_changed",
        })
        self.assertEqual([row["last_changed"] for row in projection["failures"]],
                         sorted([row["last_changed"] for row in projection["failures"]], reverse=True))
        self.assertFalse(projection["requeue_available"])

        self.client.force_login(self.operator)
        before = (list(DomainEventOutbox.objects.values()), list(DomainEventConsumption.objects.values()))
        response = self.client.get(self.url)
        self.assertContains(response, "Seuls les 30 échecs")
        self.assertContains(response, '<caption>États des enregistrements observés</caption>', html=True)
        self.assertContains(response, '<th scope="row">Traitements</th>', html=True)
        self.assertContains(response, "Non applicable")
        self.assertContains(response, "synthetic.observation")
        self.assertContains(response, "<summary>Détails techniques</summary>", html=True)
        self.assertContains(response, "Traitement en échec")
        self.assertNotContains(response, "<td>synthetic.observation</td>", html=True)
        for forbidden in ("synthetic-payload-private", "synthetic-event-error-private",
                          "synthetic-consumption-error-private", "synthetic-idempotency-private",
                          "synthetic-source-private"):
            self.assertNotContains(response, forbidden)
            self.assertNotIn(forbidden, repr(projection))
        after = (list(DomainEventOutbox.objects.values()), list(DomainEventConsumption.objects.values()))
        self.assertEqual(before, after)
