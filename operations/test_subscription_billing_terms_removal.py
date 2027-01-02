"""F2: restore draft no-billing configuration without changing published obligations."""
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from operations.models import OperationsAuditLog
from organizations.models import Organization
from payments.models import PaymentObligation
from payments.obligation_services import satisfy_payment_obligation
from subscriptions.billing_models import PlanVersionBillingTerms, SubscriptionBillingObligation
from subscriptions.contracts import PlanVersionStatus, SubscriptionTransitionStatus
from subscriptions.entitlements import resolve_effective_entitlements
from subscriptions.models import FeatureDefinition, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription
from subscriptions.services import (
    catalog_revision,
    publish_plan_version,
    remove_draft_plan_version_billing_terms,
    save_plan_version_billing_terms,
)
from subscriptions.transition_models import SubscriptionTransition


class BillingTermsRemovalTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="draft-billing-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.holder = User.objects.create_user(username="draft-billing-holder")
        self.client.force_login(self.operator)
        self.user = Client()
        self.user.force_login(self.holder)
        self.space = Organization.objects.create(name="Fixture acquired Space", created_by=self.holder)
        self.other = Organization.objects.create(name="Fixture new Space", created_by=self.holder)
        for space in (self.space, self.other):
            grant_space_role(profile=self.holder, space=space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.holder)
        self.plan = SubscriptionPlan.objects.create(code="f2.billing.removal", subject_type="space", plan_type="addon")
        self.source = PlanVersion.objects.create(plan=self.plan, version=1, name="Fixture paid offer",
                                                 catalog_visibility="public", acquisition_mode="self_service")
        feature = FeatureDefinition.objects.get(code="team.members")
        PlanEntitlement.objects.create(plan_version=self.source, feature=feature, value=8)
        self.source_terms = save_plan_version_billing_terms(
            self.source, amount=Decimal("11"), currency="USD", billing_period_unit="month",
            billing_period_count=1, payment_due_days=0, grace_period_days=3,
        )
        self.source = publish_plan_version(self.source)
        prepare = reverse("operations:subscription-version-prepare", args=[self.source.pk])
        revision = self.client.get(prepare).context["expected_revision"]
        response = self.client.post(prepare, {"confirmed": "yes", "reason": "Fixture copy", "expected_revision": revision})
        self.assertEqual(response.status_code, 302)
        self.draft = self.plan.versions.get(version=2)
        self.edit = reverse("operations:subscription-version-edit", args=[self.draft.pk])
        self.detail = reverse("operations:subscription-version", args=[self.draft.pk])

    def removal_payload(self):
        response = self.client.get(self.detail)
        self.assertContains(response, "Retirer les conditions tarifaires du brouillon")
        return {"section": "billing-remove", "expected_revision": response.context["publication_revision"],
                "confirmed": "yes", "reason": "Fixture configuration change"}

    def acquire(self, space, version, key, *, paid):
        path = reverse("organizations:console-subscription", args=[space.slug])
        self.assertEqual(self.user.get(path).status_code, 200)
        change = reverse("organizations:console-subscription-change", args=[space.slug, version.pk])
        self.user.post(change, {"idempotency_key": key})
        subscription = Subscription.objects.get(space=space)
        transition = SubscriptionTransition.objects.get(subscription=subscription, idempotency_key=key)
        if paid:
            obligation = SubscriptionBillingObligation.objects.get(transition=transition).obligation
            self.assertEqual(obligation.amount, Decimal("11"))
            satisfy_payment_obligation(obligation=obligation, source="fixture-billing-removal")
            transition.refresh_from_db()
        if transition.status == SubscriptionTransitionStatus.READY:
            self.user.post(reverse("organizations:console-subscription-transition-complete", args=[space.slug, transition.pk]))
        transition.refresh_from_db()
        self.assertEqual(transition.status, SubscriptionTransitionStatus.COMPLETED)
        self.assertTrue(subscription.items.filter(plan_version=version, status="active").exists())
        self.assertEqual(resolve_effective_entitlements(space)["team.members"].effective_value, 8)
        return subscription, transition

    def test_prepare_remove_publish_and_acquire_preserves_previous_billing(self):
        old_subscription, old_transition = self.acquire(self.space, self.source, "fixture-old", paid=True)
        prior_link = SubscriptionBillingObligation.objects.get(transition=old_transition)
        count = PaymentObligation.objects.count()
        payload = self.removal_payload()
        self.assertEqual(self.client.post(self.edit, payload).status_code, 302)
        self.assertFalse(PlanVersionBillingTerms.objects.filter(plan_version=self.draft).exists())
        detail = self.client.get(self.detail)
        self.assertIsNone(detail.context["offer_preview"]["billing"])
        self.assertContains(detail, "Aucune condition de facturation définie")
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.current_version_id, self.source.pk)
        catalog_url = reverse("organizations:console-subscription", args=[self.other.slug])
        old_catalog = self.user.get(catalog_url).context["product"].catalog
        self.assertTrue(any(row["plan_version_id"] == str(self.source.pk) and row["billing"]["amount"] == "11.00" for row in old_catalog))
        self.assertFalse(any(row["plan_version_id"] == str(self.draft.pk) for row in old_catalog))
        # Separate publication must review the new revision; stale review is refused.
        publish = reverse("operations:subscription-version-publish", args=[self.draft.pk])
        self.client.post(publish, {"confirmed": "yes", "reason": "Fixture stale", "expected_revision": payload["expected_revision"]})
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, PlanVersionStatus.DRAFT)
        self.client.post(publish, {"confirmed": "yes", "reason": "Fixture publication", "expected_revision": detail.context["publication_revision"]})
        self.draft.refresh_from_db()
        self.source.refresh_from_db()
        self.assertEqual(self.draft.status, PlanVersionStatus.PUBLISHED)
        self.assertEqual(self.source.status, PlanVersionStatus.RETIRED)
        catalog = self.user.get(catalog_url).context["product"].catalog
        row = next(row for row in catalog if row["plan_version_id"] == str(self.draft.pk))
        self.assertIsNone(row["billing"])
        self.assertFalse(any(row["plan_version_id"] == str(self.source.pk) for row in catalog))
        _, transition = self.acquire(self.other, self.draft, "fixture-new", paid=False)
        self.assertFalse(SubscriptionBillingObligation.objects.filter(transition=transition).exists())
        self.assertEqual(PaymentObligation.objects.count(), count)
        prior_link.refresh_from_db()
        self.source_terms.refresh_from_db()
        self.assertEqual(prior_link.billing_terms_id, self.source_terms.pk)
        self.assertEqual(prior_link.obligation.amount, Decimal("11"))
        self.assertTrue(old_subscription.items.filter(plan_version=self.source, status="active").exists())
        self.assertEqual(resolve_effective_entitlements(self.space)["team.members"].effective_value, 8)

    def test_confirmation_revision_replay_and_permissions(self):
        payload = self.removal_payload()
        self.assertEqual(self.user.post(self.edit, payload).status_code, 403)
        self.client.post(self.edit, {**payload, "confirmed": ""})
        self.assertTrue(PlanVersionBillingTerms.objects.filter(plan_version=self.draft).exists())
        save_plan_version_billing_terms(self.draft, amount=Decimal("12"), currency="USD",
            billing_period_unit="month", billing_period_count=1, payment_due_days=0, grace_period_days=3)
        self.client.post(self.edit, payload)
        self.assertEqual(PlanVersionBillingTerms.objects.get(plan_version=self.draft).amount, Decimal("12"))
        payload = self.removal_payload()
        self.client.post(self.edit, payload)
        self.client.post(self.edit, payload)
        # Even a freshly forged review of an already absent term is not a second removal.
        fresh_revision = self.client.get(self.detail).context["publication_revision"]
        self.client.post(self.edit, {**payload, "expected_revision": fresh_revision})
        self.assertFalse(PlanVersionBillingTerms.objects.filter(plan_version=self.draft).exists())
        actions = OperationsAuditLog.objects.filter(action="subscription.plan_version.billing_terms_removed", target_id=str(self.draft.pk))
        self.assertEqual(actions.count(), 1)
        self.assertEqual(actions.get().before["billing_terms"]["amount"], "12.00")
        self.assertIsNone(actions.get().after["billing_terms"])
        self.assertEqual(actions.get().actor, self.operator)
        self.assertNotContains(self.client.get(reverse("operations:subscription-version", args=[self.source.pk])), "Retirer les conditions tarifaires du brouillon")
        self.assertEqual(self.client.post(reverse("operations:subscription-version-edit", args=[self.source.pk]), payload).status_code, 404)
        with self.assertRaises(ValidationError):
            remove_draft_plan_version_billing_terms(self.source, actor=self.operator, expected_revision=catalog_revision(self.source))
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.post(self.edit, payload).status_code, 403)
        with self.assertRaises(PermissionDenied):
            remove_draft_plan_version_billing_terms(
                self.draft, actor=self.operator, expected_revision=catalog_revision(self.draft),
            )
        self.source_terms.refresh_from_db()
        self.assertEqual(self.source_terms.amount, Decimal("11"))


    def test_audit_failure_rolls_back_draft_removal(self):
        payload = self.removal_payload()
        terms_id = PlanVersionBillingTerms.objects.get(plan_version=self.draft).pk
        with patch("operations.subscription_views.audit_action", side_effect=RuntimeError("fixture audit failure")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.edit, payload)
        self.assertTrue(PlanVersionBillingTerms.objects.filter(pk=terms_id, plan_version=self.draft).exists())
        self.assertFalse(OperationsAuditLog.objects.filter(
            action="subscription.plan_version.billing_terms_removed", target_id=str(self.draft.pk),
        ).exists())
