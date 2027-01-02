from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from activities.models import Activity
from activities.services import create_activity
from authorization.constants import SystemRoleCode
from authorization.models import Mandate
from organizations.models import TeamMembership, TeamMembershipStatus
from organizations.services import add_or_update_member, create_organization
from subscriptions.entitlements import EffectiveEntitlementResult, resolve_entitlement
from subscriptions.models import FeatureDefinition
from subscriptions.runtime_services import create_entitlement_grant


User = get_user_model()


class SubscriptionDomainEnforcementTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="s3-enforcement-owner", email="s3-enforcement-owner@example.test",
            password="test-only",
        )
        self.member = User.objects.create_user(
            username="s3-enforcement-member", email="s3-enforcement-member@example.test",
            password="test-only",
        )
        self.space = create_organization(creator=self.owner, name="S3 Enforcement Space")

    def result(self, code, *, value, allowed, usage=None):
        return EffectiveEntitlementResult(
            feature_code=code, effective_value=value, sources=(), usage=usage,
            allowed=allowed, reason_code="allowed" if allowed else "limit_reached",
        )

    def test_activity_creation_is_scoped_to_actual_profile_or_space_owner(self):
        seen = []

        def fake_resolve(subject, code):
            seen.append((subject.pk, code))
            return self.result(code, value=False, allowed=False)

        with patch("activities.services.resolve_entitlement", side_effect=fake_resolve):
            with self.assertRaises(ValidationError):
                create_activity(created_by=self.owner, owner_profile=self.owner, title="Denied Personal")
            with self.assertRaises(ValidationError):
                create_activity(created_by=self.owner, space=self.space, title="Denied Space")
        self.assertEqual(seen, [
            (self.owner.pk, "activities.create"),
            (self.space.pk, "activities.create"),
        ])
        self.assertFalse(Activity.objects.filter(title__startswith="Denied").exists())

    def grant_team_limit(self, value):
        return create_entitlement_grant(
            feature=FeatureDefinition.objects.get(code="team.members"),
            value=value, reason="Synthetic domain enforcement", space=self.space,
        )

    def test_team_limit_blocks_new_member_without_creating_mandate(self):
        self.grant_team_limit(1)
        limit = resolve_entitlement(self.space, "team.members")
        self.assertEqual(limit.effective_value, 1)
        self.assertEqual(limit.usage, 1)
        self.assertFalse(limit.allowed)
        with self.assertRaises(ValidationError):
            add_or_update_member(
                organization=self.space, actor=self.owner, user=self.member,
                role=SystemRoleCode.SPACE_ADMIN,
            )
        self.assertFalse(TeamMembership.objects.filter(
            team__organization=self.space, user=self.member,
            status=TeamMembershipStatus.ACTIVE,
        ).exists())
        self.assertFalse(Mandate.objects.filter(
            space=self.space, profile=self.member,
        ).exists())

    def test_team_limit_does_not_block_existing_member_responsibility_change(self):
        self.grant_team_limit(2)
        first = add_or_update_member(
            organization=self.space, actor=self.owner, user=self.member,
            role=SystemRoleCode.FINANCE,
        )
        limit = resolve_entitlement(self.space, "team.members")
        self.assertEqual(limit.effective_value, 2)
        self.assertEqual(limit.usage, 2)
        self.assertFalse(limit.allowed)
        # Patch where the owner actually looks up the resolver, not the
        # former redundant call in organizations.services.
        with patch("organizations.team_entitlement.resolve_entitlement", wraps=resolve_entitlement) as gate:
            second = add_or_update_member(
                organization=self.space, actor=self.owner, user=self.member,
                role=SystemRoleCode.SPACE_ADMIN,
            )
        gate.assert_not_called()
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(resolve_entitlement(self.space, "team.members").usage, 2)

    def test_unconfigured_team_limit_preserves_existing_base_behavior(self):
        self.assertIsNone(resolve_entitlement(self.space, "team.members").effective_value)
        membership = add_or_update_member(
            organization=self.space, actor=self.owner, user=self.member,
            role=SystemRoleCode.SPACE_ADMIN,
        )
        self.assertEqual(membership.status, TeamMembershipStatus.ACTIVE)
