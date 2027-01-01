"""System presence observation shares the operational population and excludes technical errors."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from core.demo_markers import DEMO_SEED
from operations.models import WorkerHeartbeat, WorkerState
from operations.product_overview import (
    WORKER_PAGE_SIZE, build_product_operations_overview, operator_worker_observation,
)


class PlatformWorkerObservationTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="worker-observer")
        self.other = get_user_model().objects.create_user(username="worker-ordinary", is_staff=True)
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=self.operator)
        self.now = timezone.now()
        self.url = reverse("platform_web:system")
        self.client.force_login(self.operator)

    def worker(self, name, *, delay=3, state=WorkerState.HEALTHY, demo=False):
        return WorkerHeartbeat.objects.create(
            worker_name=name, instance_id="test-instance",
            state=state, last_seen_at=self.now - timedelta(minutes=delay),
            last_error="synthetic-private-worker-error",
            metadata={"seed": DEMO_SEED if demo else "test", "private": "synthetic-private-metadata"},
        )

    def test_filtered_signal_matches_population_and_reaches_second_page(self):
        expected = {self.worker(f"worker-{i:02d}").pk for i in range(WORKER_PAGE_SIZE + 1)}
        self.worker("boundary", delay=2)
        self.worker("new", delay=1)
        self.worker("stopped", state=WorkerState.STOPPED)
        self.worker("demo", demo=True)
        with patch("operations.product_overview.timezone.now", return_value=self.now):
            overview = build_product_operations_overview(self.operator)
            self.assertEqual(overview["metrics"]["stale_workers"], len(expected))
            self.assertEqual(len(overview["workers"]), WORKER_PAGE_SIZE)
            self.assertTrue(overview["workers_truncated"])
            home = self.client.get(reverse("platform_web:home"))
            self.assertContains(home, f'{self.url}?presence=stale#services-heading')
            first = self.client.get(self.url, {"presence": "stale"})
            second = self.client.get(self.url, {"presence": "stale", "worker_page": 2})
        self.assertContains(first, "31 présences")
        self.assertContains(first, "worker_page=2#services-heading")
        first_ids = {r["id"] for r in first.context["worker_page"]}
        second_ids = {r["id"] for r in second.context["worker_page"]}
        self.assertFalse(first_ids & second_ids)
        self.assertEqual(first_ids | second_ids, expected)
        self.assertEqual(first.context["worker_observed_at"], self.now)
        for response in (first, second):
            self.assertIn("no-store", response["Cache-Control"])
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "synthetic-private-worker-error")
            self.assertNotContains(response, "synthetic-private-metadata")

    def test_owner_projection_minimizes_columns_and_does_not_mutate(self):
        self.worker("observed")
        before = list(WorkerHeartbeat.objects.values())
        with CaptureQueriesContext(connection) as queries:
            page = operator_worker_observation(self.operator, at=self.now)["worker_page"]
        worker_queries = [row["sql"].lower() for row in queries.captured_queries if "operations_workerheartbeat" in row["sql"].lower()]
        self.assertEqual(len(worker_queries), 2)
        for sql in worker_queries:
            self.assertNotIn("last_error", sql)
            # metadata is needed for population, but not projected.
            self.assertNotIn('"operations_workerheartbeat"."metadata" as', sql)
        self.assertEqual(set(page[0]), {"id", "worker_name", "instance_id", "state", "last_seen_at", "stale"})
        dashboard = self.client.get(reverse("operations:dashboard"))
        self.assertNotContains(dashboard, "synthetic-private-worker-error")
        self.assertEqual(list(WorkerHeartbeat.objects.values()), before)

    def test_absence_and_access_are_not_confused_with_a_healthy_service(self):
        self.worker("fresh", delay=1)
        response = self.client.get(self.url, {"presence": "stale"})
        self.assertContains(response, "Aucun retard observé")
        self.assertContains(response, "cela ne confirme pas la santé des services")
        invalid = self.client.get(self.url, {"presence": "unknown"})
        self.assertContains(invalid, "Filtre non reconnu")
        self.assertEqual(invalid.context["worker_page"].paginator.count, 0)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url, {"presence": "stale"}).status_code, 403)
        with self.assertRaises(PermissionDenied):
            operator_worker_observation(self.other)
        revoke_mandate(mandate=self.mandate)
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(self.url, {"presence": "stale"}).status_code, 403)
