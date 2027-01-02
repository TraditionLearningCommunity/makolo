"""Staff-only acquisition uses owner review and S5, never an implicit payment or activation."""
from decimal import Decimal
from threading import Barrier, Lock, Thread
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection, connections
from django.test import Client, TestCase, TransactionTestCase
from django.utils import timezone
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from organizations.models import Organization
from payments.models import Payment, PaymentObligation
from subscriptions.billing_models import BillingPeriodUnit, PlanVersionBillingTerms, SubscriptionBillingObligation
from subscriptions.contracts import AcquisitionMode, CatalogVisibility
from subscriptions.entitlements import resolve_entitlement
from subscriptions.eligibility_models import PlanRequirement
from subscriptions.models import FeatureDefinition, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription, SubscriptionItem
from subscriptions.services import publish_plan_version
from subscriptions.transition_models import SubscriptionTransition


class SubscriptionStaffOfferRequestTests(TestCase):
    def setUp(self):
        user = get_user_model()
        self.holder = user.objects.create_user(username="staff-offer-holder")
        self.operator = user.objects.create_user(username="staff-offer-operator")
        self.other = user.objects.create_user(username="staff-offer-other", is_staff=True)
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.profile_sub = Subscription.objects.get(profile=self.holder)
        self.space = Organization.objects.create(name="Staff offer Space", created_by=self.holder)
        self.space_sub = Subscription.objects.get(space=self.space)
        self.client.force_login(self.operator)
        self.user = Client()
        self.user.force_login(self.holder)
        self.detail = reverse("operations:subscription-detail", args=[self.profile_sub.pk])
        self.catalogue = reverse("operations:subscription-staff-offers", args=[self.profile_sub.pk])

    def offer(self, name, *, subject="profile", visibility=CatalogVisibility.PUBLIC,
              mode=AcquisitionMode.STAFF_ONLY, published=True, kind="addon", feature=None, value=None, amount=None):
        plan = SubscriptionPlan.objects.create(code=f"staff-offer.{name.lower()}", subject_type=subject, plan_type=kind)
        version = PlanVersion.objects.create(plan=plan, version=1, name=name, acquisition_mode=mode, catalog_visibility=visibility)
        if feature is not None:
            PlanEntitlement.objects.create(plan_version=version, feature=feature, value=value)
        if amount is not None:
            PlanVersionBillingTerms.objects.create(plan_version=version, amount=Decimal(amount), currency="usd",
                billing_period_unit=BillingPeriodUnit.MONTH, billing_period_count=1, payment_due_days=0, grace_period_days=0)
        if published:
            publish_plan_version(version)
        version.refresh_from_db()
        return version

    def url(self, offer, sub=None):
        return reverse("operations:subscription-staff-offer-review", args=[(sub or self.profile_sub).pk, offer.pk])

    def reviewed(self, offer, sub=None):
        page = self.client.get(self.url(offer, sub))
        self.assertEqual(page.status_code, 200)
        self.assertIn("no-store", page["Cache-Control"])
        return {"expected_revision": page.context["review"]["revision"], "reason": "Intervention de recette", "confirmed": "yes"}

    def test_request_free_space_offer_then_explicit_owner_completion(self):
        feature = FeatureDefinition.objects.get(code="team.members")
        offer = self.offer("Collective", subject="space", feature=feature, value=8, amount="0.00")
        before = resolve_entitlement(self.space, feature.code).effective_value
        before_obligations = PaymentObligation.objects.count()
        before_payments = Payment.objects.count()
        url = self.url(offer, self.space_sub)
        self.assertEqual(self.client.get(url).status_code, 200)
        payload = self.reviewed(offer, self.space_sub)
        self.assertEqual(self.client.post(url, payload).status_code, 302)
        self.assertEqual(self.client.post(url, payload).status_code, 302)
        self.assertEqual(self.client.post(url, {**payload, "reason": "Autre motif"}).status_code, 409)
        transition = SubscriptionTransition.objects.get(subscription=self.space_sub)
        self.assertEqual(transition.request_origin, "staff")
        self.assertEqual(transition.requested_by_id, self.operator.pk)
        self.assertEqual(transition.status, "ready")
        self.assertFalse(SubscriptionItem.objects.filter(subscription=self.space_sub, plan_version=offer).exists())
        self.assertEqual(resolve_entitlement(self.space, feature.code).effective_value, before)
        self.assertEqual(PaymentObligation.objects.count(), before_obligations)
        self.assertEqual(Payment.objects.count(), before_payments)
        self.assertEqual(OperationsAuditLog.objects.filter(action="subscription.transition.request_staff_offer").count(), 1)
        from subscriptions.security_services import complete_subscription_transition_for_actor
        complete_subscription_transition_for_actor(actor=self.operator, transition_id=transition.pk)
        transition.refresh_from_db()
        self.assertEqual(transition.status, "completed")
        self.assertEqual(resolve_entitlement(self.space, feature.code).effective_value, 8)
        self.assertEqual(self.client.post(url, payload).status_code, 302)
        self.assertEqual(SubscriptionTransition.objects.filter(subscription=self.space_sub).count(), 1)

    def test_paid_profile_offer_creates_only_normal_owner_obligation_and_no_payment(self):
        offer = self.offer("ProfilePayant", amount="17.00")
        self.assertNotContains(self.user.get(reverse("subscriptions:home")), offer.name)
        self.assertEqual(self.user.get(reverse("subscriptions:preview", args=[offer.pk])).status_code, 404)
        self.assertContains(self.client.get(self.detail), self.catalogue)
        preview = self.client.get(self.url(offer))
        self.assertContains(preview, "17.00 USD")
        self.assertContains(preview, "Aucun règlement ni finalisation")
        payments = Payment.objects.count()
        obligations = PaymentObligation.objects.count()
        payload = self.reviewed(offer)
        self.assertEqual(self.client.post(self.url(offer), payload).status_code, 302)
        self.assertEqual(self.client.post(self.url(offer), payload).status_code, 302)
        transition = SubscriptionTransition.objects.get(subscription=self.profile_sub)
        self.assertEqual(transition.status, "in_progress")
        obligation = SubscriptionBillingObligation.objects.get(transition=transition).obligation
        self.assertEqual(obligation.payer_profile_id, self.holder.pk)
        self.assertEqual(obligation.amount, Decimal("17.00"))
        self.assertEqual(PaymentObligation.objects.count(), obligations + 1)
        self.assertEqual(Payment.objects.count(), payments)
        self.assertFalse(SubscriptionItem.objects.filter(subscription=self.profile_sub, plan_version=offer).exists())

    def test_scope_stale_and_other_paths_are_not_opened(self):
        selected = self.offer("Candidate")
        self_service = self.offer("Ordinary", mode=AcquisitionMode.SELF_SERVICE)
        internal = self.offer("Internal", visibility=CatalogVisibility.INTERNAL)
        draft = self.offer("Draft", published=False)
        opposite = self.offer("Opposite", subject="space")
        unlisted = self.offer("Unlisted", visibility=CatalogVisibility.UNLISTED)
        for hidden in (self_service, internal, draft, opposite):
            self.assertEqual(self.client.get(self.url(hidden)).status_code, 404)
            self.assertNotContains(self.client.get(self.catalogue), hidden.name)
        self.assertContains(self.client.get(self.catalogue), unlisted.name)
        payload = self.reviewed(selected)
        second = self.reviewed(unlisted)
        self.assertEqual(self.client.post(self.url(selected), {**payload, "confirmed": ""}).status_code, 409)
        self.assertEqual(self.client.post(self.url(selected), {**payload, "request_origin": "system"}).status_code, 400)
        self.assertEqual(self.client.post(self.url(selected), payload).status_code, 302)
        self.assertEqual(self.client.post(self.url(unlisted), second).status_code, 409)
        self.assertEqual(SubscriptionTransition.objects.filter(subscription=self.profile_sub).count(), 1)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.catalogue).status_code, 403)
        self.assertEqual(self.client.post(self.url(selected), payload).status_code, 403)
        self.client.force_login(self.operator)
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code__in=(PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW, PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE)
        ).delete()
        self.assertNotContains(self.client.get(self.detail), self.catalogue)
        self.assertEqual(self.client.get(self.catalogue).status_code, 403)
        self.assertEqual(self.client.post(self.url(selected), payload).status_code, 403)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.url(selected), payload).status_code, 403)


    def test_published_version_replacement_invalidates_review_and_catalogue_continues(self):
        selected = self.offer("Reviewed")
        payload = self.reviewed(selected)
        replacement = PlanVersion.objects.create(plan=selected.plan, version=2, name="Reviewed v2",
            acquisition_mode="staff_only")
        publish_plan_version(replacement)
        self.assertEqual(self.client.post(self.url(selected), payload).status_code, 404)
        self.assertFalse(SubscriptionTransition.objects.filter(subscription=self.profile_sub).exists())
        for i in range(26):
            self.offer(f"Catalogue{i:02d}")
        first = self.client.get(self.catalogue, {"q": "Catalogue"})
        second = self.client.get(self.catalogue, {"q": "Catalogue", "page": 2})
        self.assertEqual(len(first.context["offer_page"]), 25)
        self.assertEqual(len(second.context["offer_page"]), 1)
        self.assertEqual(first.context["offer_page"].paginator.count, 26)

    def test_eligibility_denial_and_closed_subscription_cannot_be_requested(self):
        denied = self.offer("Denied", published=False)
        PlanRequirement.objects.create(
            plan_version=denied, key="age.denied", title="Condition confidentielle de recette",
            phase="acquisition", mode="automatic", evaluator_key="profile.account_age_days",
            config={"operator": ">=", "value": 99999}, is_mandatory=True,
            failure_policy="deny", disclosure="internal",
        )
        publish_plan_version(denied)
        response = self.client.get(self.url(denied))
        self.assertFalse(response.context["review"]["can_confirm"])
        self.assertNotContains(response, "Condition confidentielle de recette")
        self.assertEqual(self.client.post(self.url(denied), self.reviewed(denied)).status_code, 409)
        ordinary = self.offer("Eligible")
        reviewed = self.reviewed(ordinary)
        self.profile_sub.status = "closed"
        self.profile_sub.closed_at = timezone.now()
        self.profile_sub.save()
        self.assertEqual(self.client.post(self.url(ordinary), reviewed).status_code, 409)
        self.assertFalse(self.client.get(self.url(ordinary)).context["review"]["can_confirm"])
        self.assertFalse(SubscriptionTransition.objects.filter(subscription=self.profile_sub).exists())


