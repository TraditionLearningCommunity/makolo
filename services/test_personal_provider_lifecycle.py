from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from access.models import Access
from activities.models import ActivityStatus, ActivityVisibility
from activities.services import create_activity, update_activity_common
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_activity_role, revoke_mandate
from capacity.models import CapacityPool
from commerce.models import CommerceOrder
from journeys.models import Journey, JourneyStatus, RequestStatus
from organizations.models import Organization
from payments.models import Payment, PaymentObligation
from services.models import IntakePolicy, ServiceCurrentOutcome, ServiceKind
from services.services import add_template_step, create_plan_template, create_service_details, publish_plan_template, create_service_journey, submit_service_journey


class PersonalProviderLifecycleTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.provider = User.objects.create_user(username="pp14-provider", password="synthetic")
        self.beneficiary = User.objects.create_user(username="pp14-beneficiary", password="synthetic")
        self.outsider = User.objects.create_user(username="pp14-outsider", password="synthetic")
        self.activity = create_activity(
            created_by=self.provider, owner_profile=self.provider, title="Prestation personnelle PP14",
            visibility=ActivityVisibility.PUBLIC,
        )
        self.manager = grant_activity_role(
            profile=self.provider, activity=self.activity, role=SystemRoleCode.ACTIVITY_SERVICE_MANAGER,
            granted_by=self.provider, source="test-explicit-provider-role",
        )
        self.service = create_service_details(
            activity=self.activity, actor=self.provider, service_kind=ServiceKind.CAREER_SUPPORT,
            intake_policy=IntakePolicy.REVIEW_REQUIRED,
        )
        plan = create_plan_template(service=self.service, actor=self.provider, key="plan", name="Plan PP14")
        add_template_step(template=plan, actor=self.provider, title="Accompagnement convenu")
        publish_plan_template(template=plan, actor=self.provider)
        update_activity_common(activity=self.activity, status=ActivityStatus.PUBLISHED)
        self.client.force_login(self.beneficiary)
        response = self.client.post(reverse("services-api:start", kwargs={"pk": self.service.pk}),
                                    {"objective": "Dossier personnel PP14"}, content_type="application/json",
                                    HTTP_IDEMPOTENCY_KEY="test-personal-provider-start-001")
        self.assertEqual(response.status_code, 201, response.content)
        self.journey = Journey.objects.get(pk=response.json()["journey"]["id"])
        response = self.client.post(reverse("services-api:personal-intake", kwargs={"pk": self.journey.pk}),
                                    {"submit": True}, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        self.journey.refresh_from_db()
        self.assertEqual(self.journey.status, JourneyStatus.PENDING_APPROVAL)
        self.request = self.journey.requests.get()
        self.case = reverse("services:operator-case", args=[self.journey.pk])
        self.action = reverse("services:operator-lifecycle", args=[self.journey.pk])
        self.dashboard = reverse("services:operator-dashboard") + "?context=personal"

    def state(self, value):
        self.journey.refresh_from_db()
        self.assertEqual(self.journey.status, value)

    def test_real_provider_handoff_and_owner_lifecycle(self):
        self.client.force_login(self.provider)
        self.assertContains(self.client.get(reverse("activities:personal")), "Démarches de prestation")
        data = self.client.get(reverse("activities_api:personal")).json()["data"]
        self.assertEqual(data["links"]["web_service_cases"], self.dashboard)
        self.assertContains(self.client.get(self.dashboard), self.case)
        self.assertContains(self.client.get(self.dashboard),
                            reverse("services:operator-service-config", args=[self.service.pk]))
        case = self.client.get(self.case)
        self.assertIn("no-store", case["Cache-Control"])
        self.assertIn("no-store", self.client.get(self.dashboard)["Cache-Control"])
        self.assertContains(case, "Accepter la demande")
        self.assertNotContains(case, "Confirmer la prestation acceptée")
        self.assertIsNone(case.context["assignment_form"])
        self.client.post(self.action, {"action": "start"})
        self.state(JourneyStatus.PENDING_APPROVAL)
        self.client.post(self.action, {"action": "approve", "request_id": str(self.request.pk)})
        self.state(JourneyStatus.APPROVED)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, RequestStatus.APPROVED)
        n = self.journey.transitions.count()
        self.client.post(self.action, {"action": "approve", "request_id": str(self.request.pk)})
        self.assertEqual(self.journey.transitions.count(), n)
        self.assertContains(self.client.get(self.case), "Confirmer la prestation acceptée")
        self.client.post(self.action, {"action": "confirm"})
        self.state(JourneyStatus.CONFIRMED)
        self.client.post(self.action, {"action": "start"})
        self.state(JourneyStatus.IN_PROGRESS)
        step = self.journey.steps.get()
        self.client.post(self.action, {"action": "fulfill"})
        self.state(JourneyStatus.IN_PROGRESS)
        self.client.post(reverse("services:operator-step-start", args=[self.journey.pk, step.pk]))
        self.client.post(reverse("services:operator-step-complete", args=[self.journey.pk, step.pk]))
        self.client.post(self.action, {"action": "fulfill"})
        self.state(JourneyStatus.FULFILLED)
        self.assertEqual(self.journey.service_context.current_outcome, ServiceCurrentOutcome.NOT_SUBMITTED)
        self.assertFalse(self.journey.service_context.outcome_events.exists())
        for model in (CommerceOrder, Payment, PaymentObligation, Access, CapacityPool):
            self.assertFalse(model.objects.exists(), model.__name__)
        self.client.force_login(self.beneficiary)
        self.assertEqual(self.client.get(reverse("core:participant-journey-detail", args=[self.journey.pk])).status_code, 200)
        self.assertEqual(self.client.get(self.case).status_code, 404)

    def test_foreign_platform_role_and_revocation_are_not_personal_scope(self):
        self.client.force_login(self.outsider)
        grant_platform_role(profile=self.outsider, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=self.outsider)
        self.assertNotContains(self.client.get(self.dashboard), self.case)
        self.assertEqual(self.client.get(self.case).status_code, 404)
        self.assertEqual(self.client.post(self.action, {"action": "approve", "request_id": str(self.request.pk)}).status_code, 404)
        self.client.force_login(self.provider)
        revoke_mandate(mandate=self.manager, actor=self.provider)
        self.assertNotContains(self.client.get(reverse("activities:personal")), "Démarches de prestation")
        self.assertNotContains(self.client.get(self.dashboard), self.case)
        self.assertEqual(self.client.get(self.case).status_code, 404)
        self.assertEqual(self.client.post(self.action, {"action": "approve", "request_id": str(self.request.pk)}).status_code, 404)
        self.state(JourneyStatus.PENDING_APPROVAL)

    def test_scope_isolation_and_distinct_request_decision_authority(self):
        # Service manager alone has lifecycle scope, not Request decision authority.
        grant_activity_role(profile=self.outsider, activity=self.activity, role=SystemRoleCode.ACTIVITY_SERVICE_MANAGER)
        self.client.force_login(self.outsider)
        self.assertContains(self.client.get(self.dashboard), self.case)
        self.assertNotContains(self.client.get(self.case), "Accepter la demande")
        self.client.post(self.action, {"action": "approve", "request_id": str(self.request.pk)})
        self.state(JourneyStatus.PENDING_APPROVAL)
        space = Organization.objects.create(name="PP14 Space", created_by=self.provider)
        space_activity = create_activity(created_by=self.provider, space=space, title="Service collectif distinct")
        grant_activity_role(profile=self.provider, activity=space_activity, role=SystemRoleCode.ACTIVITY_SERVICE_MANAGER)
        space_service = create_service_details(activity=space_activity, actor=self.provider, service_kind=ServiceKind.OTHER)
        space_journey = create_service_journey(service=space_service, initiated_by=self.beneficiary,
                                               beneficiary=self.beneficiary, objective="Dossier collectif distinct")
        space_case = reverse("services:operator-case", args=[space_journey.pk])
        self.client.force_login(self.provider)
        self.assertContains(self.client.get(reverse("services:operator-dashboard")), space_case)
        self.assertNotContains(self.client.get(self.dashboard), space_case)
        self.assertEqual(self.client.get(space_case).status_code, 200)
        self.client.post(self.action, {"action": "reject", "request_id": str(self.request.pk)})
        self.state(JourneyStatus.REJECTED)
        self.assertNotContains(self.client.get(self.case), "Confirmer la prestation acceptée")

    def test_foreign_request_rejected_without_replay_or_cross_case_mutation(self):
        other = create_service_journey(service=self.service, initiated_by=self.outsider,
                                       beneficiary=self.outsider, objective="Autre demande")
        submit_service_journey(journey=other, actor=self.outsider)
        foreign_request = other.requests.get()
        self.client.force_login(self.provider)
        response = self.client.post(self.action, {"action": "approve", "request_id": str(foreign_request.pk)})
        self.assertEqual(response.status_code, 404)
        self.state(JourneyStatus.PENDING_APPROVAL)
        other.refresh_from_db()
        self.assertEqual(other.status, JourneyStatus.PENDING_APPROVAL)
        foreign_request.refresh_from_db()
        self.assertEqual(foreign_request.status, RequestStatus.PENDING)
