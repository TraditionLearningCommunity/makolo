"""Vertical synthetic offer/usage/grant withdrawal on one owner review."""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role
from organizations.models import Organization, OrganizationRole
from organizations.services import add_or_update_member
from payments.models import PaymentObligation
from subscriptions.entitlements import resolve_entitlement
from subscriptions.models import FeatureDefinition, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import EntitlementGrant, Subscription, SubscriptionItem
from subscriptions.transition_models import SubscriptionTransition


class SubscriptionGrantContinuationTests(TestCase):
    def setUp(self):
        model = get_user_model()
        self.holder = model.objects.create_user(username="grant-continuation-holder")
        self.operator = model.objects.create_user(username="grant-continuation-operator")
        self.member = model.objects.create_user(username="grant-continuation-member")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.space = Organization.objects.create(name="Espace de recette", created_by=self.holder)
        grant_space_role(profile=self.holder, space=self.space, role=SystemRoleCode.SPACE_OWNER)
        self.staff = Client()
        self.staff.force_login(self.operator)
        self.user = Client()
        self.user.force_login(self.holder)
        self.home = reverse("organizations:console-subscription", args=[self.space.slug])
        self.feature = FeatureDefinition.objects.get(code="team.members")
        plan = SubscriptionPlan.objects.create(code="grant.continuation.space", subject_type="space", plan_type="addon")
        self.version = PlanVersion.objects.create(plan=plan, version=1, name="Offre de recette collective")
        PlanEntitlement.objects.create(plan_version=self.version, feature=self.feature, value=8)

    def _publish_acquire_and_grant(self):
        self.assertNotContains(self.user.get(self.home), self.version.name)
        review = self.staff.get(reverse("operations:subscription-version", args=[self.version.pk]))
        self.assertEqual(self.staff.post(reverse("operations:subscription-version-publish", args=[self.version.pk]),
            {"reason":"Publication de recette","confirmed":"yes","expected_revision":review.context["publication_revision"]}).status_code,302)
        self.assertContains(self.user.get(self.home), self.version.name)
        self.user.post(reverse("organizations:console-subscription-change", args=[self.space.slug,self.version.pk]),
                       {"idempotency_key":"grant-continuation-space"})
        self.sub = Subscription.objects.get(space=self.space)
        transition = SubscriptionTransition.objects.get(subscription=self.sub, idempotency_key="grant-continuation-space")
        if transition.status == "ready":
            self.user.post(reverse("organizations:console-subscription-transition-complete", args=[self.space.slug,transition.pk]))
        add_or_update_member(organization=self.space, actor=self.holder, user=self.member, role=OrganizationRole.ADMIN)
        base = resolve_entitlement(self.space, self.feature.code)
        self.assertEqual(base.effective_value,8)
        self.assertGreater(base.usage,0)
        self.usage = base.usage
        self.support = reverse("operations:subscription-detail", args=[self.sub.pk])
        response = self.staff.post(reverse("operations:subscription-grant-create", args=[self.sub.pk]),
            {"feature":str(self.feature.pk),"value":"4","reason":"Attribution de recette"})
        self.assertEqual(response.status_code,302)
        self.grant = EntitlementGrant.objects.get(space=self.space, feature=self.feature)
        self.review = reverse("operations:subscription-grant-detail", args=[self.grant.pk])
        self.review_context = self.review + "?subscription=" + str(self.sub.pk)
        self.assertEqual(resolve_entitlement(self.space,self.feature.code).effective_value,12)

    def _capability(self, response):
        return next(row for row in response.context["product"].capabilities if row["code"]==self.feature.code)

    def test_support_review_and_withdrawal_preserve_acquired_base_and_usage(self):
        self._publish_acquire_and_grant()
        payments = PaymentObligation.objects.count()
        items = list(SubscriptionItem.objects.filter(subscription=self.sub).values_list("pk","plan_version_id","status"))
        transitions = list(SubscriptionTransition.objects.filter(subscription=self.sub).values_list("pk","status"))
        self.assertEqual(self._capability(self.user.get(self.home))["value"],12)
        support = self.staff.get(self.support)
        self.assertContains(support, self.review_context)
        self.assertEqual(self._capability(support)["value"],12)
        self.assertEqual(self._capability(support)["usage"],self.usage)
        self.assertEqual(len(self._capability(support)["sources"]),2)
        review = self.staff.get(self.review_context)
        self.assertContains(review,self.support)
        self.assertIn("no-store",review["Cache-Control"])
        self.assertEqual(review.context["grant"].pk,self.grant.pk)
        response = self.staff.post(self.review_context,{"reason":"Retrait de recette","confirm":"1",
            "version_token":review.context["grant"].updated_at.isoformat()})
        self.assertRedirects(response,self.review_context)
        self.grant.refresh_from_db()
        self.assertIsNotNone(self.grant.revoked_at)
        self.assertEqual(self._capability(self.user.get(self.home))["value"],8)
        support_after = self.staff.get(self.support)
        self.assertEqual(self._capability(support_after)["value"],8)
        self.assertEqual(self._capability(support_after)["usage"],self.usage)
        self.assertEqual(len(self._capability(support_after)["sources"]),1)
        self.assertEqual(list(SubscriptionItem.objects.filter(subscription=self.sub).values_list("pk","plan_version_id","status")),items)
        self.assertEqual(list(SubscriptionTransition.objects.filter(subscription=self.sub).values_list("pk","status")),transitions)
        self.assertEqual(PaymentObligation.objects.count(),payments)

    def test_legacy_route_orients_and_return_is_only_authorized_matching_support(self):
        self._publish_acquire_and_grant()
        legacy = reverse("operations:subscription-grant-revoke", args=[self.sub.pk,self.grant.pk])
        self.assertRedirects(self.staff.get(legacy),self.review_context)
        self.assertRedirects(self.staff.post(legacy,{"reason":"Ouverture de la décision"}),self.review_context)
        self.grant.refresh_from_db()
        self.assertIsNone(self.grant.revoked_at)
        # A grant-only role can work on its authorized review, but has no support return.
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE).delete()
        response = self.staff.get(self.review_context)
        self.assertEqual(response.status_code,200)
        self.assertFalse(response.context["support_url"])
        self.assertNotContains(response,"Retour au dossier d’abonnement")
        self.assertEqual(self.staff.get(self.support).status_code,403)
