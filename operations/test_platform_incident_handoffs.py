"""F6: owner incident queue remains the single register and authority."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from events.models import Event, EventStatus, EventVisibility

from .models import (
    IncidentCategory, IncidentSeverity, IncidentStatus,
    OperationsAuditLog, OperationsIncident,
)
from .product_overview import DEMO_SEED, build_product_operations_overview


class PlatformIncidentHandoffTests(TestCase):
    def setUp(self):
        user = get_user_model()
        self.operator = user.objects.create_user(username="incident-operator-f6", password="x")
        self.staff = user.objects.create_user(username="incident-staff-f6", password="x", is_staff=True)
        self.mandate = grant_platform_role(
            profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=self.operator,
        )
        self.incidents_url = reverse("operations:incidents")
        self.create_url = reverse("operations:incident-new")

    def _record(self, title, **values):
        return OperationsIncident.objects.create(
            title=title, opened_by=self.operator, description="Description de recette",
            **values,
        )

    def test_existing_registry_is_paginated_and_filters_keep_the_same_scope(self):
        rows = OperationsIncident.objects.bulk_create([
            OperationsIncident(
                title=f"Situation synthétique {number:03d}",
                opened_by=self.operator,
                description="Lecture synthétique",
                category=IncidentCategory.SUPPORT,
                severity=IncidentSeverity.HIGH,
            )
            for number in range(105)
        ])
        # Same timestamp verifies the deterministic identity tie-break.
        OperationsIncident.objects.filter(pk__in=[r.pk for r in rows]).update(created_at=timezone.now())
        outside = self._record(
            "Situation autre domaine", category=IncidentCategory.EVENT, severity=IncidentSeverity.HIGH,
        )
        self.client.force_login(self.operator)
        ids = []
        filters = {"category": "support", "severity": "high", "q": "Situation"}
        for page_number, expected_length in ((1, 30), (2, 30), (3, 30), (4, 15)):
            page = self.client.get(self.incidents_url, {**filters, "page": page_number})
            self.assertEqual(page.status_code, 200)
            self.assertIn("no-store", page["Cache-Control"])
            self.assertEqual(page.context["page_obj"].paginator.count, 105)
            records = list(page.context["incidents"])
            self.assertEqual(len(records), expected_length)
            for record in records:
                self.assertTrue({"description", "resolution", "metadata"}.issubset(record.get_deferred_fields()))
            ids.extend(record.pk for record in records)
            self.assertNotContains(page, outside.title)
            if page_number < 4:
                self.assertContains(page, "category=support")
                self.assertContains(page, "severity=high")
                self.assertContains(page, "q=Situation")
                self.assertContains(page, f"page={page_number + 1}")
        self.assertEqual(len(set(ids)), 105)
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(set(ids), {row.pk for row in rows})

    def test_linked_event_uses_canonical_activity_title(self):
        start = timezone.now() + timedelta(days=2)
        event = Event.objects.create(
            organizer=self.operator, title="Activité de recette F6",
            status=EventStatus.PUBLISHED, visibility=EventVisibility.PUBLIC,
            start_at=start, end_at=start + timedelta(hours=2),
        )
        self._record("Incident événement synthétique", category=IncidentCategory.EVENT, event=event)
        self.client.force_login(self.operator)
        response = self.client.get(self.incidents_url, {"category": "event"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Activité de recette F6")
        row = list(response.context["incidents"])[0]
        self.assertEqual(row.event.activity.title, event.activity.title)
        self.assertIn("metadata", row.get_deferred_fields())

    def test_critical_signal_opens_its_real_non_terminal_non_demo_population(self):
        real = self._record(
            "Incident critique à traiter", category=IncidentCategory.NOTIFICATION,
            severity=IncidentSeverity.CRITICAL, status=IncidentStatus.INVESTIGATING,
        )
        demo = self._record(
            "Incident critique de démonstration", category=IncidentCategory.NOTIFICATION,
            severity=IncidentSeverity.CRITICAL, metadata={"seed": DEMO_SEED},
        )
        closed = self._record(
            "Incident critique terminé", category=IncidentCategory.NOTIFICATION,
            severity=IncidentSeverity.CRITICAL, status=IncidentStatus.RESOLVED,
            resolution="Résolution synthétique",
        )
        self.client.force_login(self.operator)
        signal = next(s for s in build_product_operations_overview(self.operator)["signals"]
                      if s["code"] == "critical_incidents")
        self.assertEqual(signal["count"], 1)
        self.assertEqual(signal["action_url"], self.incidents_url + "?status=active&severity=critical&population=operational")
        queue = self.client.get(signal["action_url"])
        self.assertEqual({item.pk for item in queue.context["incidents"]}, {real.pk})
        self.assertNotContains(queue, demo.title)
        self.assertNotContains(queue, closed.title)
        demo_queue = self.client.get(self.incidents_url, {"population": "demo"})
        self.assertContains(demo_queue, demo.title)
        self.assertTrue(list(demo_queue.context["incidents"])[0].demo_record)
        self.assertContains(demo_queue, "Démonstration")

    def test_invalid_filter_does_not_broaden_to_all_incidents(self):
        record = self._record("Situation confidentielle de recette", category=IncidentCategory.SUPPORT)
        self.client.force_login(self.operator)
        for filters in ({"category": "unknown"}, {"population": "unknown"}, {"status": "unknown"}, {"q": "x" * 101}):
            with self.subTest(filters=filters):
                response = self.client.get(self.incidents_url, filters)
                self.assertTrue(response.context["invalid_filter"])
                self.assertEqual(response.context["page_obj"].paginator.count, 0)
                self.assertNotContains(response, record.title)
                self.assertContains(response, "Le filtre demandé n'est pas reconnu")

    def test_assistance_and_system_open_existing_owner_register_and_create_followup(self):
        self.client.force_login(self.operator)
        operations_page = self.client.get(reverse("platform_web:operations"))
        system_page = self.client.get(reverse("platform_web:system"))
        self.assertContains(operations_page, self.incidents_url + "?category=support")
        self.assertContains(operations_page, self.create_url)
        self.assertContains(system_page, self.incidents_url + "?category=notification")
        self.assertContains(system_page, self.incidents_url + "?category=automation")
        self.assertContains(system_page, "Un échec observé n'est pas nécessairement un incident enregistré.")
        create_page = self.client.get(self.create_url, {"category": "support"})
        self.assertEqual(create_page.status_code, 200)
        self.assertIn("no-store", create_page["Cache-Control"])
        self.assertEqual(create_page.context["form"].initial["category"], "support")
        self.assertFalse(OperationsIncident.objects.exists())
        result = self.client.post(self.create_url, {
            "title": "Incident d'assistance synthétique",
            "description": "Situation à examiner dans le périmètre autorisé.",
            "category": "support", "severity": "medium",
        })
        incident = OperationsIncident.objects.get(title="Incident d'assistance synthétique")
        self.assertRedirects(result, reverse("operations:incident-detail", args=[incident.pk]))
        self.assertEqual(incident.opened_by_id, self.operator.pk)
        self.assertEqual(incident.status, IncidentStatus.OPEN)
        self.assertTrue(OperationsAuditLog.objects.filter(
            action="incident.created", target_id=str(incident.pk), actor=self.operator,
        ).exists())
        followup = self.client.get(reverse("operations:incident-detail", args=[incident.pk]))
        self.assertIn("no-store", followup["Cache-Control"])
        self.assertContains(followup, self.incidents_url + "?category=support")

    def test_owner_authority_controls_registry_after_revocation(self):
        record = self._record("Incident synthétique", category=IncidentCategory.SUPPORT)
        detail = reverse("operations:incident-detail", args=[record.pk])
        self.client.force_login(self.staff)
        for url in (self.incidents_url, self.create_url, detail):
            self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(detail).status_code, 200)
        revoke_mandate(mandate=self.mandate)
        for url in (self.incidents_url, self.create_url, detail):
            self.assertEqual(self.client.get(url).status_code, 403)
