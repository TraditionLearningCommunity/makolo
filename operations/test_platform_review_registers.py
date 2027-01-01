from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from core.demo_markers import DEMO_SEED
from events.models import Event, EventStatus
from operations.product_overview import build_product_operations_overview
from organizations.models import Organization, OrganizationVerificationStatus


class PlatformReviewRegistersTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="review-register-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.holder = User.objects.create_user(username="review-register-holder")
        self.demo = User.objects.create_user(username="review-register-demo", metadata={"seed": DEMO_SEED})
        self.client.force_login(self.operator)

    def test_signal_and_complete_verification_queue_same_population(self):
        statuses = [OrganizationVerificationStatus.NEW, OrganizationVerificationStatus.PENDING]
        admitted = [Organization.objects.create(name=f"Pending fixture {i:03}", created_by=self.holder,
                                                 verification_status=statuses[i % 2])
                    for i in range(104)]
        demo = Organization.objects.create(name="Pending fixture demo", created_by=self.demo,
                                            verification_status=OrganizationVerificationStatus.PENDING)
        verified = Organization.objects.create(name="Pending fixture verified", created_by=self.holder,
                                                verification_status=OrganizationVerificationStatus.VERIFIED)
        url = reverse("operations:organizations")
        query = "?verification=to_review&population=operational"
        home = self.client.get(reverse("platform_web:home"))
        self.assertContains(home, url + "?verification=to_review&amp;population=operational")
        self.assertContains(self.client.get(reverse("operations:dashboard")),
                            url + "?verification=to_review&amp;population=operational")
        overview = build_product_operations_overview(self.operator)
        signal = next(row for row in overview["signals"] if row["code"] == "verification_queue")
        self.assertEqual(signal["count"], len(admitted))
        self.assertEqual(signal["action_url"], url + query)
        collected = []
        for page_number, length in ((1, 30), (2, 30), (3, 30), (4, 14)):
            response = self.client.get(url, {"verification": "to_review", "population": "operational", "page": page_number, "q": "Pending fixture"})
            self.assertEqual(response.context["page_obj"].paginator.count, len(admitted))
            rows = list(response.context["organizations"])
            self.assertEqual(len(rows), length)
            collected.extend(row.pk for row in rows)
            self.assertNotContains(response, demo.name)
            self.assertNotContains(response, verified.name)
            self.assertIn("no-store", response["Cache-Control"])
            self.assertContains(response, "verification=to_review")
            self.assertContains(response, "population=operational")
            self.assertContains(response, "q=Pending+fixture")
        self.assertEqual(set(collected), {row.pk for row in admitted})
        self.assertEqual(len(collected), len(set(collected)))
        self.assertContains(self.client.get(url, {"q": demo.name}), demo.name)
        self.assertContains(self.client.get(url, {"q": verified.name}), verified.name)
        self.assertEqual(self.client.get(url, {"verification": "bad"}).context["page_obj"].paginator.count, 0)

    def test_event_vertical_register_remains_event_only_with_pagination(self):
        start = timezone.now() + timedelta(days=3)
        events = [Event.objects.create(organizer=self.holder, title=f"Review fixture {i:03}",
                                       status=EventStatus.DRAFT, start_at=start, end_at=start+timedelta(hours=1))
                  for i in range(34)]
        demo = Event.objects.create(organizer=self.holder, title="Review fixture demo",
                                    status=EventStatus.DRAFT, start_at=start, end_at=start+timedelta(hours=1),
                                    metadata={"seed": DEMO_SEED})
        other = Event.objects.create(organizer=self.holder, title="Unrelated fixture",
                                     status=EventStatus.DRAFT, start_at=start, end_at=start+timedelta(hours=1))
        Activity.objects.create(owner_profile=self.holder, title="Review fixture non-Event")
        url = reverse("operations:events")
        params = {"q": "Review fixture", "status": EventStatus.DRAFT, "population": "operational"}
        ids = []
        for number, size in ((1, 30), (2, 4)):
            response = self.client.get(url, {**params, "page": number})
            rows = list(response.context["events"])
            self.assertEqual(len(rows), size)
            self.assertEqual(response.context["page_obj"].paginator.count, 34)
            self.assertContains(response, reverse("platform_web:event-decision", args=[rows[0].pk]))
            self.assertNotContains(response, demo.title)
            self.assertNotContains(response, other.title)
            self.assertNotContains(response, "Review fixture non-Event")
            self.assertIn("no-store", response["Cache-Control"])
            ids.extend(row.pk for row in rows)
        self.assertEqual(set(ids), {event.pk for event in events})
        self.assertEqual(len(ids), len(set(ids)))

    def test_no_new_authority_for_registers(self):
        self.client.force_login(self.holder)
        for name in ("operations:organizations", "operations:events"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.client.force_login(self.operator)
        for name in ("operations:organizations", "operations:events"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)
