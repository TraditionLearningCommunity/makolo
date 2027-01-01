"""F06 history is owner review events for an already authorized dossier."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import Permission, RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from organizations.models import Organization
from requirements.contracts import RequirementAssessmentState, RequirementMode
from subscriptions.eligibility_models import PlanRequirement
from subscriptions.models import PlanVersion, SubscriptionPlan
from subscriptions.review_services import review_decisions_for_subscription, review_subscription_requirement
from subscriptions.runtime_models import Subscription
from subscriptions.services import publish_plan_version
from subscriptions.transition_models import SubscriptionRequirementAssessmentEvent
from subscriptions.transition_services import (cancel_subscription_transition, evaluate_transition_readiness,
    request_subscription_transition)


class SubscriptionReviewHistoryTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="review-history-operator")
        self.holder = User.objects.create_user(username="review-history-holder")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.subscription = Subscription.objects.get(profile=self.holder)
        self.client.force_login(self.operator)
        self.url = reverse("operations:subscription-detail", args=[self.subscription.pk])

    def plan(self, code, subject="profile", count=1, other_modes=False):
        plan = SubscriptionPlan.objects.create(code=code, plan_type="addon", subject_type=subject)
        version = PlanVersion.objects.create(plan=plan, version=1, name=f"Offre de recette {code}")
        for n in range(count):
            PlanRequirement.objects.create(plan_version=version, key=f"review.{n}", title=f"Examen {code} {n}",
                mode=RequirementMode.REVIEW, phase="acquisition", failure_policy="block", position=n)
        if other_modes:
            PlanRequirement.objects.create(plan_version=version, key="payment.fixture", title="Paiement non review",
                mode=RequirementMode.PAYMENT, phase="acquisition", failure_policy="block", position=count)
            PlanRequirement.objects.create(plan_version=version, key="auto.fixture", title="Evaluation non review",
                mode=RequirementMode.AUTOMATIC, phase="acquisition", failure_policy="block", position=count+1,
                evaluator_key="profile.account_age_days", config={"operator": ">=", "value": 0})
        publish_plan_version(version)
        return version

    def transition(self, subscription, version, key):
        return request_subscription_transition(subscription=subscription, kind="addon_add",
            target_plan_version=version, requested_by=self.holder, idempotency_key=key)

    def decide(self, assessment, state=RequirementAssessmentState.SATISFIED):
        return review_subscription_requirement(actor=self.operator, assessment_id=assessment.pk, state=state,
            reason_code="synthetic.sensitive.reference", note="Note privée de recette jamais projetée")

    def test_terminal_owner_history_paginates_after_transition_closed_without_other_modes(self):
        version = self.plan("fixture.review.history", count=21, other_modes=True)
        transition = self.transition(self.subscription, version, "review-history-main")
        reviews = list(transition.assessments.filter(plan_requirement__mode=RequirementMode.REVIEW))
        for i, assessment in enumerate(reviews):
            self.decide(assessment, RequirementAssessmentState.NOT_APPLICABLE if i == 0
                        else RequirementAssessmentState.SATISFIED)
        # Synthetic immutable payment event solely to exercise mode isolation; no actual Payment is made.
        payment = transition.assessments.get(plan_requirement__mode=RequirementMode.PAYMENT)
        excluded = SubscriptionRequirementAssessmentEvent.objects.create(assessment=payment,
            previous_state=RequirementAssessmentState.PENDING, state=RequirementAssessmentState.SATISFIED,
            reason_code="payment.fixture", assessed_by=self.operator)
        cancel_subscription_transition(transition=transition, actor=self.holder, reason="Annulation de recette")
        other_holder = get_user_model().objects.create_user(username="other-review-history-holder")
        other_sub = Subscription.objects.get(profile=other_holder)
        unrelated = request_subscription_transition(subscription=other_sub, kind="addon_add",
            target_plan_version=version, requested_by=other_holder, idempotency_key="review-history-other")
        self.decide(unrelated.assessments.filter(plan_requirement__mode=RequirementMode.REVIEW).first())
        expected = set(SubscriptionRequirementAssessmentEvent.objects.filter(
            assessment__in=reviews, state__in=[RequirementAssessmentState.SATISFIED,
                RequirementAssessmentState.NOT_APPLICABLE]).values_list("pk", flat=True))
        first = self.client.get(self.url, {"transitions_page": 1})
        second = self.client.get(self.url, {"transitions_page": 1, "review_history_page": 2})
        self.assertEqual(len(first.context["review_history"]), 20)
        self.assertEqual(len(second.context["review_history"]), 1)
        self.assertCountEqual([event.pk for response in (first, second)
            for event in response.context["review_history"]], expected)
        self.assertNotIn(excluded.pk, expected)
        for response in (first, second):
            self.assertEqual(response.status_code, 200)
            self.assertIn("no-store", response["Cache-Control"])
            self.assertFalse(response.context["pending_reviews"])
            self.assertContains(response, "Historique des examens")
            self.assertContains(response, version.name)
            self.assertContains(response, self.operator.username)
            self.assertNotContains(response, "synthetic.sensitive.reference")
            self.assertNotContains(response, "Note privée de recette jamais projetée")
            self.assertNotContains(response, "Paiement non review")
            self.assertNotContains(response, "Evaluation non review")
            for event in response.context["review_history"]:
                self.assertIn("reason_code", event.get_deferred_fields())
                self.assertIn("note", event.assessment.get_deferred_fields())
        self.assertContains(first, "transitions_page=1&amp;review_history_page=2")
        self.assertEqual(transition.assessments.filter(plan_requirement__mode=RequirementMode.REVIEW,
            state__in=[RequirementAssessmentState.SATISFIED, RequirementAssessmentState.NOT_APPLICABLE]).count(), 21)
        self.assertFalse(self.subscription.items.filter(plan_version=version).exists())

    def test_decision_post_returns_to_receipt_and_space_scope(self):
        space = Organization.objects.create(name="Espace review de recette", created_by=self.holder)
        grant_space_role(profile=self.holder, space=space, role=SystemRoleCode.SPACE_OWNER)
        subscription = Subscription.objects.get(space=space)
        version = self.plan("fixture.space.review.history", subject="space")
        transition = self.transition(subscription, version, "review-history-space")
        assessment = transition.assessments.get()
        action = reverse("operations:subscription-review-decide", args=[assessment.pk])
        detail = reverse("operations:subscription-detail", args=[subscription.pk])
        payload = {"state": RequirementAssessmentState.UNSATISFIED,
                   "reason_code": "synthetic.sensitive.reference", "note": "Note privée de recette jamais projetée",
                   "confirmed":"yes", "expected_revision": self.client.get(detail).context["pending_reviews"][0].review_revision}
        self.assertRedirects(self.client.post(action, payload), detail)
        response = self.client.get(detail)
        event = response.context["review_history"][0]
        self.assertEqual(event.state, RequirementAssessmentState.UNSATISFIED)
        self.assertContains(response, "Refusé")
        self.assertContains(response, str(event.pk))
        self.assertNotContains(response, action)
        self.assertFalse(self.client.get(self.url).context["review_history"])

    def test_review_event_remains_after_expiry_and_reading_never_advances_transition(self):
        version = self.plan("fixture.review.history.expiry")
        deadline = timezone.now()+timedelta(minutes=5)
        transition = request_subscription_transition(subscription=self.subscription, kind="addon_add",
            target_plan_version=version, requested_by=self.holder, idempotency_key="review-history-expiry",
            expires_at=deadline)
        assessment = transition.assessments.get()
        self.decide(assessment)
        event = SubscriptionRequirementAssessmentEvent.objects.get(assessment=assessment,
            state=RequirementAssessmentState.SATISFIED)
        history_count = SubscriptionRequirementAssessmentEvent.objects.filter(assessment=assessment).count()
        with patch("django.utils.timezone.now", return_value=deadline+timedelta(seconds=1)):
            response = self.client.get(self.url)
            self.assertEqual([row.pk for row in response.context["review_history"]], [event.pk])
            transition.refresh_from_db()
            self.assertEqual(transition.status, "ready")
            self.assertEqual(evaluate_transition_readiness(transition=transition).status, "expired")
            response = self.client.get(self.url)
            self.assertEqual([row.pk for row in response.context["review_history"]], [event.pk])
        self.assertEqual(SubscriptionRequirementAssessmentEvent.objects.filter(assessment=assessment).count(), history_count)
        self.assertFalse(self.subscription.items.filter(plan_version=version).exists())

    def test_history_requires_both_authorities_and_is_not_a_general_review_register(self):
        version = self.plan("fixture.review.history.perms")
        transition = self.transition(self.subscription, version, "review-history-perms")
        self.decide(transition.assessments.get())
        self.assertEqual(len(self.client.get(self.url).context["review_history"]), 1)
        role = self.mandate.role
        RolePermission.objects.filter(role=role).exclude(permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW).delete()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["review_history"])
        self.assertNotContains(response, "Historique des examens")
        with self.assertRaises(PermissionDenied):
            review_decisions_for_subscription(actor=self.operator, subscription_id=self.subscription.pk)
        self.assertEqual(self.client.get(reverse("operations:subscription-reviews")).status_code, 403)
        RolePermission.objects.filter(role=role).delete()
        RolePermission.objects.create(role=role, permission=Permission.objects.get(
            code=PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE))
        self.assertEqual(self.client.get(self.url).status_code, 403)
        with self.assertRaises(PermissionDenied):
            review_decisions_for_subscription(actor=self.operator, subscription_id=self.subscription.pk)
        queue = self.client.get(reverse("operations:subscription-reviews"))
        self.assertEqual(queue.status_code, 200)
        self.assertNotContains(queue, "Historique des examens")
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(self.url).status_code, 403)
