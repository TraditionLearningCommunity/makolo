"""Support observes actual owner ongoing evaluations, not hidden reasons or a new decision."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from domain_events.models import DomainEventOutbox
from subscriptions.eligibility_models import PlanRequirement
from subscriptions.models import FeatureDefinition, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.entitlements import resolve_entitlement
from subscriptions.ongoing_models import SubscriptionOngoingRequirementState
from subscriptions.ongoing_selectors import operator_ongoing_observation
from subscriptions.ongoing_services import evaluate_subscription_ongoing_requirements
from subscriptions.runtime_models import Subscription
from subscriptions.runtime_services import add_subscription_item, end_subscription_item
from subscriptions.services import publish_plan_version


class SubscriptionOngoingObservationTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.holder = users.objects.create_user(username="ongoing-observation-holder")
        self.operator = users.objects.create_user(username="ongoing-observation-operator")
        self.other = users.objects.create_user(username="ongoing-observation-other", is_staff=True)
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.subscription = Subscription.objects.get(profile=self.holder)
        self.url = reverse("operations:subscription-detail", args=[self.subscription.pk])
        self.client.force_login(self.operator)

    def version(self, code):
        plan = SubscriptionPlan.objects.create(code=code, subject_type="profile", plan_type="addon")
        return PlanVersion.objects.create(plan=plan, version=1, name=code)

    def requirement(self, version, key, title, *, disclosure="visible", policy="warn", days=1, phase="ongoing"):
        return PlanRequirement.objects.create(
            plan_version=version, key=key, title=title, description="synthetic-private-description",
            phase=phase, mode="automatic", evaluator_key="profile.account_age_days",
            config={"operator": ">=", "value": days}, is_mandatory=True, failure_policy=policy,
            grace_period_days=1 if policy == "grace" else None, disclosure=disclosure,
            position=version.requirements.filter(phase=phase).count(),
        )

    def observe(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        return response

    def test_owner_cycle_disclosure_and_no_read_mutations(self):
        version = self.version("ongoing-observed")
        visible = self.requirement(version, "visible.age", "Condition visible de maintien", policy="grace")
        generic = self.requirement(version, "generic.age", "synthetic-private-generic-title", disclosure="generic")
        hidden = self.requirement(version, "internal.age", "synthetic-private-internal-title", disclosure="internal")
        feature = FeatureDefinition.objects.get(code="activities.create")
        PlanEntitlement.objects.create(plan_version=version, feature=feature, value=True)
        publish_plan_version(version)
        version.refresh_from_db()
        item = add_subscription_item(subscription=self.subscription, plan_version=version)
        fresh = self.observe()
        self.assertEqual(fresh.context["ongoing_page"].paginator.count, 2)
        self.assertContains(fresh, "Non évaluée", count=2)
        self.assertFalse(SubscriptionOngoingRequirementState.objects.filter(subscription=self.subscription).exists())
        now = timezone.now()
        summary = evaluate_subscription_ongoing_requirements(self.subscription.pk, now=now)
        self.assertEqual(summary.status, "grace")
        self.assertEqual(summary.evaluated_requirements, 3)
        states = list(SubscriptionOngoingRequirementState.objects.filter(subscription=self.subscription).values())
        events_before = DomainEventOutbox.objects.count()
        grace = self.observe()
        self.assertContains(grace, "Délai de grâce enregistré")
        self.assertContains(grace, "Non satisfaite", count=2)
        self.assertContains(grace, "Condition visible de maintien")
        self.assertContains(grace, "Condition requise")
        for secret in (generic.title, hidden.title, hidden.key, generic.key, "synthetic-private-description",
                       "profile.account_age_days", str(hidden.pk)):
            self.assertNotContains(grace, secret)
            self.assertNotIn(secret, repr(grace.context["ongoing_page"].object_list))
        self.assertEqual(list(SubscriptionOngoingRequirementState.objects.filter(subscription=self.subscription).values()), states)
        self.assertEqual(DomainEventOutbox.objects.count(), events_before)
        self.assertEqual(self.client.post(self.url, {"action": "reevaluate"}).status_code, 405)
        self.assertEqual(DomainEventOutbox.objects.count(), events_before)
        # Genuine owner evaluation of the same requirement after the prior
        # deadline, followed by the holder fact changing.
        suspended = evaluate_subscription_ongoing_requirements(self.subscription.pk, now=now + timedelta(days=2))
        self.assertEqual(suspended.status, "suspended")
        self.assertFalse(resolve_entitlement(self.holder, feature.code).allowed)
        self.assertContains(self.observe(), "Non satisfaite", count=2)
        self.holder.created_at = timezone.now() - timedelta(days=3)
        self.holder.save(update_fields=["created_at"])
        recovered = evaluate_subscription_ongoing_requirements(self.subscription.pk, now=now + timedelta(days=3))
        self.assertEqual(recovered.status, "active")
        self.assertTrue(resolve_entitlement(self.holder, feature.code).allowed)
        self.assertContains(self.observe(), "Satisfaite", count=2)
        end_subscription_item(item=item, reason="Fin de recette")
        empty = self.observe()
        self.assertEqual(empty.context["ongoing_page"].paginator.count, 0)
        self.assertContains(empty, "Cela ne confirme pas que toutes les conditions sont satisfaites")
        self.assertEqual(SubscriptionOngoingRequirementState.objects.filter(subscription=self.subscription).count(), 3)

    def test_population_pagination_and_prior_attachment_observation(self):
        version = self.version("ongoing-pages")
        for index in range(21):
            self.requirement(version, f"visible.{index}", f"Condition {index:02}")
        self.requirement(version, "hidden", "synthetic-hidden-title", disclosure="internal")
        self.requirement(version, "not.ongoing", "Acquisition uniquement", phase="acquisition", policy="deny")
        publish_plan_version(version)
        version.refresh_from_db()
        item = add_subscription_item(subscription=self.subscription, plan_version=version)
        at = timezone.now()
        evaluate_subscription_ongoing_requirements(self.subscription.pk, now=at)
        before = operator_ongoing_observation(actor=self.operator, subscription_id=self.subscription.pk, at=at)
        self.assertEqual(before["ongoing_page"].paginator.count, 21)
        self.assertEqual(len(before["ongoing_page"]), 20)
        second = self.client.get(self.url, {"ongoing_page": 2})
        self.assertEqual(len(second.context["ongoing_page"]), 1)
        self.assertNotContains(second, "synthetic-hidden-title")
        self.assertNotContains(second, "Acquisition uniquement")
        with CaptureQueriesContext(connection) as queries:
            operator_ongoing_observation(actor=self.operator, subscription_id=self.subscription.pk)
        ongoing_queries = [row["sql"] for row in queries.captured_queries if "subscriptions_planrequirement" in row["sql"]]
        self.assertEqual(len(ongoing_queries), 2)
        for sql in ongoing_queries:
            for private in ("reason_code", "evaluator_key", '"config"'):
                self.assertNotIn(private, sql)
        end_subscription_item(item=item, ended_at=at+timedelta(seconds=1), reason="Fin précédente")
        add_subscription_item(subscription=self.subscription, plan_version=version, starts_at=at+timedelta(seconds=2))
        resumed = operator_ongoing_observation(actor=self.operator, subscription_id=self.subscription.pk,
                                             at=at+timedelta(seconds=3))["ongoing_page"]
        self.assertTrue(all(row["state_label"] == "Observation antérieure au rattachement actuel" for row in resumed))

    def test_support_read_authority_only_and_revocation(self):
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW).delete()
        self.assertEqual(self.observe().status_code, 200)
        self.client.force_login(self.holder)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        with self.assertRaises(PermissionDenied):
            operator_ongoing_observation(actor=self.holder, subscription_id=self.subscription.pk)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        revoke_mandate(mandate=self.mandate)
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(self.url).status_code, 403)
