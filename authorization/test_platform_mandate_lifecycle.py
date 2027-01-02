"""Platform authorization lifecycle coverage for the trusted owner boundary.

This is not a new operator delegation workflow or a new permission system.
"""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from authorization.constants import SystemRoleCode
from authorization.models import AuthorityScope, Mandate, MandateStatus
from authorization.platform_services import grant_platform_role
from authorization.services import get_system_role, revoke_mandate
from core.platform_presentation import platform_modules_for


class PlatformMandateLifecycleTests(TestCase):
    def setUp(self):
        self.actor = get_user_model().objects.create_user(
            username="platform-lifecycle-probe",
            email="platform-lifecycle-probe@example.test",
            password="fixture-only",
        )
        self.grantor = get_user_model().objects.create_user(
            username="platform-lifecycle-grantor",
            email="platform-lifecycle-grantor@example.test",
            password="fixture-only",
        )

    def test_trusted_grant_is_idempotent_and_preserves_provenance(self):
        role = SystemRoleCode.OPPORTUNITY_CURATOR
        first = grant_platform_role(
            profile=self.actor, role=role,
            granted_by=self.grantor, source="fixture-first",
        )
        repeated = grant_platform_role(
            profile=self.actor, role=role,
            granted_by=self.grantor, source="fixture-repeat",
        )
        self.assertEqual(first.pk, repeated.pk)
        self.assertEqual(repeated.source, "fixture-first")
        self.assertEqual(repeated.granted_by_id, self.grantor.pk)
        self.assertEqual(
            Mandate.objects.filter(
                profile=self.actor, scope_type=AuthorityScope.PLATFORM,
                status=MandateStatus.ACTIVE,
            ).count(),
            1,
        )
        self.assertEqual(
            {module["key"] for module in platform_modules_for(self.actor)},
            {"opportunity_curation"},
        )

    def test_revocation_closes_authority_and_explicit_regrant_is_distinct(self):
        old = grant_platform_role(
            profile=self.actor, role=SystemRoleCode.OPPORTUNITY_CURATOR,
            granted_by=self.grantor, source="fixture-first",
        )
        revoke_mandate(mandate=old, actor=self.grantor)
        old.refresh_from_db()
        self.assertEqual(old.status, MandateStatus.REVOKED)
        self.assertIsNotNone(old.revoked_at)
        self.assertEqual(platform_modules_for(self.actor), [])
        self.client.force_login(self.actor)
        self.assertEqual(self.client.get("/api/v1/platform/capabilities/").status_code, 403)
        new = grant_platform_role(
            profile=self.actor, role=SystemRoleCode.OPPORTUNITY_CURATOR,
            granted_by=self.grantor, source="fixture-regrant",
        )
        self.assertNotEqual(old.pk, new.pk)
        old.refresh_from_db()
        self.assertEqual(old.status, MandateStatus.REVOKED)
        self.assertEqual(self.client.get("/api/v1/platform/capabilities/").status_code, 200)

    def test_non_platform_system_role_is_rejected_without_grant(self):
        role = get_system_role(SystemRoleCode.FINANCE)
        with self.assertRaises(ValidationError):
            grant_platform_role(
                profile=self.actor, role=role,
                granted_by=self.grantor, source="fixture-refusal",
            )
        self.assertFalse(Mandate.objects.filter(profile=self.actor).exists())
        self.assertEqual(platform_modules_for(self.actor), [])
