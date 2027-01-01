"""Platform owner configuration must not imply remote service availability."""
from unittest.mock import patch

from allauth.socialaccount.models import SocialApp
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate


class PlatformOwnerServiceObservationTests(TestCase):
    api_url = "/api/v1/platform/interoperability/"
    personal_url = "/api/v1/me/interoperability/"

    @classmethod
    def setUpTestData(cls):
        user = get_user_model()
        cls.operator = user.objects.create_user(
            username="owner-service-operator", email="owner-service-operator@test.local",
            password="x",
        )
        cls.other = user.objects.create_user(
            username="owner-service-staff", email="owner-service-staff@test.local",
            password="x", is_staff=True,
        )
        cls.mandate = grant_platform_role(
            profile=cls.operator, role=SystemRoleCode.PLATFORM_ADMIN,
            granted_by=cls.operator,
        )

    def _payload(self):
        response = self.client.get(self.api_url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        return response.json()

    @override_settings(MAKOLO_FIREBASE_PUSH_ENABLED=False)
    def test_observed_config_appears_in_both_platform_surfaces_without_remote_calls(self):
        SocialApp.objects.create(
            provider="google", name="Google synthetic configuration",
            client_id="test-client-do-not-project", secret="test-secret-do-not-project",
        )
        SocialApp.objects.create(
            provider="facebook", name="Facebook incomplete",
            client_id="test-client-incomplete", secret="",
        )
        self.client.force_login(self.operator)
        with patch("notifications.push._firebase_app") as firebase:
            payload = self._payload()
            response = self.client.get(reverse("platform_web:interoperability"))
            firebase.assert_not_called()
        rows = {row["code"]: row for row in payload["owner_services"]}
        self.assertEqual(set(rows), {
            "accounts.google", "accounts.facebook", "accounts.microsoft",
            "accounts.linkedin", "notifications.fcm", "payments.sandbox", "payments.manual",
        })
        self.assertEqual(rows["accounts.google"]["configuration_state"], "configured")
        self.assertEqual(rows["accounts.facebook"]["configuration_state"], "unconfigured")
        self.assertEqual(rows["notifications.fcm"]["configuration_state"], "disabled")
        for row in rows.values():
            self.assertEqual(row["verification_state"], "not_checked")
            self.assertNotIn("usable", row)
            self.assertNotIn("manageable", row)
            self.assertNotIn("published", row)
        for key in ("providers", "actions", "extensions", "webhooks", "connections"):
            self.assertEqual(payload[key], [])
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response.context["interoperability"]["owner_services"], payload["owner_services"])
        self.assertContains(response, "Aucune connexion Platform configurée.")
        self.assertContains(response, "Configuration des services existants")
        self.assertContains(response, "Configuration détectée")
        self.assertContains(response, "Non configuré")
        self.assertContains(response, "Authentification externe non vérifiée")
        self.assertContains(response, "Livraison externe non vérifiée")
        self.assertContains(response, "Aucun catalogue d")
        for marker in ("test-client-do-not-project", "test-secret-do-not-project", "test-client-incomplete"):
            self.assertNotIn(marker, str(payload))
            self.assertNotContains(response, marker)

    @override_settings(MAKOLO_FIREBASE_PUSH_ENABLED=True)
    def test_enabled_push_is_not_a_health_or_delivery_assertion(self):
        self.client.force_login(self.operator)
        with patch("notifications.push._firebase_app") as firebase:
            payload = self._payload()
            firebase.assert_not_called()
        row = next(r for r in payload["owner_services"] if r["code"] == "notifications.fcm")
        self.assertEqual(row["configuration_state"], "enabled")
        self.assertEqual(row["verification_state"], "not_checked")
        self.assertEqual(row["configuration_label"], "Activation demandée")
        self.assertNotIn("health", row)

    def test_accounts_options_reuse_same_owner_evidence_and_config_removal_is_observed(self):
        app = SocialApp.objects.create(
            provider="google", name="Google",
            client_id="test-owner-client", secret="test-owner-secret",
        )
        login = self.client.get(reverse("core:login"))
        self.assertContains(login, "Continuer avec Google")
        self.client.force_login(self.operator)
        row = next(r for r in self._payload()["owner_services"] if r["code"] == "accounts.google")
        self.assertEqual(row["configuration_state"], "configured")

        app.delete()
        row = next(r for r in self._payload()["owner_services"] if r["code"] == "accounts.google")
        self.assertEqual(row["configuration_state"], "unconfigured")
        self.client.logout()
        self.assertNotContains(self.client.get(reverse("core:login")), "Continuer avec Google")

    def test_owner_observations_require_current_platform_authority_and_stay_out_of_profile(self):
        self.client.force_login(self.operator)
        self.assertNotIn("owner_services", self.client.get(self.personal_url).json())
        self.assertEqual(self.client.post(self.api_url).status_code, 405)
        self.assertEqual(self.client.get(self.api_url).status_code, 200)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(self.api_url).status_code, 403)
        self.assertEqual(self.client.get(reverse("platform_web:interoperability")).status_code, 403)

        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.api_url).status_code, 403)
        self.assertEqual(self.client.get(reverse("platform_web:interoperability")).status_code, 403)
