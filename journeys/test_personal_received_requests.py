from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from access.models import Access, AccessCredential, AccessUse
from activities.services import create_activity
from authorization.constants import SystemRoleCode
from authorization.models import RolePermission
from authorization.services import grant_activity_role, revoke_mandate
from capacity.models import CapacityReservation
from commerce.models import CommerceOrder
from payments.models import Payment, PaymentObligation

from .models import JourneyStatus, JourneyTransition, RequestStatus, WorkflowKind
from .services import create_journey, create_request, submit_journey


class PersonalRequestDecisionTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="pp07-owner", email="pp07-owner@example.test")
        self.requester = User.objects.create_user(username="pp07-applicant", email="pp07-applicant@example.test")
        self.delegate = User.objects.create_user(username="pp07-delegate", email="pp07-delegate@example.test")
        self.other = User.objects.create_user(username="pp07-other", email="pp07-other@example.test")
        self.activity = create_activity(created_by=self.owner, owner_profile=self.owner, title="Inscription personnelle")
        self.request = self.make_request(self.activity)
        self.api = APIClient()
        self.list_url = reverse("activities_api:personal-received-requests")
        self.detail_url = reverse("activities_api:personal-received-request", kwargs={"pk": self.request.pk})

    def make_request(self, activity, workflow=WorkflowKind.REGISTRATION):
        journey = create_journey(
            initiated_by=self.requester, beneficiary=self.requester,
            activity=activity, workflow=workflow,
        )
        submit_journey(journey=journey, actor=self.requester)
        return create_request(journey=journey, requester=self.requester, message="Je souhaite participer.")

    def assert_no_right_or_financial_effect(self):
        self.assertEqual(Access.objects.count(), 0)
        self.assertEqual(AccessCredential.objects.count(), 0)
        self.assertEqual(AccessUse.objects.count(), 0)
        self.assertEqual(CommerceOrder.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(PaymentObligation.objects.count(), 0)
        self.assertEqual(CapacityReservation.objects.count(), 0)

    def test_api_owner_approval_is_only_approval_and_repetition_no_new_transition(self):
        foreign = create_activity(created_by=self.other, owner_profile=self.other, title="Activité tierce")
        other_request = self.make_request(foreign)
        payment_workflow = self.make_request(self.activity, WorkflowKind.ORDER_APPROVAL)
        self.api.force_authenticate(self.owner)
        links = self.api.get(reverse("activities_api:personal")).json()["data"]["links"]
        self.assertEqual(links["received_requests"], self.list_url)
        result = self.api.get(self.list_url)
        self.assertEqual(result.status_code, 200)
        items = result.json()["data"]["items"]
        self.assertEqual([item["id"] for item in items], [str(self.request.pk)])
        self.assertTrue(items[0]["capabilities"]["decide"])
        self.assertEqual(items[0]["links"]["detail"], self.detail_url)
        self.assertNotContains(result, self.requester.email)
        self.assertEqual(self.api.get(reverse("activities_api:personal-received-request", kwargs={"pk": other_request.pk})).status_code, 404)
        self.assertEqual(self.api.post(reverse("activities_api:personal-received-request", kwargs={"pk": payment_workflow.pk}), {"decision": "approve"}, format="json").status_code, 404)
        for malformed in ({"decision": []}, {"decision": "approve", "status": "confirmed"}):
            self.assertEqual(self.api.post(self.detail_url, malformed, format="json").status_code, 400)
        decision = self.api.post(self.detail_url, {"decision": "approve"}, format="json")
        self.assertEqual(decision.status_code, 200, decision.data)
        self.assertTrue(decision.json()["confirmed_by_owner"])
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, RequestStatus.APPROVED)
        self.assertEqual(self.request.journey.status, JourneyStatus.APPROVED)
        self.assertIsNone(self.request.journey.confirmed_at)
        self.assertEqual(self.api.post(self.detail_url, {"decision": "approve"}, format="json").status_code, 409)
        self.assertEqual(JourneyTransition.objects.filter(journey=self.request.journey, to_status=JourneyStatus.APPROVED).count(), 1)
        self.assertEqual(self.api.get(self.list_url).json()["data"]["items"], [])
        self.assertEqual(self.api.get(self.list_url, {"state": "all"}).json()["data"]["items"][0]["status"], "approved")
        self.assert_no_right_or_financial_effect()

    def test_view_only_and_applicant_without_authority(self):
        self.api.force_authenticate(self.requester)
        self.assertEqual(self.api.get(self.list_url).json()["data"]["items"], [])
        self.assertEqual(self.api.post(self.detail_url, {"decision": "approve"}, format="json").status_code, 404)
        mandate = grant_activity_role(profile=self.delegate, activity=self.activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        # Isolate a view-only permission scenario in the synthetic test DB:
        # remove only decide from the real role, preserving its view permission.
        RolePermission.objects.filter(role=mandate.role, permission__code="activity.requests.decide").delete()
        self.api.force_authenticate(self.delegate)
        detail = self.api.get(self.detail_url)
        self.assertEqual(detail.status_code, 200)
        self.assertFalse(detail.json()["capabilities"]["decide"])
        self.assertEqual(self.api.post(self.detail_url, {"decision": "reject"}, format="json").status_code, 403)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, RequestStatus.PENDING)
        self.assert_no_right_or_financial_effect()

    def test_web_reject_and_revocation_no_fabricated_participation(self):
        request = self.make_request(self.activity, WorkflowKind.RESERVATION)
        mandate = grant_activity_role(profile=self.delegate, activity=self.activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        self.client.force_login(self.delegate)
        collection = reverse("journeys:personal-requests")
        detail = reverse("journeys:personal-request-detail", kwargs={"pk": request.pk})
        self.assertContains(self.client.get(reverse("activities:personal")), collection)
        self.assertContains(self.client.get(collection), detail)
        self.assertContains(self.client.get(detail), "Refuser la demande")
        self.assertRedirects(self.client.post(detail, {"decision": "reject"}), detail)
        request.refresh_from_db()
        self.assertEqual(request.status, RequestStatus.REJECTED)
        self.assertEqual(request.journey.status, JourneyStatus.REJECTED)
        self.assertNotContains(self.client.get(detail), "Refuser la demande")
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertNotContains(self.client.get(reverse("activities:personal")), collection)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.post(detail, {"decision": "approve"}).status_code, 404)
        self.assert_no_right_or_financial_effect()
