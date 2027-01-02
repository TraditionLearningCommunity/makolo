"""F1: real operator self-inspection uses existing authorization only."""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PLATFORM_PERMISSION_CODES, SystemRoleCode
from authorization.models import AuthorityScope, Mandate, MandateStatus, Permission
from authorization.platform_authority import own_platform_authority
from authorization.platform_services import grant_platform_role
from authorization.services import effective_permission_codes, get_system_role, grant_space_role, revoke_mandate
from organizations.models import Organization


class PlatformOwnAuthorityTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.curator = user_model.objects.create_user(
            username="authority-curator", first_name="Camille", last_name="Curateur",
            email="curator-private@example.test", password="fixture-only",
        )
        self.administrator = user_model.objects.create_user(
            username="authority-admin", first_name="Administrateur", last_name="Synthétique",
            email="administrator-private@example.test", password="fixture-only",
        )
        self.other = user_model.objects.create_user(
            username="authority-other", first_name="Autre", last_name="Opérateur",
            email="other-private@example.test", password="fixture-only",
        )
        self.staff = user_model.objects.create_user(
            username="authority-staff-only", password="fixture-only", is_staff=True,
        )
        self.curator_role = get_system_role(SystemRoleCode.OPPORTUNITY_CURATOR,
                                            scope_type=AuthorityScope.PLATFORM)
        self.admin_role = get_system_role(SystemRoleCode.PLATFORM_ADMIN,
                                          scope_type=AuthorityScope.PLATFORM)
        self.grant = grant_platform_role(
            profile=self.curator, role=self.curator_role,
            granted_by=self.administrator, source="platform-service",
        )
        grant_platform_role(profile=self.other, role=self.admin_role,
                            granted_by=self.administrator)
        self.url = reverse("platform_web:self-authority")

    def test_entry_uses_own_current_role_and_effective_permissions(self):
        self.client.force_login(self.curator)
        home = self.client.get(reverse("platform_web:home"))
        self.assertContains(home, 'href="' + self.url + '"')
        response = self.client.get(self.url)
        self.assertContains(response, "Mes responsabilités")
        self.assertContains(response, "Curateur des opportunités")
        self.assertContains(response, "Camille Curateur")
        self.assertContains(response, "Administrateur Synthétique")
        self.assertContains(response, "@authority-admin")
        self.assertContains(response, "Attribution par le service d’autorité")
        self.assertContains(response, "Sans date de fin enregistrée")
        self.assertContains(response, 'aria-label="Tableau des mandats en vigueur"')
        self.assertContains(response, "Fusionner les opportunités")
        self.assertNotContains(response, "Autre Opérateur")
        self.assertNotContains(response, "curator-private@example.test")
        self.assertNotContains(response, "administrator-private@example.test")
        self.assertNotContains(response, "Administrer les capacités métier Makolo")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(len(response.context["authority"]["effective_permissions"]),
            len(effective_permission_codes(self.curator) & PLATFORM_PERMISSION_CODES))

    def test_history_distinguishes_current_future_revoked_and_suspended(self):
        at = timezone.now()
        self.grant.valid_until = at + timedelta(days=5)
        self.grant.save(update_fields=["valid_until", "updated_at"])
        Mandate.objects.create(
            profile=self.curator, role=self.curator_role, scope_type=AuthorityScope.PLATFORM,
            status=MandateStatus.REVOKED, revoked_at=at - timedelta(days=1),
            source="staff-backfill",
        )
        Mandate.objects.create(
            profile=self.curator, role=self.admin_role, scope_type=AuthorityScope.PLATFORM,
            status=MandateStatus.ACTIVE, valid_from=at + timedelta(days=2),
            valid_until=at + timedelta(days=10), source="unqualified",
        )
        Mandate.objects.create(
            profile=self.curator, role=self.admin_role, scope_type=AuthorityScope.PLATFORM,
            status=MandateStatus.SUSPENDED,
        )
        workspace = Organization.objects.create(name="Espace synthétique séparé", created_by=self.curator)
        grant_space_role(profile=self.curator, space=workspace, role=SystemRoleCode.SPACE_OWNER)
        self.client.force_login(self.curator)
        response = self.client.get(self.url)
        projection = response.context["authority"]
        self.assertEqual(len(projection["current_mandates"]), 1)
        self.assertEqual(projection["current_mandates"][0]["state"], "En vigueur")
        self.assertEqual(projection["current_mandates"][0]["valid_until"], self.grant.valid_until)
        self.assertEqual(
            {row["state"] for row in projection["history"]},
            {"Révoqué", "Pas encore en vigueur", "Suspendu"},
        )
        self.assertContains(response, "Reprise historique des autorités")
        self.assertContains(response, "Origine enregistrée, non qualifiée")
        self.assertNotContains(response, workspace.name)

    def test_expired_mandate_does_not_supply_rights(self):
        at = timezone.now()
        self.grant.valid_from = at - timedelta(days=2)
        self.grant.valid_until = at - timedelta(days=1)
        self.grant.save(update_fields=["valid_from", "valid_until", "updated_at"])
        self.client.force_login(self.curator)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        grant_platform_role(profile=self.curator, role=self.admin_role,
                            granted_by=self.administrator)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["authority"]["history"][0]["state"], "Échu")
        self.assertEqual(response.context["authority"]["current_mandates"][0]["role"],
                         self.admin_role.name)

    def test_history_is_paginated_and_reads_do_not_write(self):
        at = timezone.now()
        Mandate.objects.bulk_create([
            Mandate(profile=self.curator, role=self.curator_role,
                    scope_type=AuthorityScope.PLATFORM, status=MandateStatus.REVOKED,
                    revoked_at=at, granted_at=at - timedelta(days=i+1))
            for i in range(23)
        ])
        before = list(Mandate.objects.filter(profile=self.curator).order_by("pk").values_list(
            "pk", "status", "revoked_at", "source", "updated_at",
        ))
        self.client.force_login(self.curator)
        first = self.client.get(self.url)
        second = self.client.get(self.url, {"historique": 2})
        self.assertEqual(len(first.context["authority"]["history"]), 20)
        self.assertEqual(len(second.context["authority"]["history"]), 3)
        self.assertContains(first, "Page suivante")
        self.assertContains(second, "Page précédente")
        self.assertEqual(self.client.post(self.url).status_code, 405)
        self.assertEqual(before, list(Mandate.objects.filter(profile=self.curator).order_by("pk").values_list(
            "pk", "status", "revoked_at", "source", "updated_at",
        )))

    def test_refusal_and_revocation_remain_owner_driven(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_login(self.curator)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        revoke_mandate(mandate=self.grant, actor=self.administrator)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.grant.refresh_from_db()
        self.assertEqual(self.grant.status, MandateStatus.REVOKED)
        self.assertIsNotNone(self.grant.revoked_at)

    def test_technical_access_is_not_presented_as_a_mandate(self):
        technician = get_user_model().objects.create_superuser(
            username="authority-technician", email="tech-private@example.test",
            password="fixture-only",
        )
        self.client.force_login(technician)
        response = self.client.get(self.url)
        self.assertContains(response, "accès technique exceptionnel")
        self.assertContains(response, "Aucun mandat Platform en vigueur")
        self.assertEqual(response.context["authority"]["current_mandates"], [])
        self.assertEqual(Mandate.objects.filter(profile=technician).count(), 0)
        self.assertNotContains(response, "Autre Opérateur")

    def test_inactive_permission_not_in_the_effective_projection(self):
        label = "Fusionner les opportunités"
        self.assertIn(label, own_platform_authority(self.curator)["effective_permissions"])
        Permission.objects.filter(code="opportunities.merge").update(is_active=False)
        self.assertNotIn(label, own_platform_authority(self.curator)["effective_permissions"])
