"""Prepare a replacement from the owner composition without migrating a holder."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from unittest.mock import patch

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from operations.models import OperationsAuditLog
from payments.models import PaymentObligation
from requirements.contracts import RequirementMode
from subscriptions.billing_models import PlanVersionBillingTerms
from subscriptions.contracts import PlanVersionStatus, RequirementFailurePolicy, RequirementPhase
from subscriptions.eligibility_models import EntitlementRequirement, PlanRequirement
from subscriptions.models import FeatureDefinition, PlanBenefit, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription, SubscriptionItem
from subscriptions.services import publish_plan_version
from subscriptions.transition_models import SubscriptionTransition


class SubscriptionVersionPrepareTests(TestCase):
    def setUp(self):
        model = get_user_model()
        self.holder = model.objects.create_user(username="replacement-holder")
        self.operator = model.objects.create_user(username="replacement-operator")
        grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.user = Client()
        self.user.force_login(self.holder)
        self.plan = SubscriptionPlan.objects.create(code="replacement.preview.profile", subject_type="profile", plan_type="addon")
        v = PlanVersion.objects.create(plan=self.plan,version=1,name="Offre référence",short_description="Description")
        self.benefit = PlanBenefit.objects.create(plan_version=v,title="Avantage de référence",position=0)
        self.feature = FeatureDefinition.objects.get(code="activities.create")
        self.entitlement = PlanEntitlement.objects.create(plan_version=v,feature=self.feature,value=True)
        EntitlementRequirement.objects.create(plan_entitlement=self.entitlement,key="review.entitlement",title="Examen capacité",
            mode=RequirementMode.REVIEW,position=0,is_mandatory=False)
        PlanRequirement.objects.create(plan_version=v,key="review.ongoing",title="Examen continu",
            mode=RequirementMode.REVIEW,phase=RequirementPhase.ONGOING,failure_policy=RequirementFailurePolicy.WARN,
            position=0,is_mandatory=False)
        PlanVersionBillingTerms.objects.create(plan_version=v,amount=Decimal("0"),currency="usd",
            billing_period_unit="month",billing_period_count=1,payment_due_days=2,grace_period_days=3)
        self.source = publish_plan_version(v)
        self.home = reverse("subscriptions:home")
        self.detail = reverse("operations:subscription-version",args=[self.source.pk])
        self.url = reverse("operations:subscription-version-prepare",args=[self.source.pk])

    def payload(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code,200)
        return {"reason":"Préparation de recette","confirmed":"yes","expected_revision":response.context["expected_revision"]}

    def test_replacement_copies_validated_components_and_preserves_current_holder(self):
        self.assertContains(self.client.get(self.detail),self.url)
        before = self.user.get(self.home)
        self.assertContains(before,self.source.name)
        visitor = get_user_model().objects.create_user(username="replacement-second-holder")
        other = Client()
        other.force_login(visitor)
        self.assertTrue(any(row["plan_version_id"]==str(self.source.pk)
                            for row in other.get(self.home).context["product"].catalog))
        sub = Subscription.objects.get(profile=self.holder)
        self.user.post(reverse("subscriptions:change",args=[self.source.pk]),
            {"idempotency_key":"replacement-holder-recette"})
        transition = SubscriptionTransition.objects.get(subscription=sub,idempotency_key="replacement-holder-recette")
        if transition.status == "ready":
            self.user.post(reverse("subscriptions:transition-complete",args=[transition.pk]))
        self.assertTrue(sub.items.filter(plan_version=self.source,status="active").exists())
        items = list(sub.items.values_list("pk","plan_version_id","status"))
        counts = (SubscriptionItem.objects.count(), SubscriptionTransition.objects.count(), PaymentObligation.objects.count())
        payload = self.payload()
        self.assertEqual(self.plan.versions.count(),1)
        result = self.client.post(self.url,payload)
        self.assertEqual(result.status_code,302)
        draft = self.plan.versions.get(version=2)
        self.assertRedirects(result,reverse("operations:subscription-version",args=[draft.pk]))
        self.assertEqual(draft.status,PlanVersionStatus.DRAFT)
        self.assertIsNone(draft.published_at)
        self.assertIsNone(draft.retired_at)
        self.assertEqual(draft.name,self.source.name)
        self.assertEqual(draft.benefits.get().title,self.benefit.title)
        self.assertNotEqual(draft.benefits.get().pk,self.benefit.pk)
        self.assertEqual(draft.requirements.get().key,self.source.requirements.get().key)
        self.assertEqual(draft.entitlements.get().feature_id,self.feature.pk)
        self.assertEqual(draft.entitlements.get().requirements.get().key,self.entitlement.requirements.get().key)
        self.assertEqual(draft.billing_terms.amount,self.source.billing_terms.amount)
        self.assertEqual(draft.billing_terms.grace_period_days,self.source.billing_terms.grace_period_days)
        self.assertEqual(draft.change_summary,"")
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.current_version_id,self.source.pk)
        self.assertEqual(list(sub.items.values_list("pk","plan_version_id","status")),items)
        self.assertEqual((SubscriptionItem.objects.count(),SubscriptionTransition.objects.count(),PaymentObligation.objects.count()),counts)
        after = self.user.get(self.home)
        self.assertTrue(any(row["plan_version_id"]==str(self.source.pk) for row in after.context["product"].catalog))
        self.assertFalse(any(row["plan_version_id"]==str(draft.pk) for row in after.context["product"].catalog))
        other_draft = other.get(self.home).context["product"].catalog
        self.assertTrue(any(row["plan_version_id"]==str(self.source.pk) for row in other_draft))
        self.assertFalse(any(row["plan_version_id"]==str(draft.pk) for row in other_draft))
        self.assertTrue(OperationsAuditLog.objects.filter(action="subscription.plan_version.prepare",target_id=str(draft.pk)).exists())
        self.assertEqual(self.client.post(self.url,payload).status_code,409)
        self.assertContains(self.client.get(self.url),"Reprendre la version 2")
        self.assertEqual(self.plan.versions.count(),2)
        # Publication is a separate existing decision, never an effect of preparation.
        reviewed = self.client.get(reverse("operations:subscription-version",args=[draft.pk]))
        self.client.post(reverse("operations:subscription-version-publish",args=[draft.pk]),
            {"reason":"Publication synthétique distincte","confirmed":"yes",
             "expected_revision":reviewed.context["publication_revision"]})
        self.source.refresh_from_db()
        self.plan.refresh_from_db()
        self.assertEqual(self.source.status,PlanVersionStatus.RETIRED)
        self.assertEqual(self.plan.current_version_id,draft.pk)
        self.assertEqual(list(sub.items.values_list("pk","plan_version_id","status")),items)
        self.assertEqual((SubscriptionItem.objects.count(),SubscriptionTransition.objects.count(),PaymentObligation.objects.count()),counts)
        # The first holder still sees the acquired source in its subscription.
        self.assertContains(self.user.get(self.home), self.source.name)
        options = other.get(self.home).context["product"].catalog
        self.assertTrue(any(row["plan_version_id"]==str(draft.pk) for row in options))
        self.assertFalse(any(row["plan_version_id"]==str(self.source.pk) for row in options))

    def test_invalid_or_inactive_dependency_rolls_back_all_new_rows(self):
        payload = self.payload()
        self.feature.is_active=False
        self.feature.save(update_fields=["is_active","updated_at"])
        self.assertEqual(self.client.post(self.url,payload).status_code,409)
        self.assertEqual(self.client.post(self.url,self.payload()).status_code,409)
        self.assertEqual(self.plan.versions.count(),1)
        self.assertFalse(OperationsAuditLog.objects.filter(action="subscription.plan_version.prepare").exists())

    def test_next_draft_exists_and_audit_failure_is_atomic_and_holder_unauthorized(self):
        payload = self.payload()
        with patch("operations.subscription_views.audit_action",side_effect=RuntimeError("audit synthetic")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.url,payload)
        self.assertEqual(self.plan.versions.count(),1)
        existing = PlanVersion.objects.create(plan=self.plan,version=2,name="Déjà préparée")
        self.assertContains(self.client.get(self.url),reverse("operations:subscription-version",args=[existing.pk]))
        self.assertEqual(self.client.post(self.url,payload).status_code,409)
        self.assertEqual(self.plan.versions.count(),2)
        self.assertEqual(self.user.get(self.url).status_code,403)
