"""The owner deadline governs human review, rather than the last stored status."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.core.exceptions import ValidationError

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from requirements.contracts import RequirementAssessmentState
from subscriptions.eligibility_models import PlanRequirement
from subscriptions.models import PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription
from subscriptions.services import publish_plan_version
from subscriptions.transition_models import SubscriptionRequirementAssessmentEvent
from subscriptions.transition_services import request_subscription_transition, evaluate_transition_readiness
from subscriptions.review_services import review_subscription_requirement


class SubscriptionReviewDeadlineTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.holder = User.objects.create_user(username="deadline-holder")
        self.operator = User.objects.create_user(username="deadline-review-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.subscription = Subscription.objects.get(profile=self.holder)
        plan = SubscriptionPlan.objects.create(code="fixture.deadline.review", subject_type="profile", plan_type="addon")
        version = PlanVersion.objects.create(plan=plan, version=1, name="Offre de recette")
        PlanRequirement.objects.create(plan_version=version, key="review.fixture", title="Review de recette",
                                       mode="review", phase="acquisition", failure_policy="block")
        publish_plan_version(version)
        self.deadline = timezone.now()+timedelta(minutes=5)
        self.transition = request_subscription_transition(subscription=self.subscription, kind="addon_add",
            target_plan_version=version, requested_by=self.holder, idempotency_key="review-deadline",
            expires_at=self.deadline)
        self.assessment = self.transition.assessments.get()
        self.client.force_login(self.operator)
        self.queue = reverse("operations:subscription-reviews")
        self.detail = reverse("operations:subscription-detail", args=[self.subscription.pk])
        self.hub = reverse("platform_web:subscriptions")
        self.action = reverse("operations:subscription-review-decide", args=[self.assessment.pk])
        self.payload = {"state": RequirementAssessmentState.SATISFIED, "reason_code": "subscription.review.fixture",
                        "note": "Examen de recette", "confirmed": "yes",
                        "expected_revision": self.client.get(self.queue).context["page_obj"][0].review_revision}

    def test_deadline_equality_closes_review_without_mutating_read_or_history(self):
        history = SubscriptionRequirementAssessmentEvent.objects.filter(assessment=self.assessment).count()
        with patch("django.utils.timezone.now", return_value=self.deadline-timedelta(microseconds=1)):
            self.assertContains(self.client.get(self.queue), self.action)
            self.assertContains(self.client.get(self.detail), self.action)
            self.assertIn(self.assessment.pk, [row.pk for row in self.client.get(self.hub).context["subscription_reviews"]])
        with patch("django.utils.timezone.now", return_value=self.deadline):
            self.assertNotContains(self.client.get(self.queue), self.action)
            self.assertNotContains(self.client.get(self.detail), self.action)
            self.assertNotIn(self.assessment.pk, [row.pk for row in self.client.get(self.hub).context["subscription_reviews"]])
            self.transition.refresh_from_db()
            self.assertEqual(self.transition.status, "in_progress")
            self.client.post(self.action, self.payload)
            self.assessment.refresh_from_db()
            self.assertEqual(self.assessment.state, RequirementAssessmentState.PENDING)
            self.assertEqual(SubscriptionRequirementAssessmentEvent.objects.filter(assessment=self.assessment).count(), history)
            self.assertFalse(self.subscription.items.filter(plan_version=self.transition.target_plan_version).exists())
            reevaluated = evaluate_transition_readiness(transition=self.transition)
            self.assertEqual(reevaluated.status, "expired")
        self.assertNotContains(self.client.get(self.queue), self.action)
        self.assertEqual(SubscriptionRequirementAssessmentEvent.objects.filter(assessment=self.assessment).count(), history)

    def test_expired_post_cannot_record_human_decision(self):
        history = SubscriptionRequirementAssessmentEvent.objects.filter(assessment=self.assessment).count()
        with patch("django.utils.timezone.now", return_value=self.deadline):
            self.client.post(self.action, self.payload)
        self.assessment.refresh_from_db()
        self.transition.refresh_from_db()
        self.assertEqual(self.assessment.state, RequirementAssessmentState.PENDING)
        self.assertEqual(self.transition.status, "in_progress")
        self.assertEqual(SubscriptionRequirementAssessmentEvent.objects.filter(assessment=self.assessment).count(), history)

    def test_review_before_deadline_is_preserved_through_later_expiry(self):
        with patch("django.utils.timezone.now", return_value=self.deadline-timedelta(seconds=1)):
            self.assertRedirects(self.client.post(self.action, self.payload), self.detail)
        self.assessment.refresh_from_db()
        self.transition.refresh_from_db()
        self.assertEqual(self.assessment.state, RequirementAssessmentState.SATISFIED)
        self.assertEqual(self.transition.status, "ready")
        history = SubscriptionRequirementAssessmentEvent.objects.filter(assessment=self.assessment).count()
        with patch("django.utils.timezone.now", return_value=self.deadline+timedelta(seconds=1)):
            with self.assertRaises(ValidationError):
                review_subscription_requirement(actor=self.operator, assessment_id=self.assessment.pk, **{k: v for k, v in self.payload.items() if k != "confirmed"})
            self.assertEqual(evaluate_transition_readiness(transition=self.transition).status, "expired")
        self.assessment.refresh_from_db()
        self.assertEqual(self.assessment.state, RequirementAssessmentState.SATISFIED)
        self.assertEqual(SubscriptionRequirementAssessmentEvent.objects.filter(assessment=self.assessment).count(), history)

    def test_revoked_operator_cannot_review_even_before_expiry(self):
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.post(self.action, self.payload).status_code, 403)
        self.assertEqual(self.client.get(self.queue).status_code, 403)
        self.assessment.refresh_from_db()
        self.assertEqual(self.assessment.state, RequirementAssessmentState.PENDING)
