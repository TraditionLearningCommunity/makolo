"""PP10: real PostgreSQL races through existing owners, on a personal Activity."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from activities.models import Activity, Occurrence
from authorization.constants import SystemRoleCode
from authorization.models import Role
from authorization.services import grant_activity_role
from capacity.models import CapacityPool, CapacityReservation, CapacityReservationStatus
from capacity.selectors import capacity_availability
from capacity.services import InsufficientCapacity, reserve_capacity
from domain_events.contracts import DomainEventType
from domain_events.models import DomainEventOutbox
from journeys.models import Journey, JourneyStatus, WorkflowKind
from test_support.authorization_catalog import restore_test_authority_catalog

from .models import PlacementAssignment, PlacementPlan, PlacementUnit


User = get_user_model()


@skipUnless(connection.vendor == "postgresql", "Verrouillage PostgreSQL réel requis.")
class PersonalPP10ConcurrencyTests(TransactionTestCase):
    def setUp(self):
        if not Role.objects.exists():
            restore_test_authority_catalog()
        self.owner = User.objects.create_user(username="pp10-owner")
        self.operators = [
            User.objects.create_user(username=f"pp10-operator-{i}") for i in range(2)
        ]
        self.participants = [
            User.objects.create_user(username=f"pp10-participant-{i}") for i in range(2)
        ]
        self.outsider = User.objects.create_user(username="pp10-outsider")
        self.activity = Activity.objects.create(
            owner_profile=self.owner, created_by=self.owner, title="PP10 Personal"
        )
        self.occurrence = Occurrence.objects.create(
            activity=self.activity, label="PP10 date",
            start_at=timezone.now() + timedelta(days=1),
            end_at=timezone.now() + timedelta(days=1, hours=1),
        )
        for operator in self.operators:
            grant_activity_role(
                profile=operator, activity=self.activity,
                role_code=SystemRoleCode.ACTIVITY_OPERATIONS_MANAGER,
                granted_by=self.owner, source="pp10-test",
            )
        self.journeys = [
            Journey.objects.create(
                initiated_by=participant, beneficiary=participant,
                activity=self.activity, occurrence=self.occurrence,
                workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED,
            )
            for participant in self.participants
        ]
        self.pool = CapacityPool.objects.create(
            activity=self.activity, occurrence=self.occurrence, total_quantity=1
        )
        self.plan = PlacementPlan.objects.create(
            occurrence=self.occurrence, key="pp10-plan", label="PP10 placement"
        )
        self.exclusive = PlacementUnit.objects.create(
            plan=self.plan, key="pp10-unit", label="PP10 place", exclusive=True
        )

    def _reserve(self, barrier, journey_id):
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            try:
                reservation = reserve_capacity(
                    pool=CapacityPool.objects.get(pk=self.pool.pk),
                    journey=Journey.objects.get(pk=journey_id),
                    quantity=1, source_key=f"pp10:{journey_id}",
                )
                return ("success", reservation.pk)
            except InsufficientCapacity:
                return ("insufficient", None)
        finally:
            connection.close()

    def test_two_personal_capacity_holds_share_one_exact_pool(self):
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as executor:
            work = [executor.submit(self._reserve, barrier, j.pk) for j in self.journeys]
            results = [future.result(timeout=20) for future in work]
        self.assertCountEqual([result[0] for result in results], ["success", "insufficient"])
        rows = CapacityReservation.objects.filter(pool=self.pool)
        self.assertEqual(rows.count(), 1)
        self.assertEqual(rows.get().status, CapacityReservationStatus.HELD)
        self.assertEqual(rows.get().quantity, 1)
        available = capacity_availability(self.pool)
        self.assertEqual((available.total, available.held, available.committed, available.available), (1, 1, 0, 0))
        self.assertFalse(PlacementAssignment.objects.exists())

    def _assign(self, barrier, operator_id, participant_id):
        close_old_connections()
        try:
            client = APIClient()
            client.force_authenticate(user=User.objects.get(pk=operator_id))
            barrier.wait(timeout=10)
            return client.post(
                reverse("operations_api:placement-assignments", args=[self.plan.pk]),
                {"unit_id": str(self.exclusive.pk), "profile_id": str(participant_id)},
                format="json",
            ).status_code
        finally:
            connection.close()

    def test_two_authorized_personal_operators_one_exclusive_place(self):
        url = reverse("operations_api:placement-assignments", args=[self.plan.pk])
        client = APIClient()
        client.force_authenticate(user=self.outsider)
        self.assertEqual(client.post(url, {
            "unit_id": str(self.exclusive.pk), "profile_id": str(self.participants[0].pk),
        }, format="json").status_code, 403)
        client.force_authenticate(user=self.operators[0])
        self.assertEqual(client.post(url, {
            "unit_id": str(self.exclusive.pk), "profile_id": str(self.outsider.pk),
        }, format="json").status_code, 400)
        self.assertFalse(PlacementAssignment.objects.exists())
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as executor:
            work = [
                executor.submit(self._assign, barrier, op.pk, participant.pk)
                for op, participant in zip(self.operators, self.participants)
            ]
            results = [future.result(timeout=20) for future in work]
        self.assertCountEqual(results, [201, 400])
        rows = PlacementAssignment.objects.filter(plan=self.plan)
        self.assertEqual(rows.count(), 1)
        placed = rows.get()
        self.assertIsNone(placed.ended_at)
        self.assertEqual(placed.unit_id, self.exclusive.pk)
        self.assertIn(placed.profile_id, [p.pk for p in self.participants])
        self.assertIn(placed.assigned_by_id, [p.pk for p in self.operators])
        self.assertEqual(DomainEventOutbox.objects.filter(
            event_type=DomainEventType.PLACEMENT_ASSIGNED, source_id=str(placed.pk)
        ).count(), 1)
        self.assertEqual(DomainEventOutbox.objects.filter(
            event_type=DomainEventType.PLACEMENT_ASSIGNED,
        ).count(), 1)
        self.assertFalse(CapacityReservation.objects.exists())
