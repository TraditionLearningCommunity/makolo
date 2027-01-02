"""F05: consequence-first owner retirement with durable historical versions."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from operations.models import OperationsAuditLog
from subscriptions.contracts import PlanVersionStatus, SubscriptionTransitionKind
from subscriptions.models import PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription
from subscriptions.services import catalog_revision, publish_plan_version
from subscriptions.transition_services import complete_subscription_transition, request_subscription_transition


class SubscriptionVersionRetirementTests(TestCase):
    def setUp(self):
        model = get_user_model()
        self.holder = model.objects.create_user(username="f05-retire-holder")
        self.operator = model.objects.create_user(username="f05-retire-operator")
        grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.plan = SubscriptionPlan.objects.create(
            code="f05.retire.owner", subject_type="profile", plan_type="addon",
        )
        self.old = self.publish(1)
        self.subscription = Subscription.objects.get(profile=self.holder)
        transition = request_subscription_transition(
            subscription=self.subscription, kind=SubscriptionTransitionKind.ADDON_ADD,
            target_plan_version=self.old, requested_by=self.holder, idempotency_key="f05-holder-acquisition",
        )
        complete_subscription_transition(transition=transition)
        self.current = self.publish(2)
        self.detail = reverse("operations:subscription-version", args=[self.old.pk])
        self.action = reverse("operations:subscription-version-retire", args=[self.old.pk])
        self.audit = OperationsAuditLog.objects.filter(action="subscription.plan_version.retire", target_id=str(self.old.pk))

    def publish(self, number):
        version = PlanVersion.objects.create(plan=self.plan, version=number, name=f"F05 Offre v{number}")
        # Existing owner option: keep a previous published version until explicit retirement.
        return publish_plan_version(version, retire_previous=False)

    def payload(self):
        response = self.client.get(self.detail)
        self.assertContains(response, "Raison du retrait")
        self.assertContains(response, "Je confirme le retrait")
        return {"expected_revision": response.context["retirement_revision"], "reason": "Retrait de recette", "confirmed": "yes"}

    def test_one_confirmed_retirement_preserves_acquired_version_and_audits_once(self):
        payload = self.payload()
        self.client.post(self.action, {})
        self.client.post(self.action, {**payload, "reason": ""})
        self.old.refresh_from_db()
        self.assertEqual(self.old.status, PlanVersionStatus.PUBLISHED)
        self.assertFalse(self.audit.exists())
        response = self.client.post(self.action, payload)
        self.assertEqual(response.status_code, 302)
        self.old.refresh_from_db()
        self.plan.refresh_from_db()
        self.assertEqual(self.old.status, PlanVersionStatus.RETIRED)
        self.assertEqual(self.plan.current_version_id, self.current.pk)
        self.assertTrue(self.subscription.items.filter(plan_version=self.old, status="active").exists())
        log = self.audit.get()
        self.assertEqual(log.actor, self.operator)
        self.assertEqual(log.metadata["reason"], payload["reason"])
        self.assertEqual(log.before["status"], PlanVersionStatus.PUBLISHED)
        self.assertEqual(log.after["status"], PlanVersionStatus.RETIRED)
        self.assertIn("Retrait d’une version d’offre", render_to_string("platform/_audit_action_label.html", {"row": log}))
        self.client.post(self.action, payload)
        self.assertEqual(self.audit.count(), 1)
        self.assertNotContains(self.client.get(self.detail), "Raison du retrait")

    def test_review_becomes_stale_and_current_version_remains_unretirable(self):
        payload = self.payload()
        current = self.publish(3)
        self.client.post(self.action, payload)
        self.old.refresh_from_db()
        self.assertEqual(self.old.status, PlanVersionStatus.PUBLISHED)
        self.assertFalse(self.audit.exists())
        current_detail = self.client.get(reverse("operations:subscription-version", args=[current.pk]))
        self.assertIsNone(current_detail.context["retirement_revision"])
        current.refresh_from_db()
        self.client.post(reverse("operations:subscription-version-retire", args=[current.pk]), {
            **payload, "expected_revision": catalog_revision(current),
        })
        current.refresh_from_db()
        self.assertEqual(current.status, PlanVersionStatus.PUBLISHED)
        self.assertFalse(OperationsAuditLog.objects.filter(action="subscription.plan_version.retire", target_id=str(current.pk)).exists())

    def test_audit_failure_rolls_back_retirement_and_holder_cannot_use_operator_action(self):
        payload = self.payload()
        with patch("operations.subscription_views.audit_action", side_effect=RuntimeError("fixture audit failure")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.action, payload)
        self.old.refresh_from_db()
        self.assertEqual(self.old.status, PlanVersionStatus.PUBLISHED)
        self.assertFalse(self.audit.exists())
        self.client.force_login(self.holder)
        self.assertEqual(self.client.get(self.detail).status_code, 403)
        self.assertEqual(self.client.post(self.action, payload).status_code, 403)
        self.old.refresh_from_db()
        self.assertEqual(self.old.status, PlanVersionStatus.PUBLISHED)
