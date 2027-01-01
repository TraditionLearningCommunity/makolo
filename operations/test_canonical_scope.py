from datetime import timedelta
import threading
import unittest

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import close_old_connections, connection, connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from activities.models import Activity, Occurrence
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, grant_space_role
from events.activity_bridge import sync_event_core
from events.models import Event, EventStatus, EventVisibility
from organizations.models import Organization
from scanner.models import ScannerAssignment

from .incident_services import IncidentReviewConflict, create_incident, update_incident
from .models import IncidentCategory, IncidentSeverity, IncidentStatus, OperationsAuditLog, OperationsIncident


User = get_user_model()


class CanonicalOperationsScopeTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("ops-owner-c", "ops-owner-c@example.com", "Ops-2026!")
        self.manager = User.objects.create_user("ops-manager-c", "ops-manager-c@example.com", "Ops-2026!")
        self.scanner = User.objects.create_user("ops-scanner-c", "ops-scanner-c@example.com", "Ops-2026!")
        self.marketing = User.objects.create_user("ops-marketing-c", "ops-marketing-c@example.com", "Ops-2026!")
        self.finance = User.objects.create_user("ops-finance-c", "ops-finance-c@example.com", "Ops-2026!")
        self.space = Organization.objects.create(name="Operations canonical space", created_by=self.owner)
        grant_space_role(profile=self.owner, space=self.space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        self.activity = Activity.objects.create(space=self.space, created_by=self.owner, title="Activity A")
        self.other_activity = Activity.objects.create(space=self.space, created_by=self.owner, title="Activity B")
        now = timezone.now()
        self.occurrence = Occurrence.objects.create(
            activity=self.activity,
            start_at=now + timedelta(hours=1),
            end_at=now + timedelta(hours=2),
        )
        grant_activity_role(
            profile=self.manager,
            activity=self.activity,
            role=SystemRoleCode.ACTIVITY_OPERATIONS_MANAGER,
            granted_by=self.owner,
            source="test",
        )
        grant_space_role(profile=self.marketing, space=self.space, role=SystemRoleCode.MARKETING, granted_by=self.owner)
        grant_space_role(profile=self.finance, space=self.space, role=SystemRoleCode.FINANCE, granted_by=self.owner)

    def test_incident_can_target_activity_occurrence_without_event(self):
        incident = create_incident(
            actor=self.manager,
            title="Incident départ",
            category=IncidentCategory.OTHER,
            severity=IncidentSeverity.MEDIUM,
            activity=self.activity,
            occurrence=self.occurrence,
            description="Incident purement canonique.",
        )
        self.assertIsNone(incident.event_id)
        self.assertEqual(incident.activity_id, self.activity.pk)
        self.assertEqual(incident.occurrence_id, self.occurrence.pk)
        self.assertEqual(incident.organization_id, self.space.pk)

        incident = update_incident(
            incident=incident,
            actor=self.manager,
            status=IncidentStatus.INVESTIGATING,
        )
        self.assertEqual(incident.status, IncidentStatus.INVESTIGATING)

    def test_activity_manager_is_isolated_from_other_activity(self):
        other = create_incident(
            actor=self.owner,
            title="Other activity incident",
            category=IncidentCategory.OTHER,
            severity=IncidentSeverity.LOW,
            activity=self.other_activity,
            description="Other.",
        )
        with self.assertRaises(PermissionDenied):
            update_incident(incident=other, actor=self.manager, status=IncidentStatus.INVESTIGATING)

    def test_scanner_marketing_and_finance_are_not_operations_managers(self):
        ScannerAssignment.objects.create(activity=self.activity, agent=self.scanner)
        for actor in (self.scanner, self.marketing, self.finance):
            with self.assertRaises(PermissionDenied):
                create_incident(
                    actor=actor,
                    title=f"Denied {actor.username}",
                    category=IncidentCategory.OTHER,
                    severity=IncidentSeverity.LOW,
                    activity=self.activity,
                    description="Denied.",
                )

    def test_event_incident_keeps_legacy_projection_and_derives_canonical_scope(self):
        start = timezone.now() + timedelta(days=1)
        event = Event.objects.create(
            organizer=self.owner,
            organization=self.space,
            title="Legacy operations event",
            status=EventStatus.PUBLISHED,
            visibility=EventVisibility.PUBLIC,
            start_at=start,
            end_at=start + timedelta(hours=2),
        )
        _activity, occurrence = sync_event_core(event)
        event.refresh_from_db()
        incident = create_incident(
            actor=self.owner,
            title="Legacy bridge incident",
            category=IncidentCategory.EVENT,
            severity=IncidentSeverity.MEDIUM,
            event=event,
            description="Legacy Event projection.",
        )
        self.assertEqual(incident.event_id, event.pk)
        self.assertEqual(incident.activity_id, event.activity_id)
        self.assertEqual(incident.occurrence_id, occurrence.pk)
        self.assertEqual(incident.organization_id, self.space.pk)


@unittest.skipUnless(connection.vendor == "postgresql", "Incident review locks require PostgreSQL")
class IncidentReviewConcurrencyTests(TransactionTestCase):
    # Preserve seeded fixture isolation for subsequent serialized TransactionTestCase suites.
    serialized_rollback = True

    def test_two_reviewed_updates_on_same_version_have_one_winner(self):
        first = User.objects.create_user(username="f20-concurrency-first", is_superuser=True)
        second = User.objects.create_user(username="f20-concurrency-second", is_superuser=True)
        incident = create_incident(actor=first, title="Concurrent synthetic incident", category=IncidentCategory.SUPPORT,
            severity=IncidentSeverity.MEDIUM, description="Synthetic incident review")
        version = incident.updated_at.isoformat()
        barrier = threading.Barrier(2)
        results, errors = {}, []

        def decide(actor_id, status, resolution):
            close_old_connections()
            try:
                actor = User.objects.get(pk=actor_id)
                target = OperationsIncident.objects.get(pk=incident.pk)
                barrier.wait(timeout=10)
                try:
                    result = update_incident(incident=target, actor=actor, status=status,
                        resolution=resolution, expected_version=version)
                except IncidentReviewConflict:
                    results[status] = False
                else:
                    results[status] = result.status == status
            except Exception as exc:
                errors.append(exc)
            finally:
                connections.close_all()

        workers = [threading.Thread(target=decide, args=(first.pk, IncidentStatus.RESOLVED, "Resolved by first")),
                   threading.Thread(target=decide, args=(second.pk, IncidentStatus.MONITORING, "Monitored by second"))]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=30)
        self.assertFalse(any(worker.is_alive() for worker in workers))
        self.assertEqual(errors, [])
        self.assertEqual(sorted(results.values()), [False, True])
        incident.refresh_from_db()
        winner = next(status for status, succeeded in results.items() if succeeded)
        self.assertEqual(incident.status, winner)
        self.assertEqual(incident.resolution, "Resolved by first" if winner == IncidentStatus.RESOLVED else "Monitored by second")
        self.assertEqual(bool(incident.resolved_at), winner == IncidentStatus.RESOLVED)
        audit = OperationsAuditLog.objects.get(action="incident.updated", target_id=str(incident.pk))
        self.assertEqual(audit.after["status"], winner)
