"""Platform Subscription review handoff through the real owner service."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import can
from requirements.contracts import RequirementAssessmentState, RequirementMode
from subscriptions.contracts import (
    AcquisitionMode, CatalogVisibility, RequirementFailurePolicy, RequirementPhase,
    SubscriptionPlanType, SubscriptionSubjectType, SubscriptionTransitionKind,
    SubscriptionTransitionRequestOrigin, SubscriptionTransitionStatus,
)
from subscriptions.eligibility_models import PlanRequirement
from subscriptions.models import PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription
from subscriptions.services import publish_plan_version
from subscriptions.transition_models import SubscriptionRequirementAssessmentEvent
from subscriptions.transition_services import request_subscription_transition


class PlatformSubscriptionReviewHandoffTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.subject = user_model.objects.create_user(
            username="platform-review-subject", email="platform-review-subject@example.test",
            password="test-only",
        )
        self.reviewer = user_model.objects.create_user(
            username="platform-reviewer", email="platform-reviewer@example.test",
            password="test-only",
        )
        self.mandate = grant_platform_role(
            profile=self.reviewer, role=SystemRoleCode.PLATFORM_ADMIN,
            granted_by=self.reviewer,
        )
        self.subscription = Subscription.objects.get(profile=self.subject)
        plan = SubscriptionPlan.objects.create(
            code="platform.test.review", plan_type=SubscriptionPlanType.ADDON,
            subject_type=SubscriptionSubjectType.PROFILE,
        )
        version = PlanVersion.objects.create(
            plan=plan, version=1, name="Synthetic review",
            catalog_visibility=CatalogVisibility.PUBLIC,
            acquisition_mode=AcquisitionMode.SELF_SERVICE,
        )
        PlanRequirement.objects.create(
            plan_version=version, key="review.required", title="Synthetic review requirement",
            phase=RequirementPhase.ACQUISITION, mode=RequirementMode.REVIEW,
            is_mandatory=True, failure_policy=RequirementFailurePolicy.BLOCK,
        )
        publish_plan_version(version)
        self.transition = request_subscription_transition(
            subscription=self.subscription, kind=SubscriptionTransitionKind.ADDON_ADD,
            target_plan_version=version, requested_by=self.subject,
            request_origin=SubscriptionTransitionRequestOrigin.SELF_SERVICE,
            idempotency_key="platform-review-handoff",
        )
        self.assessment = self.transition.assessments.get()
        self.assertEqual(self.assessment.state, RequirementAssessmentState.PENDING)
        self.assertEqual(self.transition.status, SubscriptionTransitionStatus.IN_PROGRESS)
        self.queue_url = reverse("operations:subscription-reviews")
        self.detail_url = reverse("operations:subscription-detail", args=[self.subscription.pk])
        self.decision_url = reverse("operations:subscription-review-decide", args=[self.assessment.pk])
        self.payload = {
            "state": RequirementAssessmentState.SATISFIED,
            "reason_code": "subscription.review.test_decision",
            "note": "Synthetic review accepted",
        }

    def assert_review_recorded(self):
        self.assessment.refresh_from_db()
        self.transition.refresh_from_db()
        self.assertEqual(self.assessment.state, RequirementAssessmentState.SATISFIED)
        self.assertEqual(self.assessment.assessed_by_id, self.reviewer.pk)
        self.assertEqual(self.transition.status, SubscriptionTransitionStatus.READY)
        self.assertEqual(SubscriptionRequirementAssessmentEvent.objects.filter(
            assessment=self.assessment, state=RequirementAssessmentState.SATISFIED,
            assessed_by=self.reviewer, reason_code=self.payload["reason_code"],
        ).count(), 1)

    def test_review_only_returns_to_authorized_queue_and_keeps_owner_history(self):
        # Synthetic least-privilege bundle only in the rolled-back test database.
        # No new role or production permissions are introduced.
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE,
        ).delete()
        self.assertTrue(can(self.reviewer, PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE))
        self.assertFalse(can(self.reviewer, PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW))
        self.assertFalse(can(self.reviewer, PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE))
        self.client.force_login(self.reviewer)
        self.assertNotContains(self.client.get(self.queue_url), self.detail_url)
        self.assertEqual(self.client.get(self.detail_url).status_code, 403)
        review = self.client.get(self.queue_url).context["page_obj"][0]
        self.payload.update(confirmed="yes", expected_revision=review.review_revision)
        response = self.client.post(self.decision_url, self.payload)
        self.assertRedirects(response, self.queue_url)
        self.assert_review_recorded()
        # Replay cannot replace the terminal owner decision.
        self.assertRedirects(self.client.post(self.decision_url, self.payload), self.queue_url)
        self.assert_review_recorded()

    def test_support_reviewer_continues_to_the_actual_owner_subscription(self):
        self.assertTrue(can(self.reviewer, PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW))
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.get(self.queue_url), self.detail_url)
        review = self.client.get(self.queue_url).context["page_obj"][0]
        self.payload.update(confirmed="yes", expected_revision=review.review_revision)
        response = self.client.post(self.decision_url, self.payload)
        self.assertRedirects(response, self.detail_url)
        self.assert_review_recorded()

    def test_subject_alone_cannot_decide_review(self):
        self.client.force_login(self.subject)
        self.assertEqual(self.client.post(self.decision_url, self.payload).status_code, 403)
        self.assessment.refresh_from_db()
        self.assertEqual(self.assessment.state, RequirementAssessmentState.PENDING)
        self.assertFalse(SubscriptionRequirementAssessmentEvent.objects.filter(
            assessment=self.assessment, state=RequirementAssessmentState.SATISFIED,
        ).exists())
