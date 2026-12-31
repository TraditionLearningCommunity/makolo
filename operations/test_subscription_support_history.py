"""F06: bounded independent continuations over the real owner support records."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from requirements.contracts import RequirementMode
from subscriptions.billing_models import BillingPeriodUnit, PlanVersionBillingTerms, SubscriptionBillingObligation
from subscriptions.billing_services import create_subscription_billing_obligation
from subscriptions.contracts import RequirementFailurePolicy, RequirementPhase, SubscriptionTransitionKind
from subscriptions.eligibility_models import PlanRequirement
from subscriptions.models import FeatureDefinition, PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription
from subscriptions.security_services import create_entitlement_grant_for_actor
from subscriptions.services import publish_plan_version
from subscriptions.transition_services import cancel_subscription_transition, request_subscription_transition


class SubscriptionSupportHistoryTests(TestCase):
    def setUp(self):
        model = get_user_model()
        self.holder = model.objects.create_user(username="f06-history-holder")
        self.operator = model.objects.create_user(username="f06-history-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.sub = Subscription.objects.get(profile=self.holder)
        self.url = reverse("operations:subscription-detail", args=[self.sub.pk])

    def plan(self, code, reviews=0, paid=False):
        plan = SubscriptionPlan.objects.create(code=code, subject_type="profile", plan_type="addon")
        version = PlanVersion.objects.create(plan=plan, version=1, name=code)
        terms = None
        if paid:
            terms = PlanVersionBillingTerms.objects.create(
                plan_version=version, amount=Decimal("5.00"), currency="usd",
                billing_period_unit=BillingPeriodUnit.MONTH, billing_period_count=1,
            )
        for index in range(reviews):
            PlanRequirement.objects.create(
                plan_version=version, key=f"review.{index}", title=f"Examen {index}", position=index,
                phase=RequirementPhase.ACQUISITION, mode=RequirementMode.REVIEW,
                failure_policy=RequirementFailurePolicy.BLOCK,
            )
        publish_plan_version(version)
        return version, terms

    def request(self, version, key):
        return request_subscription_transition(
            subscription=self.sub, kind=SubscriptionTransitionKind.ADDON_ADD,
            target_plan_version=version, requested_by=self.holder, idempotency_key=key,
        )

    def test_all_historical_records_are_reachable_without_page_collisions(self):
        free, _ = self.plan("f06.history.free")
        _, terms = self.plan("f06.history.billing", paid=True)
        feature = FeatureDefinition.objects.get(code="activities.create")
        transitions, bills, grants = set(), set(), set()
        for index in range(21):
            transition = self.request(free, f"transition-{index}")
            cancel_subscription_transition(transition=transition, actor=self.holder, reason="Fixture")
            transitions.add(transition.pk)
            bill = create_subscription_billing_obligation(
                subscription=self.sub, billing_terms=terms, billing_key=f"bill-{index}", actor=self.holder,
            )
            bills.add(SubscriptionBillingObligation.objects.get(obligation=bill).pk)
            grant = create_entitlement_grant_for_actor(
                actor=self.operator, feature=feature, value=True, profile=self.holder,
                reason=f"Fixture {index}", valid_from=timezone.now() + timedelta(days=1),
            )
            grants.add(grant.pk)
        initial = self.client.get(self.url)
        self.assertEqual(initial.status_code, 200)
        second = self.client.get(self.url, {"transitions_page": 2, "billing_page": 2, "grants_page": 2})
        for key, expected in (("transitions", transitions), ("billing_links", bills), ("grants", grants)):
            self.assertEqual(len(initial.context[key]), 20)
            first_ids = {row.pk for row in initial.context[key]}
            second_ids = {row.pk for row in second.context[key]}
            self.assertEqual(len(second_ids), 1)
            self.assertFalse(first_ids & second_ids)
            self.assertEqual(first_ids | second_ids, expected)
        self.assertContains(second, 'billing_page=2')
        self.assertContains(second, 'grants_page=2')
        self.assertContains(second, "Non retiré")
        self.assertIn("no-store", second["Cache-Control"])

    def test_pending_reviews_only_for_open_transitions_and_permission_scope(self):
        version, _ = self.plan("f06.history.review", reviews=21)
        closed = self.request(version, "closed-review")
        cancel_subscription_transition(transition=closed, actor=self.holder, reason="Fixture")
        current = self.request(version, "current-review")
        first = self.client.get(self.url)
        second = self.client.get(self.url, {"reviews_page": 2})
        ids = {row.pk for row in first.context["pending_reviews"]} | {row.pk for row in second.context["pending_reviews"]}
        self.assertEqual(ids, set(current.assessments.values_list("pk", flat=True)))
        self.assertEqual(len(first.context["pending_reviews"]), 20)
        self.assertEqual(len(second.context["pending_reviews"]), 1)
        queue = self.client.get(reverse("operations:subscription-reviews"))
        self.assertEqual({row.pk for row in queue.context["page_obj"]}, ids)
        self.assertTrue(closed.assessments.exists())
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW,
        ).delete()
        support = self.client.get(self.url)
        self.assertEqual(support.status_code, 200)
        self.assertFalse(support.context["pending_reviews"])
        self.assertFalse(support.context["grants"])
        self.assertEqual(self.client.get(reverse("operations:subscription-reviews")).status_code, 403)
