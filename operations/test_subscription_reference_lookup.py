"""F06: retrieve the exact owner-authorized subscription reference."""
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import Permission, RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from organizations.models import Organization
from subscriptions.models import PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription
from subscriptions.runtime_services import add_subscription_item
from subscriptions.services import publish_plan_version


class SubscriptionReferenceLookupTests(TestCase):
    def setUp(self):
        self.User = get_user_model()
        self.holder = self.User.objects.create_user(username="f06-reference-holder")
        self.other = self.User.objects.create_user(username="f06-reference-other")
        self.operator = self.User.objects.create_user(username="f06-reference-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.subscription = Subscription.objects.get(profile=self.holder)
        self.other_subscription = Subscription.objects.get(profile=self.other)
        self.support = reverse("operations:subscription-support")

    def assert_ids(self, response, expected):
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response.context["page_obj"].paginator.count, len(expected))
        self.assertCountEqual([row.pk for row in response.context["page_obj"]], expected)

    def test_reference_retrieves_profile_and_space_even_beyond_first_page(self):
        space = Organization.objects.create(name="Espace référence", created_by=self.holder)
        grant_space_role(profile=self.holder, space=space, role=SystemRoleCode.SPACE_OWNER)
        space_sub = Subscription.objects.get(space=space)
        for index in range(32):
            self.User.objects.create_user(username=f"f06-reference-later-{index}")
        initial = self.client.get(self.support)
        self.assertGreater(initial.context["page_obj"].paginator.count, 30)
        before = list(Subscription.objects.order_by("pk").values())
        for sub, label in ((self.subscription, self.holder.username), (space_sub, space.name)):
            response = self.client.get(self.support, {"reference": str(sub.pk)})
            self.assert_ids(response, [sub.pk])
            self.assertContains(response, label)
            self.assertContains(response, str(sub.pk))
            self.assertNotContains(response, str(self.other_subscription.pk))
            detail_url = reverse("operations:subscription-detail", args=[sub.pk])
            self.assertContains(response, detail_url)
            detail = self.client.get(detail_url)
            self.assertContains(detail, str(sub.pk))
            self.assertContains(detail, f"{self.support}?reference={sub.pk}")
            self.assertIn("no-store", detail["Cache-Control"])
            self.assert_ids(self.client.get(self.support, {"reference": sub.pk.hex.upper()}), [sub.pk])
        self.assertEqual(list(Subscription.objects.order_by("pk").values()), before)

    def test_reference_is_exact_and_intersects_holder_status_and_version_filters(self):
        plan = SubscriptionPlan.objects.create(
            code="fixture.reference.offer", subject_type="profile", plan_type="addon",
        )
        version = publish_plan_version(PlanVersion.objects.create(plan=plan, version=1, name="Offre référence"))
        add_subscription_item(subscription=self.subscription, plan_version=version)
        params = {"reference": str(self.subscription.pk), "plan_version": str(version.pk), "item_status": "active"}
        self.assert_ids(self.client.get(self.support, params), [self.subscription.pk])
        self.assert_ids(self.client.get(self.support, {**params, "q": self.other.username}), [])
        self.assert_ids(self.client.get(self.support, {**params, "status": "closed"}), [])
        self.assert_ids(self.client.get(self.support, {**params, "reference": str(self.other_subscription.pk)}), [])
        self.assert_ids(self.client.get(self.support, {**params, "plan_version": str(uuid4())}), [])
        self.assert_ids(self.client.get(self.support, {"q": self.holder.username}), [self.subscription.pk])

    def test_invalid_and_unknown_reference_never_broaden_query(self):
        for reference in ("not-a-reference", str(self.subscription.pk)[:10], str(self.subscription.pk) + "x",
                          "{" + str(self.subscription.pk) + "}", "a" * 500):
            with self.subTest(reference=reference):
                response = self.client.get(self.support, {"reference": reference, "q": self.holder.username})
                self.assert_ids(response, [])
                self.assertTrue(response.context["invalid_reference"])
                self.assertContains(response, "Référence d’abonnement invalide")
                self.assertNotContains(response, reverse("operations:subscription-detail", args=[self.subscription.pk]))
        unknown = self.client.get(self.support, {"reference": str(uuid4()), "q": self.holder.username})
        self.assert_ids(unknown, [])
        self.assertFalse(unknown.context["invalid_reference"])
        self.assertContains(unknown, "Aucun abonnement correspondant.")

    def test_reference_does_not_grant_authority(self):
        params = {"reference": str(self.subscription.pk)}
        self.assert_ids(self.client.get(self.support, params), [self.subscription.pk])
        role = self.mandate.role
        RolePermission.objects.filter(role=role).exclude(
            permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE,
        ).delete()
        response = self.client.get(self.support, params)
        self.assertEqual(response.status_code, 403)
        self.assertNotContains(response, str(self.subscription.pk), status_code=403)
        RolePermission.objects.create(role=role, permission=Permission.objects.get(
            code=PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW,
        ))
        self.assert_ids(self.client.get(self.support, params), [self.subscription.pk])
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.get(self.support, params).status_code, 403)
        self.client.force_login(self.holder)
        self.assertEqual(self.client.get(self.support, params).status_code, 403)