@skipUnless(connection.vendor == "postgresql", "Reviewed staff request serialization requires PostgreSQL")
class SubscriptionStaffOfferConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def test_same_review_replays_one_transition_and_one_billing_obligation(self):
        from subscriptions.staff_transition import get_staff_offer_review, request_reviewed_staff_offer
        from test_support.platform_authority import grant_test_platform_permissions

        user = get_user_model()
        actor = user.objects.create_user(username="staff-offer-race-operator")
        holder = user.objects.create_user(username="staff-offer-race-holder")
        grant_test_platform_permissions(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE,
                                       PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_VIEW)
        subscription = Subscription.objects.get(profile=holder)
        plan = SubscriptionPlan.objects.create(code="staff-offer.race", subject_type="profile", plan_type="addon")
        version = PlanVersion.objects.create(plan=plan, version=1, name="Fixture", acquisition_mode="staff_only")
        PlanVersionBillingTerms.objects.create(plan_version=version, amount=Decimal("5.00"), currency="usd",
            billing_period_unit=BillingPeriodUnit.MONTH, billing_period_count=1, payment_due_days=0, grace_period_days=0)
        publish_plan_version(version)
        _, _, review = get_staff_offer_review(actor=actor, subscription_id=subscription.pk, target_version_id=version.pk)
        before = Payment.objects.count()
        barrier, lock = Barrier(2), Lock()
        results = []

        def request():
            close_old_connections()
            try:
                operator = user.objects.get(pk=actor.pk)
                barrier.wait(timeout=10)
                transition = request_reviewed_staff_offer(actor=operator, subscription_id=subscription.pk,
                    target_version_id=version.pk, expected_revision=review["revision"], reason="Fixture concurrence",
                    confirmed=True)
                result = str(transition.pk)
            except Exception as exc:
                result = repr(exc)
            finally:
                connections.close_all()
            with lock:
                results.append(result)

        workers = [Thread(target=request) for _ in range(2)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=30)
        self.assertFalse(any(worker.is_alive() for worker in workers))
        transition = SubscriptionTransition.objects.get(subscription=subscription)
        self.assertEqual(results, [str(transition.pk)] * 2)
        self.assertEqual(SubscriptionBillingObligation.objects.filter(transition=transition).count(), 1)
        self.assertEqual(OperationsAuditLog.objects.filter(action="subscription.transition.request_staff_offer").count(), 1)
        self.assertEqual(Payment.objects.count(), before)
        self.assertFalse(SubscriptionItem.objects.filter(subscription=subscription, plan_version=version).exists())
