"""F2: show actual offer presentation before publication, never simulated entitlement."""
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role
from operations.models import OperationsAuditLog
from organizations.models import Organization
from payments.models import PaymentObligation
from requirements.contracts import RequirementMode
from subscriptions.billing_models import BillingPeriodUnit, PlanVersionBillingTerms
from subscriptions.contracts import PlanVersionStatus, RequirementDisclosure, RequirementFailurePolicy, RequirementPhase
from subscriptions.eligibility_models import PlanRequirement
from subscriptions.entitlements import resolve_effective_entitlements
from subscriptions.models import FeatureDefinition, PlanBenefit, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription, SubscriptionItem
from subscriptions.transition_models import SubscriptionTransition


class OfferPreparationPreviewTests(TestCase):
    def setUp(self):
        model = get_user_model()
        operator = model.objects.create_user(username="f2-preview-operator")
        grant_platform_role(profile=operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.profile = model.objects.create_user(username="f2-preview-holder")
        self.space = Organization.objects.create(name="F2 aperçu Espace", created_by=self.profile)
        grant_space_role(profile=self.profile, space=self.space, role=SystemRoleCode.SPACE_OWNER)
        self.staff = Client()
        self.staff.force_login(operator)
        self.holder = Client()
        self.holder.force_login(self.profile)

    def draft(self, subject, code, feature_code, value, *, amount=None, review=False):
        plan = SubscriptionPlan.objects.create(code=code, subject_type=subject, plan_type="addon")
        version = PlanVersion.objects.create(plan=plan, version=1, name=f"Offre {code}", short_description="Description synthétique")
        PlanBenefit.objects.create(plan_version=version, title="Avantage de recette", position=0)
        PlanEntitlement.objects.create(
            plan_version=version, feature=FeatureDefinition.objects.get(code=feature_code), value=value,
        )
        if amount is not None:
            PlanVersionBillingTerms.objects.create(
                plan_version=version, amount=Decimal(amount), currency="usd",
                billing_period_unit=BillingPeriodUnit.MONTH, billing_period_count=1,
            )
        if review:
            for index, disclosure in enumerate(RequirementDisclosure.values):
                PlanRequirement.objects.create(
                    plan_version=version, key=f"review.{index}", title=f"Condition {disclosure}",
                    description=f"Description {disclosure}", phase=RequirementPhase.ACQUISITION,
                    mode=RequirementMode.REVIEW, failure_policy=RequirementFailurePolicy.BLOCK,
                    position=index, disclosure=disclosure,
                )
        return version

    def preview_and_publish(self, version, home):
        detail = reverse("operations:subscription-version", args=[version.pk])
        self.assertNotContains(self.holder.get(home), version.name)
        self.assertEqual(self.holder.get(detail).status_code, 403)
        counters = tuple(model.objects.count() for model in (
            SubscriptionItem, SubscriptionTransition, PaymentObligation, OperationsAuditLog,
        ))
        with patch("subscriptions.product_read.resolve_plan_eligibility", side_effect=AssertionError("No subject simulation")):
            preparation = self.staff.get(detail)
        self.assertContains(preparation, "Aperçu de la fiche catalogue")
        self.assertContains(preparation, "Cette version n’est pas proposée")
        self.assertIn("no-store", preparation["Cache-Control"])
        self.assertEqual(tuple(model.objects.count() for model in (
            SubscriptionItem, SubscriptionTransition, PaymentObligation, OperationsAuditLog,
        )), counters)
        version.refresh_from_db()
        self.assertEqual(version.status, PlanVersionStatus.DRAFT)
        preview = preparation.context["offer_preview"]
        self.assertNotIn("can_request", preview)
        self.assertNotIn("eligibility", preview)
        self.assertNotIn("capabilities", preview)
        self.staff.post(reverse("operations:subscription-version-publish", args=[version.pk]), {
            "reason": "Recette de publication", "confirmed": "yes",
            "expected_revision": preparation.context["publication_revision"],
        })
        version.refresh_from_db()
        self.assertEqual(version.status, PlanVersionStatus.PUBLISHED)
        holder = self.holder.get(home)
        self.assertContains(holder, version.name)
        actual = next(row for row in holder.context["product"].catalog if row["plan_version_id"] == str(version.pk))
        for key in ("plan_version_id", "name", "description", "benefits", "billing", "plan_type"):
            self.assertEqual(preview[key], actual[key])
        self.assertEqual(preview["requirements"], tuple({"label": row["label"], "detail": row["detail"]} for row in actual["requirements"]))
        return preview, holder

    def test_profile_preparation_matches_catalogue_disclosure_without_evaluating_subject(self):
        version = self.draft("profile", "f2.preview.profile", "activities.create", True, amount="17.00", review=True)
        preview, holder = self.preview_and_publish(version, reverse("subscriptions:home"))
        self.assertEqual(preview["billing"]["label"], "17.00 USD / mois")
        self.assertEqual([row["label"] for row in preview["requirements"]], ["Condition visible", "Condition requise"])
        self.assertNotContains(holder, "Condition internal")
        self.assertNotContains(holder, "Condition generic")

    def test_space_preparation_preserves_absent_terms_and_real_owner_entitlements(self):
        version = self.draft("space", "f2.preview.space", "team.members", 8)
        home = reverse("organizations:console-subscription", args=[self.space.slug])
        preview, _ = self.preview_and_publish(version, home)
        self.assertIsNone(preview["billing"])
        self.assertIsNone(resolve_effective_entitlements(self.space)["team.members"].effective_value)
        self.holder.post(reverse("organizations:console-subscription-change", args=[self.space.slug, version.pk]), {
            "idempotency_key": "f2-preview-space",
        })
        sub = Subscription.objects.get(space=self.space)
        transition = SubscriptionTransition.objects.get(subscription=sub, idempotency_key="f2-preview-space")
        if transition.status == "ready":
            self.holder.post(reverse("organizations:console-subscription-transition-complete", args=[self.space.slug, transition.pk]))
        self.assertEqual(resolve_effective_entitlements(self.space)["team.members"].effective_value, 8)
        self.assertNotContains(self.holder.get(reverse("subscriptions:home")), version.name)
