from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import Mandate
from authorization.services import can, grant_space_role
from organizations.models import OrganizationMembership, TeamMembership
from organizations.services import add_or_update_member, create_organization
from organizations.team_responsibilities import transfer_space_ownership


class SpaceOwnerTransferGuardTests(TestCase):
    def test_expired_active_recipient_mandate_cannot_report_transfer_or_legacy_owner(self):
        User = get_user_model()
        actor = User.objects.create_user(username="q07-space-owner", password="Synthetic!")
        target = User.objects.create_user(username="q07-space-target", password="Synthetic!")
        space = create_organization(creator=actor, name="Synthetic Space")
        target_membership = add_or_update_member(organization=space, actor=actor,
            user=target, role=SystemRoleCode.FINANCE)
        expired = grant_space_role(profile=target, space=space, role=SystemRoleCode.SPACE_OWNER,
                                   granted_by=actor)
        expired.valid_until = timezone.now() - timedelta(seconds=1)
        expired.save(update_fields=["valid_until", "updated_at"])
        previous = OrganizationMembership.objects.get(organization=space, user=target).role
        before = list(Mandate.objects.filter(space=space).order_by("pk").values())
        # Without giving up the acting Owner, the underlying last-owner
        # safeguard cannot catch a falsely reported appointment.
        with self.assertRaises(ValidationError):
            transfer_space_ownership(membership=target_membership, actor=actor,
                                     relinquish_current_owner=False)
        expired.refresh_from_db()
        self.assertFalse(expired.is_current())
        self.assertEqual(before, list(Mandate.objects.filter(space=space).order_by("pk").values()))
        self.assertTrue(can(actor, PermissionCode.SPACE_OWNERSHIP_MANAGE, space))
        self.assertFalse(can(target, PermissionCode.SPACE_OWNERSHIP_MANAGE, space))
        self.assertEqual(OrganizationMembership.objects.get(organization=space, user=target).role,
                         previous)
        self.assertTrue(TeamMembership.objects.filter(pk=target_membership.pk).exists())
