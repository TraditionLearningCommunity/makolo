"""F05/F12: an unpublished configuration can be reviewed and changed in place."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from organizations.models import Organization
from subscriptions.eligibility import resolve_plan_eligibility
from subscriptions.eligibility_models import EntitlementRequirement, PlanRequirement
from subscriptions.entitlements import resolve_entitlement
from subscriptions.models import FeatureDefinition, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription
from subscriptions.services import publish_plan_version
from subscriptions.transition_services import request_subscription_transition, complete_subscription_transition


class RequirementEditTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="edit-condition-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.holder = User.objects.create_user(username="edit-condition-holder")
        self.old_space = Organization.objects.create(name="Old condition fixture", created_by=self.holder)
        self.new_space = Organization.objects.create(name="New condition fixture", created_by=self.holder)
        self.client.force_login(self.operator)
        self.plan = SubscriptionPlan.objects.create(code="fixture.edit.condition", subject_type="space", plan_type="addon")
        self.source = PlanVersion.objects.create(plan=self.plan, version=1, name="Condition fixture")
        self.source_entry = PlanEntitlement.objects.create(plan_version=self.source, feature=FeatureDefinition.objects.get(code="team.members"), value=12)
        self.source_condition = EntitlementRequirement.objects.create(
            plan_entitlement=self.source_entry, key="fixture.minimum", title="Condition initiale",
            mode="automatic", evaluator_key="space.member_count", config={"operator": ">=", "value": 100},
        )
        self.source_plan_condition = PlanRequirement.objects.create(
            plan_version=self.source, key="fixture.acquisition", title="Condition d’acquisition",
            phase="acquisition", mode="automatic", evaluator_key="space.account_age_days",
            config={"operator": ">=", "value": 0}, failure_policy="deny",
        )
        self.source = publish_plan_version(self.source)
        self.acquire(self.old_space, self.source, "old-condition")
        prepare = reverse("operations:subscription-version-prepare", args=[self.source.pk])
        token = self.client.get(prepare).context["expected_revision"]
        self.client.post(prepare, {"confirmed": "yes", "reason": "Fixture copy", "expected_revision": token})
        self.draft = self.plan.versions.get(version=2)
        self.entry = self.draft.entitlements.get()
        self.condition = self.entry.requirements.get()
        self.plan_condition = self.draft.requirements.get()
        self.detail = reverse("operations:subscription-version", args=[self.draft.pk])

    def acquire(self, space, version, key):
        subscription = Subscription.objects.get(space=space)
        transition = request_subscription_transition(subscription=subscription, kind="addon_add",
            target_plan_version=version, requested_by=self.holder, idempotency_key=key)
        complete_subscription_transition(transition=transition)

    def payload(self, action, *, threshold=0, plan=False):
        response = self.client.get(action)
        self.assertEqual(response.status_code, 200)
        initial = response.context["form"].initial
        self.assertEqual(initial["threshold"], 0 if plan else 100)
        return {**{key: value for key, value in initial.items() if value is not None}, "threshold": threshold, "mandatory": "on", "reason": "Correction de recette",
                "expected_revision": response.context["expected_revision"]}

    def test_edit_condition_identity_and_holder_effect_after_distinct_publication(self):
        action = self.detail + f"entitlements/{self.entry.pk}/requirements/{self.condition.pk}/edit/"
        self.assertContains(self.client.get(self.detail), action)
        post = self.payload(action)
        self.assertEqual(self.client.post(action, post).status_code, 302)
        self.condition.refresh_from_db()
        self.assertEqual(self.condition.config, {"operator": ">=", "value": 0})
        self.assertEqual(self.entry.requirements.get().pk, self.condition.pk)
        self.source_condition.refresh_from_db()
        self.assertEqual(self.source_condition.config["value"], 100)
        self.assertFalse(resolve_entitlement(self.old_space, "team.members").allowed)
        self.assertEqual(OperationsAuditLog.objects.filter(action="subscription.requirement.edited", target_id=str(self.condition.pk)).count(), 1)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, "draft")
        token = self.client.get(self.detail).context["publication_revision"]
        self.client.post(reverse("operations:subscription-version-publish", args=[self.draft.pk]), {
            "confirmed": "yes", "reason": "Fixture publication", "expected_revision": token,
        })
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, "published")
        self.acquire(self.new_space, self.draft, "new-condition")
        self.assertTrue(resolve_entitlement(self.new_space, "team.members").allowed)
        self.assertFalse(resolve_entitlement(self.old_space, "team.members").allowed)
        self.assertNotContains(self.client.get(self.detail), action)

    def test_edit_plan_condition_validated_and_reviewed(self):
        action = self.detail + f"requirements/{self.plan_condition.pk}/edit/"
        self.assertContains(self.client.get(self.detail), action)
        post = self.payload(action, threshold=9999, plan=True)
        self.assertEqual(self.client.post(action, {**post, "failure_policy": "grace"}).status_code, 400)
        self.plan_condition.refresh_from_db()
        self.assertEqual(self.plan_condition.config["value"], 0)
        self.assertEqual(self.client.post(action, post).status_code, 302)
        self.plan_condition.refresh_from_db()
        self.assertEqual(self.plan_condition.config["value"], 9999)
        self.assertEqual(self.draft.requirements.get().pk, self.plan_condition.pk)
        self.assertEqual(self.client.post(action, post).status_code, 409)
        self.assertEqual(OperationsAuditLog.objects.filter(action="subscription.requirement.edited", target_id=str(self.plan_condition.pk)).count(), 1)
        token = self.client.get(self.detail).context["publication_revision"]
        self.client.post(reverse("operations:subscription-version-publish", args=[self.draft.pk]), {
            "confirmed": "yes", "reason": "Fixture publication", "expected_revision": token,
        })
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, "published")
        self.assertEqual(resolve_plan_eligibility(self.new_space, self.draft).status, "not_eligible")
        self.source_plan_condition.refresh_from_db()
        self.assertEqual(self.source_plan_condition.config["value"], 0)

    def test_revoked_authority_and_published_history_unchanged(self):
        action = self.detail + f"requirements/{self.plan_condition.pk}/edit/"
        post = self.payload(action, threshold=7, plan=True)
        historic = reverse("operations:subscription-version", args=[self.source.pk]) + f"requirements/{self.source_plan_condition.pk}/edit/"
        self.assertEqual(self.client.get(historic).status_code, 404)
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.post(action, post).status_code, 403)
        self.plan_condition.refresh_from_db()
        self.assertEqual(self.plan_condition.config["value"], 0)

    def test_noop_and_invalid_evaluator_leave_condition_untouched(self):
        action = self.detail + f"entitlements/{self.entry.pk}/requirements/{self.condition.pk}/edit/"
        payload = self.payload(action, threshold=100)
        stamp = self.condition.updated_at
        self.assertEqual(self.client.post(action, payload).status_code, 302)
        self.condition.refresh_from_db()
        self.assertEqual(self.condition.updated_at, stamp)
        self.assertEqual(self.client.post(action, {**payload, "evaluator_key": "profile.account_age_days"}).status_code, 400)
        self.condition.refresh_from_db()
        self.assertEqual(self.condition.evaluator_key, "space.member_count")
        self.assertEqual(self.condition.updated_at, stamp)
        self.assertFalse(OperationsAuditLog.objects.filter(action="subscription.requirement.edited").exists())
