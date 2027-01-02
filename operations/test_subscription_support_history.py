"""F06: bounded independent continuations over the real owner support records."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from requirements.contracts import RequirementMode
from payments.models import Payment, PaymentObligationStatus
from payments.obligation_services import satisfy_payment_obligation
from payments.obligation_transitions import cancel_payment_obligation, waive_payment_obligation
from subscriptions.billing_models import BillingPeriodUnit, PlanVersionBillingTerms, SubscriptionBillingObligation
from subscriptions.billing_services import create_subscription_billing_obligation, ensure_transition_billing_obligation
from subscriptions.contracts import RequirementFailurePolicy, RequirementPhase, SubscriptionTransitionKind, SubscriptionTransitionStatus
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


    def test_billing_focus_follows_owner_relation_across_pages_without_inference(self):
        version, terms = self.plan("f06.focus.paid", paid=True)
        transitions = []
        links = []
        for index in range(21):
            # Settled self-service requests automatically activate their own plan.
            # A separate published offer for the first two avoids asking again
            # for an add-on already acquired; pending requests reuse the third.
            selected_version = self.plan(f"f06.focus.paid.{index}", paid=True)[0] if index < 2 else version
            transition = self.request(selected_version, f"focus-transition-{index}")
            obligation = ensure_transition_billing_obligation(transition=transition, actor=self.holder)
            link = SubscriptionBillingObligation.objects.get(obligation=obligation)
            self.assertEqual(link.transition_id, transition.pk)
            if index == 0:
                satisfy_payment_obligation(obligation=obligation, source="synthetic fixture")
            elif index == 1:
                waive_payment_obligation(obligation=obligation, actor=self.operator)
            if index < 2:
                transition.refresh_from_db()
                self.assertEqual(transition.status, SubscriptionTransitionStatus.COMPLETED)
            else:
                cancel_payment_obligation(obligation=obligation, actor=self.operator)
                cancel_subscription_transition(transition=transition, actor=self.holder, reason="Fixture")
            transitions.append(transition)
            links.append(link)
        isolated = create_subscription_billing_obligation(subscription=self.sub, billing_terms=terms,
            billing_key="separate-billing", actor=self.holder)
        isolated_link = SubscriptionBillingObligation.objects.get(obligation=isolated)
        self.assertIsNone(isolated_link.transition_id)
        self.assertEqual(Payment.objects.count(), 0)
        # The oldest of 21 transitions is on the second page; focus ignores
        # the independent billing and transition page indices.
        normal = self.client.get(self.url, {"transitions_page": 2, "billing_page": 2})
        self.assertContains(normal, f"transition_focus={transitions[0].pk}")
        self.assertContains(normal, "Examiner la demande rattachée")
        with CaptureQueriesContext(connection) as queries:
            focused = self.client.get(self.url, {"transition_focus": transitions[0].pk,
                "transitions_page": 2, "billing_page": 2})
        sql = " ".join(query["sql"] for query in queries.captured_queries)
        self.assertNotIn('"payments_payment"', sql)
        self.assertNotIn('"payments_paymentevidence"', sql)
        self.assertEqual([row.pk for row in focused.context["transitions"]], [transitions[0].pk])
        self.assertEqual([row.pk for row in focused.context["billing_links"]], [links[0].pk])
        self.assertContains(focused, "satisfaction enregistrée le")
        self.assertContains(focused, "ne constitue pas une preuve de transaction")
        self.assertEqual(focused.context["billing_links"][0].obligation.status, PaymentObligationStatus.SATISFIED)
        self.assertContains(focused, "Voir toutes les demandes et obligations")
        self.assertContains(focused, 'href="?transitions_page=1&amp;billing_page=1#subscription-transitions-title"')
        self.assertNotContains(focused, str(links[1].pk))
        waived = self.client.get(self.url, {"transition_focus": transitions[1].pk})
        self.assertEqual([row.pk for row in waived.context["billing_links"]], [links[1].pk])
        self.assertEqual(waived.context["billing_links"][0].obligation.status, PaymentObligationStatus.WAIVED)
        self.assertNotContains(waived, "satisfaction enregistrée le")
        self.assertContains(waived, "Dispensée")
        with CaptureQueriesContext(connection) as normal_queries:
            first = self.client.get(self.url)
        billing_sql = [row["sql"] for row in normal_queries.captured_queries
            if 'FROM "subscriptions_subscriptionbillingobligation"' in row["sql"]]
        self.assertEqual(len(billing_sql), 2)  # count + bounded page, not one per row
        self.assertContains(first, "Aucune transition rattachée.")
        self.assertIn(isolated_link.pk, [row.pk for row in first.context["billing_links"]])
        free, _ = self.plan("f06.focus.free")
        free_transition = self.request(free, "unbilled-transition")
        free_focus = self.client.get(self.url, {"transition_focus": free_transition.pk})
        self.assertEqual(list(free_focus.context["billing_links"]), [])
        self.assertContains(free_focus, "Aucune obligation de facturation rattachée à cette demande.")
        self.assertIn("no-store", focused["Cache-Control"])
        self.assertEqual(Payment.objects.count(), 0)

    def test_billing_focus_remains_within_exact_support_dossier(self):
        version, _ = self.plan("f06.focus.scope", paid=True)
        target = self.request(version, "own-transition")
        ensure_transition_billing_obligation(transition=target, actor=self.holder)
        foreign_holder = get_user_model().objects.create_user(username="f06-focus-other")
        foreign = Subscription.objects.get(profile=foreign_holder)
        foreign_transition = request_subscription_transition(subscription=foreign, kind=SubscriptionTransitionKind.ADDON_ADD,
            target_plan_version=version, requested_by=foreign_holder, idempotency_key="foreign-transition")
        ensure_transition_billing_obligation(transition=foreign_transition, actor=foreign_holder)
        self.assertEqual(self.client.get(self.url, {"transition_focus": foreign_transition.pk}).status_code, 404)
        self.assertEqual(self.client.get(self.url, {"transition_focus": "not-a-uuid"}).status_code, 404)
        self.assertEqual(self.client.get(self.url, {"transition_focus": ""}).status_code, 404)
        RolePermission.objects.filter(role=self.mandate.role).exclude(permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW).delete()
        support = self.client.get(self.url, {"transition_focus": target.pk})
        self.assertEqual(support.status_code, 200)
        self.assertEqual([row.pk for row in support.context["transitions"]], [target.pk])
        self.assertFalse(support.context["can_manage"])
        self.assertEqual([row.transition_id for row in support.context["billing_links"]], [target.pk])
        self.client.force_login(self.holder)
        self.assertEqual(self.client.get(self.url, {"transition_focus": target.pk}).status_code, 403)
