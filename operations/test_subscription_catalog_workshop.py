"""F2 user paths, using the same Subscription ownership as Makolo."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from operations.models import OperationsAuditLog
from organizations.models import Organization
from payments.models import PaymentObligation, PaymentObligationStatus
from payments.obligation_services import satisfy_payment_obligation
from subscriptions.billing_models import PlanVersionBillingTerms, SubscriptionBillingObligation
from subscriptions.contracts import PlanVersionStatus, SubscriptionTransitionStatus
from subscriptions.entitlements import resolve_effective_entitlements
from subscriptions.models import FeatureDefinition, PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription
from subscriptions.transition_models import SubscriptionTransition


User = get_user_model()


class F2CatalogWorkshopTests(TestCase):
    def setUp(self):
        self.operator = User.objects.create_user(username="f2-workshop-operator", password="x")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=self.operator)
        self.user = User.objects.create_user(username="f2-workshop-user", password="x")
        self.space = Organization.objects.create(name="F2 synthetic Space", created_by=self.user)
        grant_space_role(profile=self.user, space=self.space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.user)
        self.staff = Client()
        self.staff.force_login(self.operator)
        self.holder = Client()
        self.holder.force_login(self.user)

    def prepare(self, code, subject, name, *, amount, feature_code, value):
        # Every owner object here originates in the normal operator views.
        response = self.staff.post(reverse("operations:subscription-plan-create"), {
            "code": code, "subject_type": subject, "plan_type": "addon", "is_active": "on", "reason": "Préparation synthétique",
        })
        self.assertEqual(response.status_code, 302)
        plan = SubscriptionPlan.objects.get(code=code)
        detail = self.staff.get(reverse("operations:subscription-plan", args=[plan.pk]))
        response = self.staff.post(reverse("operations:subscription-version-create", args=[plan.pk]), {
            "name": name, "short_description": "Une offre synthétique", "description": "",
            "catalog_visibility": "public", "acquisition_mode": "self_service",
            "display_order": 0, "change_summary": "", "reason": "Préparation synthétique",
            "expected_revision": detail.context["version_creation_revision"],
        })
        self.assertEqual(response.status_code, 302)
        version = plan.versions.get()
        feature = FeatureDefinition.objects.get(code=feature_code)
        self.staff.post(reverse("operations:subscription-entitlement-create", args=[version.pk]), {
            "feature": feature.pk, "value": value,
            "expected_revision": self.staff.get(reverse("operations:subscription-version", args=[version.pk])).context["publication_revision"],
            "reason": "Ajout synthétique",
        })
        self.assertTrue(version.entitlements.filter(feature=feature).exists())
        detail = self.staff.get(reverse("operations:subscription-version", args=[version.pk]))
        self.staff.post(reverse("operations:subscription-version-edit", args=[version.pk]), {
            "section": "billing", "amount": amount, "currency": "usd",
            "expected_revision": detail.context["publication_revision"], "reason": "Conditions synthétiques",
            "billing_period_unit": "month", "billing_period_count": 1,
            "payment_due_days": 0, "grace_period_days": 3,
                "coverage_enabled": "no", "coverage_pricing_mode": "flat", "coverage_max_quantity": 1,
        })
        self.assertEqual(PlanVersionBillingTerms.objects.get(plan_version=version).amount, Decimal(amount))
        return version

    def publish(self, version):
        detail = self.staff.get(reverse("operations:subscription-version", args=[version.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Raison de la publication")
        revision = detail.context["publication_revision"]
        payload = {"expected_revision": revision, "reason": "Qualification synthétique", "confirmed": "yes"}
        url = reverse("operations:subscription-version-publish", args=[version.pk])
        self.assertEqual(self.staff.post(url, payload).status_code, 302)
        version.refresh_from_db()
        self.assertEqual(version.status, PlanVersionStatus.PUBLISHED)
        self.assertEqual(OperationsAuditLog.objects.filter(
            action="subscription.plan_version.publish", target_id=str(version.pk), actor=self.operator,
        ).count(), 1)
        self.staff.post(url, payload)
        self.assertEqual(OperationsAuditLog.objects.filter(
            action="subscription.plan_version.publish", target_id=str(version.pk),
        ).count(), 1)

    def test_operator_publication_to_personal_paid_offer_and_owner_support(self):
        version = self.prepare(
            "f2.workshop.profile", "profile", "Offre personnelle F2",
            amount="17.00", feature_code="activities.create", value="oui",
        )
        home = reverse("subscriptions:home")
        self.assertNotContains(self.holder.get(home), version.name)
        self.publish(version)
        response = self.holder.get(home)
        self.assertContains(response, version.name)
        self.assertContains(response, "17.00 USD / mois")
        row = next(row for row in response.context["product"].catalog if row["plan_version_id"] == str(version.pk))
        self.assertEqual(row["billing"]["amount"], "17.00")
        preview = self.holder.get(reverse("subscriptions:preview", args=[version.pk]))
        self.assertContains(preview, "17.00 USD / mois")
        before = PaymentObligation.objects.count()
        change = reverse("subscriptions:change", args=[version.pk])
        payload = {"idempotency_key": "f2-workshop-profile"}
        self.holder.post(change, payload)
        self.holder.post(change, payload)
        subscription = Subscription.objects.get(profile=self.user)
        transition = SubscriptionTransition.objects.get(subscription=subscription, idempotency_key=payload["idempotency_key"])
        obligation = SubscriptionBillingObligation.objects.get(transition=transition).obligation
        self.assertEqual(PaymentObligation.objects.count(), before + 1)
        self.assertEqual(obligation.amount, Decimal("17.00"))
        self.assertEqual(obligation.status, PaymentObligationStatus.PENDING)
        self.assertEqual(transition.status, SubscriptionTransitionStatus.IN_PROGRESS)
        self.assertFalse(subscription.items.filter(plan_version=version).exists())
        complete = reverse("subscriptions:transition-complete", args=[transition.pk])
        # Neither a repeated request nor the legacy explicit completion can
        # activate a choice whose actual billing obligation is still pending.
        self.assertEqual(self.holder.post(complete).status_code, 302)
        transition.refresh_from_db()
        obligation.refresh_from_db()
        self.assertEqual(obligation.status, PaymentObligationStatus.PENDING)
        self.assertEqual(transition.status, SubscriptionTransitionStatus.IN_PROGRESS)
        self.assertFalse(subscription.items.filter(plan_version=version).exists())
        # Synthetic settlement is the canonical test service, not a live payment.
        # A self-service choice is applied by the owner after all conditions are
        # satisfied; READY is a transient owner state, not a second approval.
        satisfy_payment_obligation(obligation=obligation, source="f2-workshop-test")
        obligation.refresh_from_db()
        transition.refresh_from_db()
        self.assertEqual(obligation.status, PaymentObligationStatus.SATISFIED)
        self.assertEqual(transition.status, SubscriptionTransitionStatus.COMPLETED)
        self.assertIsNotNone(transition.ready_at)
        self.assertIsNotNone(transition.completed_at)
        self.assertLessEqual(transition.ready_at, transition.completed_at)
        item = subscription.items.get(plan_version=version, created_via_transition=transition, status="active")
        completed_at = transition.completed_at
        ready_at = transition.ready_at
        # A repeated settlement and an older explicit completion remain neutral.
        satisfy_payment_obligation(obligation=obligation, source="f2-workshop-test")
        self.assertEqual(self.holder.post(complete).status_code, 302)
        transition.refresh_from_db()
        self.assertEqual(transition.status, SubscriptionTransitionStatus.COMPLETED)
        self.assertEqual(transition.completed_at, completed_at)
        self.assertEqual(transition.ready_at, ready_at)
        self.assertEqual(subscription.items.filter(plan_version=version).count(), 1)
        self.assertEqual(
            subscription.items.get(plan_version=version, status="active").pk, item.pk,
        )
        self.assertEqual(PaymentObligation.objects.count(), before + 1)
        self.assertEqual(SubscriptionBillingObligation.objects.filter(transition=transition).count(), 1)
        self.assertTrue(resolve_effective_entitlements(self.user)["activities.create"].allowed)
        support = self.staff.get(reverse("operations:subscription-detail", args=[subscription.pk]))
        self.assertContains(support, version.name)
        self.assertContains(support, "17.00 USD / mois")
        self.assertContains(support, "Satisfaite")
        self.assertContains(support, "f2.workshop.profile")
        self.assertEqual(len(support.context["billing_links"]), 1)
        self.assertEqual(self.holder.get(reverse("operations:subscription-detail", args=[subscription.pk])).status_code, 403)

    def test_space_free_offer_effective_right_and_historical_version(self):
        version = self.prepare(
            "f2.workshop.space", "space", "Offre Espace F2",
            amount="0.00", feature_code="team.members", value="8",
        )
        self.publish(version)
        home = reverse("organizations:console-subscription", args=[self.space.slug])
        response = self.holder.get(home)
        self.assertContains(response, version.name)
        self.assertContains(response, "0.00 USD / mois")
        self.assertNotContains(self.holder.get(reverse("subscriptions:home")), version.name)
        before = PaymentObligation.objects.count()
        change = reverse("organizations:console-subscription-change", args=[self.space.slug, version.pk])
        self.holder.post(change, {"idempotency_key": "f2-workshop-space"})
        subscription = Subscription.objects.get(space=self.space)
        transition = SubscriptionTransition.objects.get(subscription=subscription, idempotency_key="f2-workshop-space")
        if transition.status == SubscriptionTransitionStatus.READY:
            self.holder.post(reverse("organizations:console-subscription-transition-complete", args=[self.space.slug, transition.pk]))
        transition.refresh_from_db()
        self.assertEqual(transition.status, SubscriptionTransitionStatus.COMPLETED)
        self.assertEqual(PaymentObligation.objects.count(), before)
        self.assertEqual(resolve_effective_entitlements(self.space)["team.members"].effective_value, 8)
        new = PlanVersion.objects.create(plan=version.plan, version=2, name="Offre Espace F2 suivante")
        self.publish(new)
        version.refresh_from_db()
        self.assertEqual(version.status, PlanVersionStatus.RETIRED)
        self.assertTrue(subscription.items.filter(plan_version=version, status="active").exists())
        self.assertEqual(resolve_effective_entitlements(self.space)["team.members"].effective_value, 8)
        self.assertContains(self.staff.get(reverse("operations:subscription-detail", args=[subscription.pk])), version.name)

    def test_catalogue_is_bounded_and_filters_keep_version_matches_distinct(self):
        for index in range(28):
            plan = SubscriptionPlan.objects.create(code=f"f2.search.{index:02}", subject_type="profile", plan_type="addon")
            for version in (1, 2):
                PlanVersion.objects.create(plan=plan, version=version, name="Motif F2")
        url = reverse("operations:subscription-catalog")
        criteria = {"q": "Motif F2", "subject": "profile", "type": "addon", "status": "draft"}
        first = self.staff.get(url, criteria)
        second = self.staff.get(url, {**criteria, "page": 2})
        self.assertEqual(first.context["page_obj"].paginator.count, 28)
        self.assertEqual(len(first.context["plans"]), 25)
        self.assertEqual(len(second.context["plans"]), 3)
        self.assertTrue(set(x.pk for x in first.context["plans"]).isdisjoint(x.pk for x in second.context["plans"]))
        self.assertContains(first, "Suivant")
        self.assertEqual(self.holder.get(url).status_code, 403)

    def test_draft_edit_after_review_refuses_stale_publication_and_incomplete_confirmation(self):
        version = self.prepare(
            "f2.workshop.stale", "profile", "Offre non publiée",
            amount="0.00", feature_code="activities.create", value="oui",
        )
        detail = self.staff.get(reverse("operations:subscription-version", args=[version.pk]))
        revision = detail.context["publication_revision"]
        pub = reverse("operations:subscription-version-publish", args=[version.pk])
        self.staff.post(pub, {"expected_revision": revision})
        version.refresh_from_db()
        self.assertEqual(version.status, PlanVersionStatus.DRAFT)
        self.staff.post(reverse("operations:subscription-version-edit", args=[version.pk]), {
            "section": "billing", "amount": "3.00", "currency": "USD",
            "expected_revision": revision, "reason": "Conditions synthétiques",
            "billing_period_unit": "month", "billing_period_count": 1,
            "payment_due_days": 0, "grace_period_days": 3,
                "coverage_enabled": "no", "coverage_pricing_mode": "flat", "coverage_max_quantity": 1,
        })
        self.staff.post(pub, {"expected_revision": revision, "reason": "Synthétique", "confirmed": "yes"})
        version.refresh_from_db()
        self.assertEqual(version.status, PlanVersionStatus.DRAFT)
        self.assertFalse(OperationsAuditLog.objects.filter(action="subscription.plan_version.publish", target_id=str(version.pk)).exists())
        self.publish(version)
        response = self.staff.post(reverse("operations:subscription-version-edit", args=[version.pk]), {
            "section": "billing", "amount": "9.00",
        })
        self.assertEqual(response.status_code, 404)
        self.assertEqual(PlanVersionBillingTerms.objects.get(plan_version=version).amount, Decimal("3.00"))

    def test_operator_pages_and_action_responses_are_private_no_store(self):
        version = self.prepare(
            "f8.workshop.cache", "profile", "Offre de recette",
            amount="0.00", feature_code="activities.create", value="oui",
        )
        subscription = Subscription.objects.get(profile=self.user)
        paths = (
            ("subscriptions", []), ("subscription-catalog", []),
            ("subscription-plan", [version.plan_id]), ("subscription-version", [version.pk]),
            ("subscription-support", []), ("subscription-detail", [subscription.pk]),
            ("subscription-reviews", []), ("subscription-grants", []),
        )
        for name, args in paths:
            with self.subTest(name=name):
                url = reverse(f"operations:{name}", args=args)
                response = self.staff.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Cache-Control"], "private, no-store")
                self.assertContains(response, reverse("platform_web:subscriptions"))
                self.assertContains(response, 'hx-history="false"')
                self.assertContains(response, 'class="platform-workshop"')
                self.assertContains(response, 'aria-label="Navigation Platform"')
                self.assertContains(response, 'aria-label="Ateliers des abonnements"')
                self.assertContains(response, "<h1>Abonnements</h1>", html=True)
                self.assertEqual(response.content.decode().count("<h1"), 1)
                self.assertNotContains(response, 'id="mobile-primary-nav"')
                self.assertNotContains(response, 'data-mk-runtime-scope="personal"')
                self.assertNotContains(response, 'dist/makolo.js')
                self.assertNotContains(response, 'js/workspace-runtime.js')
                self.assertEqual(self.holder.get(url).status_code, 403)
        personal = self.holder.get(reverse("subscriptions:home"))
        self.assertContains(personal, 'data-mk-runtime-scope="personal"')
        self.assertNotContains(personal, 'class="platform-workshop"')
        url = reverse("operations:subscription-version-publish", args=[version.pk])
        refused = self.staff.post(url, {})
        self.assertEqual(refused.status_code, 302)
        self.assertEqual(refused["Cache-Control"], "private, no-store")
        self.assertEqual(self.staff.get(url).status_code, 405)
        self.assertEqual(self.staff.get(url)["Cache-Control"], "private, no-store")
        revision = self.staff.get(reverse("operations:subscription-version", args=[version.pk])).context["publication_revision"]
        accepted = self.staff.post(url, {"expected_revision": revision, "reason": "Recette F8", "confirmed": "yes"})
        self.assertEqual(accepted.status_code, 302)
        self.assertEqual(accepted["Cache-Control"], "private, no-store")
        version.refresh_from_db()
        self.assertEqual(version.status, PlanVersionStatus.PUBLISHED)

    def test_grant_only_return_links_use_effective_subscription_permissions(self):
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE,
        ).delete()
        hub = reverse("operations:subscriptions")
        grants = reverse("operations:subscription-grants")
        platform = reverse("platform_web:subscriptions")
        page = self.staff.get(grants)
        self.assertContains(page, platform)
        self.assertContains(page, hub)
        self.assertContains(page, grants)
        self.assertContains(page, 'hx-history="false"')
        self.assertContains(page, 'aria-label="Navigation Platform"')
        self.assertContains(page, 'aria-label="Ateliers des abonnements"')
        self.assertContains(page, f'href="{grants}" aria-current="page"')
        for destination in ("subscription-catalog", "subscription-support", "subscription-reviews"):
            self.assertNotContains(page, reverse(f"operations:{destination}"))
        self.assertEqual(self.staff.get(platform).status_code, 200)
        self.assertEqual(self.staff.get(hub)["Cache-Control"], "private, no-store")
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.staff.get(grants).status_code, 403)
        self.assertEqual(self.staff.get(hub).status_code, 403)
        self.assertEqual(self.staff.get(platform).status_code, 403)
