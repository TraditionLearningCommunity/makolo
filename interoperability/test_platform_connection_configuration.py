"""F07: known local impossibility must not be presented as usable service."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from intelligence.capabilities import IntelligenceCapability
from intelligence.models import (IntelligenceRoute, ProviderConnection, ProviderCredential,
    ProviderHealth, ProviderProtocol, ProviderScope)


class PlatformConnectionConfigurationTests(TestCase):
    api = "/api/v1/platform/interoperability/"

    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="f07-config-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)

    def make(self, name, protocol=ProviderProtocol.TAVILY_SEARCH, capabilities=("web_research",),
             credential=False, model="", enabled=True, checked=None, health=ProviderHealth.HEALTHY,
             scope=ProviderScope.PLATFORM, profile=None):
        row = ProviderConnection.objects.create(name=name, protocol=protocol,
            base_url="https://private-owner-url.example.test", default_model=model, scope=scope,
            enabled=enabled, health_status=health, last_checked_at=checked, profile=profile)
        for kind in capabilities:
            IntelligenceRoute.objects.create(connection=row, capability=kind, enabled=True)
        if credential:
            ProviderCredential.objects.create(connection=row, encrypted_secret="ciphertext-not-to-read",
                                             key_hint="hint-not-to-read")
        return row

    def rows(self):
        response = self.client.get(self.api)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        return {row["id"]: row for row in response.json()["connections"]}

    def test_known_impossibilities_and_partial_configuration_are_distinct(self):
        missing = self.make("Sans credential")
        unsupported = self.make("Route non prise en charge", capabilities=("text_generate",), credential=True)
        deficient_model = self.make("Modèle absent", protocol=ProviderProtocol.OPENAI_COMPATIBLE,
                                    capabilities=("text_generate",), credential=True)
        partial = self.make("Compatibilité partielle", capabilities=("web_research", "text_generate"), credential=True)
        ready = self.make("Configuration candidate", credential=True, checked=timezone.now())
        disabled = self.make("Configuration désactivée", credential=True, enabled=False)
        unavailable = self.make("Santé indisponible", credential=True, health=ProviderHealth.INVALID_CREDENTIALS)
        no_routes = self.make("Aucune route", capabilities=(), credential=True)
        rows = self.rows()
        for item in (missing, unsupported, deficient_model, disabled, unavailable, no_routes):
            self.assertFalse(rows[str(item.pk)]["usable"], item.name)
            self.assertFalse(rows[str(item.pk)]["permissions"]["use"])
            self.assertTrue(rows[str(item.pk)]["permissions"]["manage"])
            self.assertTrue(rows[str(item.pk)]["connected"])
        self.assertFalse(rows[str(missing.pk)]["configuration_observation"]["credential_present"])
        self.assertEqual(rows[str(unsupported.pk)]["configuration_observation"]["unsupported_route_count"], 1)
        self.assertEqual(rows[str(deficient_model.pk)]["configuration_observation"]["incomplete_route_count"], 1)
        self.assertEqual(rows[str(partial.pk)]["configuration_observation"]["state"], "partial")
        self.assertEqual(rows[str(partial.pk)]["configuration_observation"]["compatible_capabilities"],
                         [IntelligenceCapability.WEB_RESEARCH.value])
        self.assertTrue(rows[str(partial.pk)]["usable"])
        self.assertTrue(rows[str(ready.pk)]["usable"])
        self.assertEqual(rows[str(ready.pk)]["configuration_observation"]["state"], "candidate")
        self.assertIsNotNone(rows[str(ready.pk)]["configuration_observation"]["last_checked_at"])
        self.assertIsNone(rows[str(partial.pk)]["configuration_observation"]["last_checked_at"])

    def test_observation_tracks_existing_configuration_changes_without_a_probe(self):
        candidate = self.make("Route avec modèle explicite", protocol=ProviderProtocol.OPENAI_COMPATIBLE,
            capabilities=("text_generate",), credential=True)
        route = candidate.routes.get()
        route.model = "route-model-must-not-project"
        route.save(update_fields=["model", "updated_at"])
        row = self.rows()[str(candidate.pk)]
        self.assertTrue(row["usable"])
        self.assertEqual(row["configuration_observation"]["compatible_capabilities"], ["text_generate"])
        self.assertNotIn("route-model-must-not-project", str(row))
        before = candidate.updated_at
        ProviderCredential.objects.filter(connection=candidate).delete()
        row = self.rows()[str(candidate.pk)]
        self.assertFalse(row["usable"])
        self.assertFalse(row["configuration_observation"]["credential_present"])
        candidate.refresh_from_db()
        self.assertEqual(candidate.updated_at, before)
        self.assertEqual(candidate.health_status, ProviderHealth.HEALTHY)
        self.assertIsNone(candidate.last_checked_at)

    def test_projection_never_reads_credential_material_or_calls_provider(self):
        other_profile, _ = UserProfile.objects.get_or_create(user=self.operator)
        own = self.make("Global de recette", credential=True,
                       protocol=ProviderProtocol.OPENAI_COMPATIBLE, capabilities=("text_generate",),
                       model="confidential-model")
        private = self.make("Connexion personnelle non projetée", credential=True,
                           scope=ProviderScope.PROFILE, profile=other_profile)
        with patch("intelligence.credentials.get_provider_secret") as decrypt, \
             patch("intelligence.runtime.get_provider_secret") as runtime_decrypt, \
             patch("intelligence.provider_factory.build_configured_provider") as build, \
             patch("intelligence.health.test_provider_connection") as probe:
            with CaptureQueriesContext(connection) as captured:
                rows = self.rows()
                response = self.client.get(reverse("platform_web:interoperability"))
            decrypt.assert_not_called()
            runtime_decrypt.assert_not_called()
            build.assert_not_called()
            probe.assert_not_called()
        self.assertEqual(set(rows), {str(own.pk)})
        self.assertNotIn(str(private.pk), rows)
        self.assertContains(response, "Configuration locale")
        self.assertContains(response, "Contrôle externe non confirmé")
        self.assertNotContains(response, "Connexion personnelle non projetée")
        for marker in ("ciphertext-not-to-read", "hint-not-to-read", "private-owner-url.example.test",
                       "confidential-model"):
            self.assertNotContains(response, marker)
            self.assertNotIn(marker, str(rows))
        for query in captured:
            if "intelligence_providercredential" in query["sql"].lower():
                self.assertNotIn("encrypted_secret", query["sql"].lower())
                self.assertNotIn("key_hint", query["sql"].lower())
        personal = self.client.get("/api/v1/me/interoperability/").json()["connections"]
        self.assertEqual({item["id"] for item in personal}, {str(private.pk)})
        self.assertNotIn("configuration_observation", personal[0])
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(self.api).status_code, 403)
