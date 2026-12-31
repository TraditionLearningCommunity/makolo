"""Grant-only operator follows the existing owner's grant authority."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from subscriptions.contracts import FeatureEnforcementPolicy, FeatureValueType
from subscriptions.models import FeatureDefinition
from subscriptions.security_services import create_entitlement_grant_for_actor


class SubscriptionGrantQueueTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model()
        cls.subject = user.objects.create_user(username="grant-queue-subject", email="not-in-grant-queue@example.test")
        cls.operator = user.objects.create_user(username="grant-queue-operator")
        cls.mandate = grant_platform_role(profile=cls.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        cls.feature = FeatureDefinition.objects.create(
            code="grant.queue.fixture", name="Droit exceptionnel synthétique", domain="subscriptions",
            value_type=FeatureValueType.BOOLEAN, supports_profile=True, supports_space=False,
            aggregation_strategy="BOOLEAN_OR", enforcement_policy=FeatureEnforcementPolicy.FEATURE_GATE,
        )
        cls.grant = create_entitlement_grant_for_actor(
            actor=cls.operator, feature=cls.feature, value=True, reason="Attribution synthétique", profile=cls.subject,
        )

    def test_grant_only_operator_can_find_and_revoke_existing_grant(self):
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE,
        ).delete()
        self.client.force_login(self.operator)
        queue_url = reverse("operations:subscription-grants")
        detail_url = reverse("operations:subscription-grant-detail", args=[self.grant.pk])
        hub = self.client.get(reverse("operations:subscriptions"))
        self.assertContains(hub, queue_url)
        queue = self.client.get(queue_url)
        self.assertContains(queue, detail_url)
        self.assertIn("no-store", queue["Cache-Control"])
        self.assertNotContains(queue, self.subject.email)
        self.assertEqual(self.client.get(reverse("operations:subscription-support")).status_code, 403)
        detail = self.client.get(detail_url)
        self.assertContains(detail, self.feature.name)
        self.assertNotContains(detail, self.subject.email)
        payload = {"reason": "Retrait synthétique", "confirm": "1",
                   "version_token": detail.context["grant"].updated_at.isoformat()}
        self.assertRedirects(self.client.post(detail_url, payload), detail_url)
        self.grant.refresh_from_db()
        self.assertIsNotNone(self.grant.revoked_at)
        self.assertEqual(self.grant.revoked_by_id, self.operator.pk)
        self.assertEqual(self.grant.revocation_reason, payload["reason"])
        self.assertEqual(self.client.post(detail_url, payload).status_code, 409)
        self.assertNotContains(self.client.get(queue_url), detail_url)
        self.assertContains(self.client.get(queue_url, {"scope": "revoked"}), detail_url)

    def test_revocation_of_operator_mandate_prevents_further_grant_work(self):
        self.client.force_login(self.operator)
        queue_url = reverse("operations:subscription-grants")
        self.assertContains(self.client.get(queue_url), self.feature.name)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(queue_url).status_code, 403)
        self.grant.refresh_from_db()
        self.assertIsNone(self.grant.revoked_at)
