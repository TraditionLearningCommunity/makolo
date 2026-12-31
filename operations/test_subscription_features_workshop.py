"""F04: a catalogue of actual definitions and offer compositions, read only."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from subscriptions.catalog_defaults import FEATURE_DEFAULTS
from subscriptions.models import FeatureDefinition, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.services import publish_plan_version


class SubscriptionFeaturesWorkshopTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="f04-operator")
        self.mandate = grant_platform_role(profile=user, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(user)
        self.url = reverse("operations:subscription-features")
        self.feature = FeatureDefinition.objects.get(code="activities.create")
        self.detail = reverse("operations:subscription-feature", args=[self.feature.pk])

    def test_catalogue_continuation_and_filters(self):
        definitions = []
        for index in range(27):
            fields = {**FEATURE_DEFAULTS["activities.create"], "name": f"F04 fixture {index:02d}"}
            definitions.append(FeatureDefinition.objects.create(code=f"f04.fixture.{index:02d}", **fields))
        definitions[-1].is_active = False
        definitions[-1].save(update_fields=["is_active"])
        seen = []
        for page in (1, 2):
            response = self.client.get(self.url, {"q": "F04 fixture", "page": page})
            self.assertEqual(response.status_code, 200)
            seen += [row.pk for row in response.context["feature_page"]]
        self.assertEqual(len(seen), 27)
        self.assertEqual(set(seen), {row.pk for row in definitions})
        inactive = self.client.get(self.url, {"q": "F04 fixture", "status": "inactive", "subject": "profile"})
        self.assertEqual([row.pk for row in inactive.context["feature_page"]], [definitions[-1].pk])
        profiles = self.client.get(self.url, {"subject": "profile"})
        self.assertNotContains(profiles, "Membres d’équipe actifs")
        self.assertIn("no-store", profiles["Cache-Control"])
        self.assertContains(profiles, "Navigation Platform")

    def test_exact_versions_history_and_real_owner_links(self):
        plan = SubscriptionPlan.objects.create(code="f04.real.owner", subject_type="profile", plan_type="addon")
        v1 = PlanVersion.objects.create(plan=plan, version=1, name="F04 ancien")
        PlanEntitlement.objects.create(plan_version=v1, feature=self.feature, value=True)
        publish_plan_version(v1)
        v2 = PlanVersion.objects.create(plan=plan, version=2, name="F04 courant")
        PlanEntitlement.objects.create(plan_version=v2, feature=self.feature, value=False)
        publish_plan_version(v2)
        v3 = PlanVersion.objects.create(plan=plan, version=3, name="F04 brouillon")
        PlanEntitlement.objects.create(plan_version=v3, feature=self.feature, value=True)
        response = self.client.get(self.detail)
        self.assertContains(response, "ne certifie pas")
        self.assertContains(response, "Valeur dans l’offre : Non")
        self.assertContains(response, "F04 ancien")
        self.assertContains(response, "F04 courant")
        self.assertContains(response, "F04 brouillon")
        for version in (v1, v2, v3):
            url = reverse("operations:subscription-version", args=[version.pk])
            self.assertContains(response, url)
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(self.detail, {}).status_code, 405)
        self.assertEqual(self.client.post(self.url, {}).status_code, 405)

    def test_only_catalogue_authority_admits_reading(self):
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_VIEW,
        ).delete()
        response = self.client.get(reverse("operations:subscriptions"))
        self.assertContains(response, self.url)
        self.assertEqual(self.client.get(self.detail).status_code, 200)
        RolePermission.objects.filter(role=self.mandate.role).delete()
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.get(self.detail).status_code, 403)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(self.detail).status_code, 403)
