"""The passenger capacity pool is the serialisation point for assignment/reservation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from queue import Queue
import time
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, transaction
from django.test import TransactionTestCase
from django.utils import timezone

from activities.models import Activity, Occurrence
from capacity.models import CapacityPool
from capacity.services import InsufficientCapacity, reserve_capacity
from journeys.models import WorkflowKind
from journeys.services import create_journey
from organizations.models import Organization, SpaceArchetype
from transport.models import TransportDeparture, TransportRoute, TransportService, Vehicle
from transport.services import assign_vehicle


@skipUnless(connection.vendor == "postgresql", "Ce test exerce PostgreSQL.")
class TransportAssignmentConcurrencyTests(TransactionTestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="transport-race")
        space = Organization.objects.create(name="Transport Race", created_by=user, archetype=SpaceArchetype.TRANSPORT_OPERATOR)
        activity = Activity.objects.create(title="Trajet", space=space, created_by=user, status="published")
        route = TransportRoute.objects.create(name="Route", space=space)
        TransportService.objects.create(activity=activity, route=route)
        occurrence = Occurrence.objects.create(
            activity=activity, start_at=timezone.now() + timedelta(days=1), status="scheduled",
        )
        self.pool = CapacityPool.objects.create(activity=activity, occurrence=occurrence, total_quantity=12)
        self.departure = TransportDeparture.objects.create(occurrence=occurrence, passenger_capacity_pool=self.pool)
        self.vehicle = Vehicle.objects.create(space=space, label="Six places", passenger_capacity=6)
        self.journey = create_journey(initiated_by=user, beneficiary=user, activity=activity,
                                      occurrence=occurrence, workflow=WorkflowKind.REGISTRATION)

    @staticmethod
    def _pid(ready):
        with connection.cursor() as cursor:
            cursor.execute("select pg_backend_pid()")
            ready.put(cursor.fetchone()[0])

    def _wait_lock(self, ready):
        pid = ready.get(timeout=5)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            with connection.cursor() as cursor:
                cursor.execute("select pg_stat_clear_snapshot()")
                cursor.execute("select wait_event_type from pg_stat_activity where pid=%s", [pid])
                state = cursor.fetchone()
            if state and state[0] == "Lock":
                return
            time.sleep(0.05)
        self.fail("Le second traitement n'a pas atteint la fenêtre de verrouillage.")

    def _assign(self, ready):
        close_old_connections()
        try:
            self._pid(ready)
            try:
                assign_vehicle(departure=self.departure, vehicle=self.vehicle)
                return "assigned"
            except ValidationError:
                return "refused"
        finally:
            connection.close()

    def _reserve(self, ready):
        close_old_connections()
        try:
            self._pid(ready)
            try:
                reserve_capacity(pool=self.pool, journey=self.journey, quantity=8)
                return "reserved"
            except InsufficientCapacity:
                return "refused"
        finally:
            connection.close()

    def test_reservation_before_assignment_is_not_overridden(self):
        ready = Queue()
        with ThreadPoolExecutor(max_workers=1) as executor:
            with transaction.atomic():
                reserve_capacity(pool=self.pool, journey=self.journey, quantity=8)
                future = executor.submit(self._assign, ready)
                self._wait_lock(ready)
            self.assertEqual(future.result(timeout=20), "refused")
        self.pool.refresh_from_db()
        self.departure.refresh_from_db()
        self.assertEqual(self.pool.total_quantity, 12)
        self.assertIsNone(self.departure.vehicle_id)
        self.assertEqual(self.pool.reservations.get().quantity, 8)

    def test_assignment_before_reservation_reduces_limit_atomically(self):
        ready = Queue()
        with ThreadPoolExecutor(max_workers=1) as executor:
            with transaction.atomic():
                assign_vehicle(departure=self.departure, vehicle=self.vehicle)
                future = executor.submit(self._reserve, ready)
                self._wait_lock(ready)
            self.assertEqual(future.result(timeout=20), "refused")
        self.pool.refresh_from_db()
        self.departure.refresh_from_db()
        self.assertEqual(self.pool.total_quantity, 6)
        self.assertEqual(self.departure.vehicle_id, self.vehicle.pk)
        self.assertFalse(self.pool.reservations.exists())
