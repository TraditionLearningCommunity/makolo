"""Complete existing Domain Events failure projection without raw payload or mutation."""
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from core.models import DomainEventConsumption, DomainEventOutbox


class SystemFailureRegisterTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="failure-register-operator")
        self.reader = User.objects.create_user(username="failure-register-reader", is_staff=True)
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.system = reverse("platform_web:system")
        self.url = self.system + "failures/"
        self.event = self.make_event("a")
        self.other = self.make_event("b")
        for i in range(33):
            DomainEventConsumption.objects.create(event=self.event, consumer=f"owner-{i:02}",
                status="failed", attempts=2, last_error="synthetic-private-failure")
        DomainEventConsumption.objects.create(event=self.other, consumer="owner-00",
            status="failed", attempts=1, last_error="synthetic-private-failure")
        DomainEventConsumption.objects.create(event=self.event, consumer="completed",
            status="processed", last_error="synthetic-private-failure")

    def make_event(self, key):
        return DomainEventOutbox.objects.create(event_type="synthetic.failure.register", source_type="synthetic",
            source_id="synthetic-private-source", payload={"secret": "synthetic-private-payload"},
            last_error="synthetic-private-event", idempotency_key=f"synthetic-private-idem-{key}")

    def test_all_failures_paginated_same_safe_scope(self):
        self.assertContains(self.client.get(self.system),self.url)
        before = list(DomainEventConsumption.objects.order_by("pk").values())
        keys=[]
        for page,length in ((1,30),(2,4)):
            with CaptureQueriesContext(connection) as captured:
                response=self.client.get(self.url,{"page":page})
            self.assertEqual(response.status_code,200)
            self.assertIn("no-store",response["Cache-Control"])
            self.assertEqual(response.context["failure_page"].paginator.count,34)
            self.assertEqual(len(response.context["failure_page"]),length)
            for row in response.context["failure_page"]:
                self.assertEqual(set(row),{"event_id","event_type","consumer","attempts","max_attempts","status","last_changed"})
                keys.append((row["event_id"],row["consumer"]))
            for q in captured.captured_queries:
                if "core_domainevent" in q["sql"].lower():
                    for field in ("payload","last_error","idempotency_key","source_id","space_id","activity_id"):
                        self.assertNotIn(field,q["sql"].lower())
            for hidden in ("synthetic-private-payload","synthetic-private-failure","synthetic-private-source",
                           "synthetic-private-event","synthetic-private-idem"):
                self.assertNotContains(response,hidden)
        self.assertEqual(len(set(keys)),34)
        self.assertEqual(list(DomainEventConsumption.objects.order_by("pk").values()),before)

    def test_filters_never_broaden_and_no_mutation_or_authority(self):
        response=self.client.get(self.url,{"event":str(self.event.pk)})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context["failure_page"].paginator.count,33)
        self.assertContains(response,"event="+str(self.event.pk))
        both=self.client.get(self.url,{"event":str(self.event.pk),"consumer":"owner-00"})
        self.assertEqual(both.context["failure_page"].paginator.count,1)
        self.assertEqual(both.context["failure_page"][0]["event_id"],str(self.event.pk))
        self.assertEqual(self.client.get(self.url,{"consumer":"owner-00"}).context["failure_page"].paginator.count,2)
        for filt in ({"event":"bad"},{"event":str(uuid4())},{"consumer":"owner"},{"consumer":"x"*101},{"consumer":"completed"}):
            result=self.client.get(self.url,filt)
            self.assertEqual(result.status_code,200)
            self.assertEqual(result.context["failure_page"].paginator.count,0)
        self.assertEqual(self.client.post(self.url,{}).status_code,405)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.url).status_code,403)
