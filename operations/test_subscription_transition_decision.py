"""F06/F23: operator lifecycle decisions are reviewed and audited."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from subscriptions.eligibility_models import PlanRequirement
from subscriptions.models import SubscriptionPlan, PlanVersion
from subscriptions.runtime_models import Subscription
from subscriptions.services import publish_plan_version
from subscriptions.transition_services import request_subscription_transition, cancel_subscription_transition


class SubscriptionTransitionDecisionTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.holder = User.objects.create_user(username="f06-decision-holder")
        self.operator = User.objects.create_user(username="f06-decision-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.sub = Subscription.objects.get(profile=self.holder)
        self.detail = reverse("operations:subscription-detail", args=[self.sub.pk])

    def request(self, key, pending=False):
        plan = SubscriptionPlan.objects.create(code=f"fixture.decision.{key}", subject_type="profile", plan_type="addon")
        version = PlanVersion.objects.create(plan=plan, version=1, name=f"Offre de recette {key}")
        if pending:
            PlanRequirement.objects.create(plan_version=version, key="review.fixture", title="Revue de recette",
                mode="review", phase="acquisition", failure_policy="block")
        publish_plan_version(version)
        return request_subscription_transition(subscription=self.sub, kind="addon_add",
            target_plan_version=version, requested_by=self.holder, idempotency_key=key)

    def action(self, transition, action):
        return reverse(f"operations:subscription-transition-{action}", args=[self.sub.pk, transition.pk])

    def payload(self, transition):
        transition.refresh_from_db()
        return {"expected_version": transition.updated_at.isoformat(), "reason": "Décision de recette",
                "confirmed": "yes"}

    def test_completion_requires_contextual_review_and_audit(self):
        transition = self.request("complete")
        self.assertEqual(transition.status, "ready")
        action = self.action(transition, "complete")
        page = self.client.get(self.detail)
        self.assertContains(page, action)
        self.assertContains(page, transition.updated_at.isoformat())
        self.assertIn("no-store", page["Cache-Control"])
        self.assertEqual(self.client.post(action).status_code, 302)
        transition.refresh_from_db()
        self.assertEqual(transition.status, "ready")
        self.assertFalse(self.sub.items.filter(plan_version=transition.target_plan_version).exists())
        payload = self.payload(transition)
        self.assertRedirects(self.client.post(action, payload), self.detail)
        transition.refresh_from_db()
        self.assertEqual(transition.status, "completed")
        self.assertEqual(self.sub.items.filter(plan_version=transition.target_plan_version).count(), 1)
        audit = OperationsAuditLog.objects.get(action="subscription.transition.completed", target_id=str(transition.pk))
        self.assertEqual(audit.actor_id, self.operator.pk)
        self.assertEqual((audit.before["status"], audit.after["status"]), ("ready", "completed"))
        self.assertEqual(audit.metadata["reason"], payload["reason"])
        self.client.post(action, payload)
        self.assertEqual(OperationsAuditLog.objects.filter(target_id=str(transition.pk)).count(), 1)
        self.assertEqual(self.sub.items.filter(plan_version=transition.target_plan_version).count(), 1)

    def test_cancellation_records_actual_motive_and_refuses_old_review(self):
        transition = self.request("cancel", pending=True)
        self.assertEqual(transition.status, "in_progress")
        action = self.action(transition, "cancel")
        self.assertNotContains(self.client.get(self.detail), self.action(transition, "complete"))
        post = self.payload(transition)
        self.client.post(action, {**post, "reason": ""})
        transition.refresh_from_db()
        self.assertEqual(transition.status, "in_progress")
        self.assertRedirects(self.client.post(action, post), self.detail)
        transition.refresh_from_db()
        self.assertEqual(transition.status, "cancelled")
        self.assertEqual(transition.reason, post["reason"])
        self.assertFalse(self.sub.items.filter(plan_version=transition.target_plan_version).exists())
        audit = OperationsAuditLog.objects.get(action="subscription.transition.cancelled", target_id=str(transition.pk))
        self.assertEqual(audit.metadata["reason"], post["reason"])
        self.client.post(action, post)
        self.assertEqual(OperationsAuditLog.objects.filter(target_id=str(transition.pk)).count(), 1)

    def test_pending_and_stale_or_revoked_decision_leave_owner_state(self):
        transition = self.request("pending", pending=True)
        post = self.payload(transition)
        self.client.post(self.action(transition, "complete"), post)
        transition.refresh_from_db()
        self.assertEqual(transition.status, "in_progress")
        cancel_subscription_transition(transition=transition, actor=self.holder, reason="Demande du titulaire")
        self.client.post(self.action(transition, "cancel"), post)
        transition.refresh_from_db()
        self.assertEqual(transition.reason, "Demande du titulaire")
        self.assertFalse(OperationsAuditLog.objects.filter(target_id=str(transition.pk)).exists())
        fresh = self.request("fresh")
        fresh_payload = self.payload(fresh)
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.post(self.action(fresh, "complete"), fresh_payload).status_code, 403)
        fresh.refresh_from_db()
        self.assertEqual(fresh.status, "ready")

    def test_audit_failure_rolls_back_completion(self):
        transition = self.request("rollback")
        post = self.payload(transition)
        with patch("operations.subscription_views.audit_action", side_effect=RuntimeError("synthetic audit failure")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.action(transition, "complete"), post)
        transition.refresh_from_db()
        self.assertEqual(transition.status, "ready")
        self.assertFalse(self.sub.items.filter(plan_version=transition.target_plan_version).exists())
