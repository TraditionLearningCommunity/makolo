"""F20/F22: explicit review and human incident creation from one recorded failure."""
import threading
import unittest
from urllib.parse import urlencode
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from core.models import DomainEventConsumption, DomainEventOutbox
from operations.incident_services import IncidentReviewConflict, create_incident_from_failure
from operations.models import OperationsAuditLog, OperationsIncident


class FailureIncidentHandoffTests(TestCase):
    def setUp(self):
        User=get_user_model()
        self.operator=User.objects.create_user(username="failure-handoff-operator")
        self.staff=User.objects.create_user(username="failure-handoff-staff", is_staff=True)
        self.mandate=grant_platform_role(profile=self.operator,role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.event=DomainEventOutbox.objects.create(event_type="synthetic.handoff",source_type="synthetic",
            source_id="synthetic-private-source",payload={"hidden":"synthetic-private-payload"},
            idempotency_key="synthetic-private-key",last_error="synthetic-private-event-error")
        self.failure=DomainEventConsumption.objects.create(event=self.event,consumer="synthetic-owner",
            status="failed",last_error="synthetic-private-consumption-error")
        self.create=reverse("operations:incident-new")
        self.register=reverse("platform_web:system-failure-register")
        self.url=self.create+"?"+urlencode({"failure_event":str(self.event.pk),"failure_consumer":self.failure.consumer})

    def data(self):
        return {"title":"Incident synthétique à examiner","description":"Constat humain de recette.",
                "category":"automation","severity":"medium",
                "expected_failure_version":self.failure.updated_at.isoformat()}

    def test_explicit_handoff_creates_only_one_owner_incident_when_requested(self):
        register=self.client.get(self.register)
        self.assertContains(register,"failure_event="+str(self.event.pk))
        self.assertContains(register,"failure_consumer="+self.failure.consumer)
        page=self.client.get(self.url)
        self.assertContains(page,str(self.event.pk))
        self.assertContains(page,self.failure.consumer)
        self.assertContains(page,"expected_failure_version")
        self.assertEqual(page.context["form"].initial["category"],"automation")
        self.assertFalse(OperationsIncident.objects.exists())
        self.assertIn("no-store",page["Cache-Control"])
        for hidden in ("synthetic-private-source","synthetic-private-payload","synthetic-private-key",
                       "synthetic-private-event-error","synthetic-private-consumption-error"):
            self.assertNotContains(page,hidden)
        before=self.failure.updated_at
        response=self.client.post(self.url,self.data())
        record=OperationsIncident.objects.get()
        self.assertRedirects(response,reverse("operations:incident-detail",args=[record.pk]))
        self.assertIn(str(self.event.pk),record.description)
        self.assertIn(self.failure.consumer,record.description)
        self.assertIn("Constat humain de recette.",record.description)
        self.assertEqual(record.opened_by_id,self.operator.pk)
        self.assertEqual(record.metadata,{})
        self.assertFalse(record.activity_id)
        self.failure.refresh_from_db()
        self.assertEqual(self.failure.status,"failed")
        self.assertEqual(self.failure.updated_at,before)
        self.assertTrue(OperationsAuditLog.objects.filter(action="incident.created",target_id=str(record.pk)).exists())

    def test_changed_or_invalid_failure_and_revocation_never_create_contextual_incident(self):
        page=self.client.get(self.url)
        self.assertContains(page,"expected_failure_version")
        old=self.data()
        bad=self.client.post(self.url,{k:v for k,v in old.items() if k!="expected_failure_version"})
        self.assertEqual(bad.status_code,409)
        self.assertContains(bad,"Constat humain de recette.",status_code=409)
        self.assertEqual(self.client.post(self.create,old).status_code,409)
        self.failure.attempts+=1
        self.failure.save(update_fields=["attempts","updated_at"])
        self.assertEqual(self.client.post(self.url,old).status_code,409)
        self.failure.refresh_from_db()
        current=self.data()
        self.failure.status="processed"
        self.failure.save(update_fields=["status","updated_at"])
        self.assertEqual(self.client.post(self.url,current).status_code,409)
        self.assertEqual(self.client.get(self.url).status_code,404)
        for query in ({"failure_event":str(uuid4()),"failure_consumer":self.failure.consumer},
                      {"failure_event":str(self.event.pk)},{"failure_consumer":self.failure.consumer},
                      {"failure_event":"bad","failure_consumer":self.failure.consumer}):
            self.assertEqual(self.client.get(self.create+"?"+urlencode(query)).status_code,404)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.url,old).status_code,403)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.assertFalse(OperationsIncident.objects.exists())

    def test_ordinary_incident_creation_unchanged(self):
        page=self.client.get(self.create,{"category":"support"})
        self.assertEqual(page.context["form"].initial["category"],"support")
        self.assertNotContains(page,"expected_failure_version")
        ordinary=self.data();ordinary.pop("expected_failure_version")
        ordinary["category"]="support"
        self.assertEqual(self.client.post(self.create,ordinary).status_code,302)
        record=OperationsIncident.objects.get()
        self.assertEqual(record.description,"Constat humain de recette.")
        self.assertEqual(record.category,"support")


@unittest.skipUnless(connection.vendor == "postgresql", "Failure review locks require PostgreSQL")
class FailureIncidentConcurrencyTests(TransactionTestCase):
    serialized_rollback = True

    def test_owner_status_change_under_lock_refuses_stale_handoff(self):
        user = get_user_model().objects.create_user(username="failure-handoff-thread", is_superuser=True)
        event = DomainEventOutbox.objects.create(event_type="synthetic.lock", source_type="synthetic",
            idempotency_key="synthetic-handoff-lock")
        failure = DomainEventConsumption.objects.create(event=event, consumer="owner", status="failed")
        expected = failure.updated_at.isoformat()
        started = threading.Event()
        results, errors = [], []

        def open_incident():
            close_old_connections()
            try:
                actor = get_user_model().objects.get(pk=user.pk)
                started.set()
                try:
                    create_incident_from_failure(actor=actor, event_reference=str(event.pk), consumer="owner",
                        expected_version=expected, title="Incident de recette concurrente",
                        description="Constat synthétique", category="automation", severity="medium")
                except IncidentReviewConflict:
                    results.append("conflict")
                else:
                    results.append("created")
            except Exception as exc:
                errors.append(exc)
            finally:
                connections.close_all()

        with transaction.atomic():
            locked = DomainEventConsumption.objects.select_for_update().get(pk=failure.pk)
            worker = threading.Thread(target=open_incident)
            worker.start()
            self.assertTrue(started.wait(timeout=10))
            locked.status = "processed"
            locked.save(update_fields=["status", "updated_at"])
        worker.join(timeout=30)
        self.assertFalse(worker.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(results, ["conflict"])
        self.assertFalse(OperationsIncident.objects.exists())
        self.assertFalse(OperationsAuditLog.objects.filter(action="incident.created").exists())
