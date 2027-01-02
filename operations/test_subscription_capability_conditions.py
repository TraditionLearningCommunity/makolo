"""F04/F06: a configured use condition, disclosed only as the owner allows."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from authorization.platform_services import grant_platform_role
from organizations.models import Organization, OrganizationRole, TeamMembership, TeamMembershipStatus
from organizations.services import add_or_update_member
from requirements.contracts import RequirementMode
from subscriptions import eligibility
from subscriptions.contracts import (
    RequirementDisclosure, RequirementFailurePolicy, RequirementPhase, SubscriptionTransitionStatus,
)
from subscriptions.eligibility_models import EntitlementRequirement, PlanRequirement
from subscriptions.entitlements import resolve_effective_entitlements, resolve_entitlement
from subscriptions.models import FeatureDefinition, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.ongoing_services import evaluate_subscription_ongoing_requirements
from subscriptions.runtime_models import Subscription
from subscriptions.transition_models import SubscriptionTransition


class CapabilityConditionJourneyTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="capability-operator")
        grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.owner = User.objects.create_user(username="capability-space-owner")
        self.member = User.objects.create_user(username="capability-member")
        self.space = Organization.objects.create(name="Fixture capability Space", created_by=self.owner)
        grant_space_role(profile=self.owner, space=self.space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        self.client.force_login(self.operator)
        self.holder = Client()
        self.holder.force_login(self.owner)
        self.outsider = Client()
        self.outsider.force_login(self.member)
        self.home = reverse("organizations:console-subscription", args=[self.space.slug])
        self.initial_members = TeamMembership.objects.filter(
            team__organization=self.space, team__is_active=True, status=TeamMembershipStatus.ACTIVE,
        ).values("user_id").distinct().count()

    def draft(self, code, values):
        plan = SubscriptionPlan.objects.create(code=code, subject_type="space", plan_type="addon")
        version = PlanVersion.objects.create(plan=plan, version=1, name=code, catalog_visibility="public", acquisition_mode="self_service")
        entitlements = {
            feature: PlanEntitlement.objects.create(
                plan_version=version, feature=FeatureDefinition.objects.get(code=feature), value=value,
            ) for feature, value in values.items()
        }
        return version, entitlements

    def configure(self, version, entitlement, *, key, title, detail, disclosure, threshold):
        route = reverse("operations:subscription-entitlement-requirement-create", args=[version.pk, entitlement.pk])
        payload = {
            "key": key, "title": title, "description": detail, "disclosure": disclosure,
            "mode": RequirementMode.AUTOMATIC, "evaluator_key": "space.member_count",
            "operator": ">=", "threshold": threshold, "mandatory": "on", "position": 0,
            "expected_revision": self.client.get(reverse("operations:subscription-version", args=[version.pk])).context["publication_revision"],
            "reason": "Condition synthétique",
        }
        self.assertEqual(self.holder.post(route, payload).status_code, 403)
        self.assertEqual(self.client.post(route, payload).status_code, 302)
        requirement = EntitlementRequirement.objects.get(plan_entitlement=entitlement)
        self.assertEqual(requirement.disclosure, disclosure)
        self.assertTrue(requirement.is_mandatory)

    def publish_and_acquire(self, version, key):
        detail = self.client.get(reverse("operations:subscription-version", args=[version.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(self.client.post(reverse("operations:subscription-version-publish", args=[version.pk]), {
            "reason": "Qualification synthétique", "confirmed": "yes",
            "expected_revision": detail.context["publication_revision"],
        }).status_code, 302)
        version.refresh_from_db()
        self.assertEqual(version.status, "published")
        page = self.holder.get(self.home)
        offer = next(row for row in page.context["product"].catalog if row["plan_version_id"] == str(version.pk))
        self.assertTrue(offer["can_request"])  # Feature condition is not an acquisition condition.
        change = reverse("organizations:console-subscription-change", args=[self.space.slug, version.pk])
        self.holder.post(change, {"idempotency_key": key})
        subscription = Subscription.objects.get(space=self.space)
        transition = SubscriptionTransition.objects.get(subscription=subscription, idempotency_key=key)
        if transition.status == SubscriptionTransitionStatus.READY:
            self.holder.post(reverse("organizations:console-subscription-transition-complete", args=[self.space.slug, transition.pk]))
        transition.refresh_from_db()
        self.assertEqual(transition.status, SubscriptionTransitionStatus.COMPLETED)
        self.assertTrue(subscription.items.filter(plan_version=version, status="active").exists())
        return subscription

    @staticmethod
    def capability(response, code):
        return next(row for row in response.context["product"].capabilities if row["code"] == code)

    def test_publication_acquisition_block_owner_membership_unlock_quota_and_suspension(self):
        quota = self.initial_members + 1
        version, entries = self.draft("fixture.capability.visible", {"custom_roles": True, "team.members": quota})
        self.configure(version, entries["custom_roles"], key="fixture.visible.threshold",
            title="Ajouter un membre à votre équipe", detail="Un membre actif supplémentaire est nécessaire.",
            disclosure=RequirementDisclosure.VISIBLE, threshold=quota)
        subscription = self.publish_and_acquire(version, "capability-visible")
        blocked = resolve_entitlement(self.space, "custom_roles")
        self.assertTrue(blocked.effective_value)
        self.assertFalse(blocked.allowed)
        self.assertEqual(blocked.reason_code, "requirement_unsatisfied")
        page = self.holder.get(self.home)
        row = self.capability(page, "custom_roles")
        self.assertEqual(row["availability_label"], "Condition à remplir")
        self.assertContains(page, "Ajouter un membre à votre équipe")
        self.assertContains(page, "Un membre actif supplémentaire est nécessaire.")
        self.assertNotContains(page, "fixture.visible.threshold")
        self.assertNotContains(page, "space.member_count")
        self.assertContains(page, f'max="{quota}"')
        support = reverse("operations:subscription-detail", args=[subscription.pk])
        self.assertContains(self.client.get(support), "Ajouter un membre à votre équipe")
        self.assertEqual(self.holder.get(support).status_code, 403)
        forbidden = self.outsider.get(self.home)
        self.assertIn(forbidden.status_code, {403, 404})
        membership = add_or_update_member(organization=self.space, actor=self.owner, user=self.member, role=OrganizationRole.EVENT_MANAGER)
        self.assertEqual(membership.status, TeamMembershipStatus.ACTIVE)
        unlocked = resolve_entitlement(self.space, "custom_roles")
        self.assertTrue(unlocked.allowed)
        self.assertEqual(unlocked.effective_value, blocked.effective_value)
        page = self.holder.get(self.home)
        self.assertEqual(self.capability(page, "custom_roles")["availability_label"], "Disponible")
        self.assertNotContains(page, "Ajouter un membre à votre équipe")
        self.assertEqual(self.capability(page, "team.members")["availability_label"], "Limite atteinte")

        # Separate owner ongoing condition triggers actual Subscription suspension.
        suspension, _ = self.draft("fixture.capability.suspension", {"activities.create": True})
        PlanRequirement.objects.create(
            plan_version=suspension, key="fixture.suspension", title="Fixture ongoing",
            phase=RequirementPhase.ONGOING, mode=RequirementMode.AUTOMATIC,
            evaluator_key="space.member_count", config={"operator": ">=", "value": quota + 100},
            failure_policy=RequirementFailurePolicy.SUSPEND, is_mandatory=True,
        )
        self.publish_and_acquire(suspension, "capability-suspension")
        evaluate_subscription_ongoing_requirements(subscription)
        page = self.holder.get(self.home)
        self.assertEqual(self.capability(page, "custom_roles")["availability_label"], "Suspendue")
        self.assertFalse(self.capability(page, "custom_roles")["allowed"])
        self.assertTrue(self.capability(page, "custom_roles")["value"])
        self.assertIsNone(self.capability(page, "custom_roles")["condition_label"])

    def test_generic_internal_disclosure_and_single_owner_evaluation(self):
        version, entries = self.draft("fixture.capability.disclosure", {"custom_roles": True, "activities.create": True})
        for code, disclosure in (("custom_roles", RequirementDisclosure.GENERIC), ("activities.create", RequirementDisclosure.INTERNAL)):
            self.configure(version, entries[code], key=f"fixture.private.{disclosure}",
                title=f"Secret title {disclosure}", detail=f"Secret detail {disclosure}",
                disclosure=disclosure, threshold=self.initial_members + 100)
        subscription = self.publish_and_acquire(version, "capability-disclosure")
        with patch("subscriptions.eligibility._evaluate_requirement", wraps=eligibility._evaluate_requirement) as evaluate:
            values = resolve_effective_entitlements(self.space)
        self.assertEqual(evaluate.call_count, 2)
        for code in ("custom_roles", "activities.create"):
            self.assertTrue(values[code].effective_value)
            self.assertFalse(values[code].allowed)
        page = self.holder.get(self.home)
        generic = self.capability(page, "custom_roles")
        internal = self.capability(page, "activities.create")
        self.assertEqual(generic["condition_label"], "Condition requise")
        self.assertIsNone(generic["condition_detail"])
        self.assertEqual(internal["availability_label"], "Indisponible")
        self.assertIsNone(internal["condition_label"])
        self.assertIsNone(internal["condition_detail"])
        support = self.client.get(reverse("operations:subscription-detail", args=[subscription.pk]))
        for response in (page, support):
            self.assertContains(response, "Condition requise")
            for hidden in ("Secret title generic", "Secret detail generic", "Secret title internal", "Secret detail internal", "fixture.private", "space.member_count"):
                self.assertNotContains(response, hidden)
