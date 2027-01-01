"""F04/F05: edit a draft's configured limit without deleting its owner conditions."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from organizations.models import Organization
from subscriptions.eligibility_models import EntitlementRequirement
from subscriptions.entitlements import resolve_entitlement
from subscriptions.models import FeatureDefinition, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription
from subscriptions.services import publish_plan_version, update_draft_entitlement_value
from subscriptions.transition_services import complete_subscription_transition, request_subscription_transition


class EntitlementEditTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="edit-limit-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.holder = User.objects.create_user(username="edit-limit-holder")
        self.old_space = Organization.objects.create(name="Old limit fixture", created_by=self.holder)
        self.new_space = Organization.objects.create(name="New limit fixture", created_by=self.holder)
        self.client.force_login(self.operator)
        self.plan = SubscriptionPlan.objects.create(code="fixture.edit.limit", subject_type="space", plan_type="addon")
        self.source = PlanVersion.objects.create(plan=self.plan, version=1, name="Fixture quota")
        feature = FeatureDefinition.objects.get(code="team.members")
        self.source_entry = PlanEntitlement.objects.create(plan_version=self.source, feature=feature, value=8)
        self.source_condition = EntitlementRequirement.objects.create(
            plan_entitlement=self.source_entry, key="fixture.minimum", title="Condition conservée",
            mode="automatic", evaluator_key="space.member_count", config={"operator": ">=", "value": 100},
            disclosure="visible",
        )
        self.source = publish_plan_version(self.source)
        self.acquire(self.old_space, self.source, "old-limit")
        prepare = reverse("operations:subscription-version-prepare", args=[self.source.pk])
        token = self.client.get(prepare).context["expected_revision"]
        self.client.post(prepare, {"confirmed": "yes", "reason": "Fixture copy", "expected_revision": token})
        self.draft = self.plan.versions.get(version=2)
        self.entry = self.draft.entitlements.get()
        self.condition = self.entry.requirements.get()
        self.detail = reverse("operations:subscription-version", args=[self.draft.pk])
        self.action = self.detail + f"entitlements/{self.entry.pk}/edit/"
        self.audit = OperationsAuditLog.objects.filter(action="subscription.plan_entitlement.value_changed", target_id=str(self.entry.pk))

    def acquire(self, space, version, key):
        subscription = Subscription.objects.get(space=space)
        transition = request_subscription_transition(
            subscription=subscription, kind="addon_add", target_plan_version=version,
            requested_by=self.holder, idempotency_key=key,
        )
        complete_subscription_transition(transition=transition)

    def payload(self, value="12"):
        page = self.client.get(self.detail)
        return {"value": value, "reason": "Fixture new limit", "expected_revision": page.context["publication_revision"]}

    def test_edit_preserves_conditions_and_published_history_and_changes_future_holder(self):
        payload = self.payload()
        self.assertContains(self.client.get(self.detail), "Modifier la valeur")
        self.assertEqual(self.client.post(self.action, payload).status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.value, 12)
        self.assertEqual(self.entry.requirements.get().pk, self.condition.pk)
        self.assertEqual(self.entry.requirements.get().config, self.source_condition.config)
        self.source_entry.refresh_from_db()
        self.assertEqual(self.source_entry.value, 8)
        self.assertEqual(resolve_entitlement(self.old_space, "team.members").effective_value, 8)
        self.assertFalse(resolve_entitlement(self.old_space, "team.members").allowed)
        self.assertEqual(self.audit.get().before["value"], 8)
        self.assertEqual(self.audit.get().after["value"], 12)
        self.client.post(self.action, payload)
        self.assertEqual(self.audit.count(), 1)
        page = self.client.get(self.detail)
        self.client.post(reverse("operations:subscription-version-publish", args=[self.draft.pk]), {
            "confirmed": "yes", "reason": "Fixture publication", "expected_revision": page.context["publication_revision"],
        })
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, "published")
        self.acquire(self.new_space, self.draft, "new-limit")
        self.assertEqual(resolve_entitlement(self.new_space, "team.members").effective_value, 12)
        self.assertFalse(resolve_entitlement(self.new_space, "team.members").allowed)
        self.assertEqual(resolve_entitlement(self.old_space, "team.members").effective_value, 8)
        self.assertNotContains(self.client.get(self.detail), "Modifier la valeur")

    def test_invalid_stale_foreign_published_and_revoked_refused(self):
        token = self.payload()
        response = self.client.post(self.action, {**token, "value": "not-an-integer"})
        self.assertEqual(response.status_code, 302)
        self.condition.title = "Condition nouvelle revue"
        self.condition.save()
        self.assertEqual(self.client.post(self.action, token).status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.value, 8)
        self.assertFalse(self.audit.exists())
        foreign = self.detail + f"entitlements/{self.source_entry.pk}/edit/"
        self.assertEqual(self.client.post(foreign, self.payload()).status_code, 404)
        published = reverse("operations:subscription-version", args=[self.source.pk]) + f"entitlements/{self.source_entry.pk}/edit/"
        self.assertEqual(self.client.post(published, self.payload()).status_code, 404)
        fresh = self.payload()
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.post(self.action, fresh).status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.value, 8)
        self.assertFalse(self.audit.exists())


    def test_noop_audit_rollback_and_owner_validation(self):
        payload = self.payload("8")
        before = self.entry.updated_at
        self.assertEqual(self.client.post(self.action, payload).status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.updated_at, before)
        self.assertFalse(self.audit.exists())
        with self.assertRaises(PermissionDenied):
            update_draft_entitlement_value(self.draft, self.entry.pk, actor=self.holder,
                                           expected_revision=payload["expected_revision"], value=12)
        with self.assertRaises(ValidationError):
            update_draft_entitlement_value(self.draft, self.entry.pk, actor=self.operator,
                                           expected_revision=payload["expected_revision"], value=-1)
        with patch("operations.subscription_views.audit_action", side_effect=RuntimeError("fixture audit failure")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.action, {**payload, "value": "12"})
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.value, 8)
        self.assertEqual(self.entry.requirements.get().pk, self.condition.pk)
        self.assertFalse(self.audit.exists())
