"""F05 comparison uses the exact owner version and has no publication effect."""
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.template.loader import render_to_string
from django.test import Client, TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from operations.models import OperationsAuditLog
from organizations.models import Organization
from payments.models import PaymentObligation
from subscriptions.contracts import RequirementDisclosure
from subscriptions.eligibility_models import EntitlementRequirement
from subscriptions.entitlements import resolve_entitlement
from subscriptions.models import FeatureDefinition, PlanBenefit, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription, SubscriptionItem
from subscriptions.services import publish_plan_version, save_plan_version_billing_terms
from subscriptions.transition_models import SubscriptionTransition


class SubscriptionComparisonTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="comparison-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.first = User.objects.create_user(username="comparison-holder-a")
        self.second = User.objects.create_user(username="comparison-holder-b")
        self.space_a = Organization.objects.create(name="Comparaison A", created_by=self.first)
        self.space_b = Organization.objects.create(name="Comparaison B", created_by=self.second)
        grant_space_role(profile=self.first, space=self.space_a, role=SystemRoleCode.SPACE_OWNER)
        grant_space_role(profile=self.second, space=self.space_b, role=SystemRoleCode.SPACE_OWNER)
        self.holder = Client()
        self.holder.force_login(self.first)
        self.second_holder = Client()
        self.second_holder.force_login(self.second)

        self.plan = SubscriptionPlan.objects.create(code="fixture.comparison.space",
                                                    subject_type="space", plan_type="addon")
        self.source = PlanVersion.objects.create(plan=self.plan, version=1, name="Offre de référence")
        PlanBenefit.objects.create(plan_version=self.source, title="Avantage initial",
                                   description="Présentation originale", position=0)
        self.feature = FeatureDefinition.objects.get(code="custom_roles")
        entry = PlanEntitlement.objects.create(plan_version=self.source, feature=self.feature, value=True)
        EntitlementRequirement.objects.create(
            plan_entitlement=entry, key="fixture.internal.condition", title="Titre interne synthétique",
            description="Texte interne synthétique", mode="automatic", evaluator_key="space.member_count",
            config={"operator": ">=", "value": 0}, disclosure=RequirementDisclosure.INTERNAL, position=0,
        )
        PlanEntitlement.objects.create(plan_version=self.source,
                                       feature=FeatureDefinition.objects.get(code="team.members"), value=8)
        save_plan_version_billing_terms(self.source, amount=Decimal("0"), currency="USD",
                                        billing_period_unit="month", billing_period_count=1,
                                        payment_due_days=0, grace_period_days=0)
        self.source = publish_plan_version(self.source)

    def prepare(self):
        url = reverse("operations:subscription-version-prepare", args=[self.source.pk])
        token = self.client.get(url).context["expected_revision"]
        self.assertEqual(self.client.post(url, {"reason": "Préparation de recette", "confirmed": "yes",
                                               "expected_revision": token}).status_code, 302)
        return self.plan.versions.get(version=2)

    def detail(self, version):
        return reverse("operations:subscription-version", args=[version.pk])

    def reviewed(self, version):
        response = self.client.get(self.detail(version))
        self.assertEqual(response.status_code, 200)
        return response

    def acquire(self, client, space, version, key):
        url = reverse("organizations:console-subscription-change", args=[space.slug, version.pk])
        client.post(url, {"idempotency_key": key})
        sub = Subscription.objects.get(space=space)
        transition = SubscriptionTransition.objects.get(subscription=sub, idempotency_key=key)
        if transition.status == "ready":
            client.post(reverse("organizations:console-subscription-transition-complete", args=[space.slug, transition.pk]))
        transition.refresh_from_db()
        self.assertEqual(transition.status, "completed")
        self.assertTrue(sub.items.filter(plan_version=version, status="active").exists())
        return sub

    def test_copy_then_review_changes_then_distinct_publication_preserves_holder(self):
        original = self.acquire(self.holder, self.space_a, self.source, "comparison-old")
        self.assertTrue(resolve_entitlement(self.space_a, "custom_roles").allowed)
        draft = self.prepare()

        with patch("subscriptions.eligibility._evaluate_requirement") as evaluate:
            before = self.reviewed(draft)
            evaluate.assert_not_called()
        self.assertContains(before, "Comparaison des versions")
        self.assertContains(before, "Aucune différence de contenu")
        self.assertEqual(before.context["catalog_comparison"]["reference"]["pk"], self.source.pk)
        self.assertEqual(before.context["catalog_comparison"]["changed_count"], 0)
        old_revision = before.context["publication_revision"]

        # The ordinary catalogue routes, not comparison, own every edit.
        self.assertEqual(self.client.post(reverse("operations:subscription-version-edit", args=[draft.pk]), {
            "section": "billing-remove", "expected_revision": old_revision,
            "reason": "Retirer les termes de ce seul brouillon", "confirmed": "yes",
        }).status_code, 302)
        quota = draft.entitlements.get(feature__code="team.members")
        token = self.reviewed(draft).context["publication_revision"]
        self.assertEqual(self.client.post(reverse("operations:subscription-entitlement-edit", args=[draft.pk, quota.pk]), {
            "value": "12", "reason": "Revoir le quota", "expected_revision": token,
        }).status_code, 302)
        entry = draft.entitlements.get(feature=self.feature)
        condition = entry.requirements.get()
        action = self.detail(draft) + f"entitlements/{entry.pk}/requirements/{condition.pk}/edit/"
        form_context = self.client.get(action).context
        payload = {k: value for k, value in form_context["form"].initial.items() if value is not None}
        self.assertEqual(self.client.post(action, {**payload, "threshold": 9999, "mandatory": "on",
            "reason": "Revoir le contrôle", "expected_revision": form_context["expected_revision"]}).status_code, 302)

        benefit = draft.benefits.get()
        benefit_action = reverse("operations:subscription-benefit-edit", args=[draft.pk, benefit.pk])
        benefit_revision = self.client.get(benefit_action).context["expected_revision"]
        self.assertEqual(self.client.post(benefit_action, {"title": "Avantage révisé",
            "description": "Présentation modifiée", "icon": "", "position": 0,
            "is_highlighted": "on", "reason": "Revoir la présentation",
            "expected_revision": benefit_revision}).status_code, 302)
        audit_count = OperationsAuditLog.objects.count()
        items = list(SubscriptionItem.objects.values_list("pk", "plan_version_id", "status"))
        obligation_count = PaymentObligation.objects.count()
        with patch("subscriptions.eligibility._evaluate_requirement") as evaluate:
            changed = self.reviewed(draft)
            evaluate.assert_not_called()
        self.assertContains(changed, "Comparaison des versions")
        comparison = changed.context["catalog_comparison"]
        rows = [row for group in comparison["groups"] for row in group["rows"]]
        price = next(row for row in rows if row["label"] == "Tarif")
        self.assertIn("0.00 USD", price["before"])
        self.assertEqual(price["after"], "Aucune condition de facturation définie")
        value = next(row for row in rows if row["label"] == quota.feature.name)
        self.assertEqual((value["before"], value["after"]), ("8", "12"))
        advantage = next(row for row in rows if row["label"].startswith("Avantage ·"))
        self.assertIn("Présentation originale", advantage["before"])
        self.assertIn("Présentation modifiée", advantage["after"])
        internal = next(row for row in rows if "Paramètres de contrôle" in row["note"])
        self.assertEqual((internal["before"], internal["after"]), ("Condition non publique", "Condition non publique"))
        summary = render_to_string("operations/_subscription_catalog_comparison.html",
                                   {"comparison": comparison, "version": draft})
        for secret in ("Titre interne synthétique", "Texte interne synthétique", "fixture.internal.condition",
                       "space.member_count", "9999"):
            self.assertNotIn(secret, summary)
        self.assertIn("no-store", changed["Cache-Control"])
        self.assertEqual(OperationsAuditLog.objects.count(), audit_count)
        self.assertEqual(list(SubscriptionItem.objects.values_list("pk", "plan_version_id", "status")), items)
        self.assertEqual(PaymentObligation.objects.count(), obligation_count)
        draft.refresh_from_db()
        self.assertEqual(draft.status, "draft")
        publish = reverse("operations:subscription-version-publish", args=[draft.pk])
        bad = self.client.post(publish, {"expected_revision": old_revision, "confirmed": "yes",
                                          "reason": "Ancienne décision"})
        self.assertEqual(bad.status_code, 302)
        self.assertEqual(OperationsAuditLog.objects.count(), audit_count)
        draft.refresh_from_db()
        self.assertEqual(draft.status, "draft")
        self.assertEqual(self.client.post(publish, {"expected_revision": changed.context["publication_revision"],
            "confirmed": "yes", "reason": "Publication distincte de recette"}).status_code, 302)
        self.source.refresh_from_db()
        draft.refresh_from_db()
        self.assertEqual(self.source.status, "retired")
        self.assertEqual(draft.status, "published")
        self.assertTrue(original.items.filter(plan_version=self.source, status="active").exists())
        self.acquire(self.second_holder, self.space_b, draft, "comparison-new")
        self.assertTrue(resolve_entitlement(self.space_a, "custom_roles").allowed)
        self.assertFalse(resolve_entitlement(self.space_b, "custom_roles").allowed)
        self.assertEqual(PaymentObligation.objects.count(), obligation_count)
        historical = self.reviewed(self.source).context["catalog_comparison"]
        self.assertEqual(historical["reference"]["pk"], draft.pk)
        self.assertIsNone(self.reviewed(draft).context["catalog_comparison"])

    def test_no_reference_and_read_only_catalog_role_and_revocation(self):
        plan = SubscriptionPlan.objects.create(code="fixture.comparison.first",
                                              subject_type="space", plan_type="addon")
        first = PlanVersion.objects.create(plan=plan, version=1, name="Première version")
        self.assertIsNone(self.reviewed(first).context["catalog_comparison"])
        self.assertContains(self.reviewed(first), "Aucune version courante à comparer")
        self.assertIsNone(self.reviewed(self.source).context["catalog_comparison"])
        draft = self.prepare()
        self.plan.refresh_from_db()
        self.plan.is_active = False  # Synthetic historical state; no new activation policy.
        self.plan.save(update_fields=["is_active", "updated_at"])
        self.assertContains(self.reviewed(draft), "Cette offre est inactive")
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_VIEW).delete()
        page = self.reviewed(draft)
        self.assertContains(page, "Comparaison des versions")
        self.assertNotContains(page, "Publier cette offre")
        self.assertEqual(self.holder.get(self.detail(draft)).status_code, 403)
        publication = reverse("operations:subscription-version-publish", args=[draft.pk])
        self.assertEqual(self.client.post(publication, {"confirmed": "yes"}).status_code, 403)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(self.detail(draft)).status_code, 403)
