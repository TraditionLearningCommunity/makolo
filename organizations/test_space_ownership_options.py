"""Explicit owner choices and exact ownership receipts, synthetic fixtures only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import Mandate, MandateStatus
from authorization.services import can, grant_space_role
from operations.models import OperationsAuditLog
from organizations.models import TeamMembership, TeamMembershipStatus
from organizations.services import add_or_update_member, create_organization
from organizations.team_responsibilities import transfer_space_ownership

User = get_user_model()


class OwnershipOptionsTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="gov-owner")
        self.member = User.objects.create_user(username="gov-member")
        self.admin = User.objects.create_user(username="gov-admin")
        self.space = create_organization(creator=self.owner, name="Ownership options")
        self.target = add_or_update_member(
            organization=self.space, actor=self.owner, user=self.member,
            role=SystemRoleCode.FINANCE,
        )
        self.admin_membership = add_or_update_member(
            organization=self.space, actor=self.owner, user=self.admin,
            role=SystemRoleCode.SPACE_ADMIN,
        )
        self.url = reverse("organizations_api:workspace-ownership-transfer",
                           kwargs={"slug": self.space.slug})
        self.client.force_login(self.owner)

    def send(self, membership=None, target_owner=False, relinquish=False, **changes):
        membership = membership or self.target
        data = {
            "target_membership_id": str(membership.pk),
            "expected_target_profile_id": str(membership.user_id),
            "expected_target_owner": target_owner,
            "relinquish_current_owner": relinquish,
        }
        data.update(changes)
        return self.client.post(self.url, data, content_type="application/json")

    def test_options_owner_exact_modes_and_noncurrent_targets(self):
        coowner = User.objects.create_user(username="gov-coowner")
        expired = User.objects.create_user(username="gov-expired")
        inactive = User.objects.create_user(username="gov-inactive", is_active=False)
        team = self.space.teams.get(is_default=True)
        for user in (coowner, expired, inactive):
            TeamMembership.objects.create(team=team, user=user, status=TeamMembershipStatus.ACTIVE)
        grant_space_role(profile=coowner, space=self.space, role=SystemRoleCode.SPACE_OWNER,
                         granted_by=self.owner)
        old = grant_space_role(profile=expired, space=self.space, role=SystemRoleCode.SPACE_OWNER,
                               granted_by=self.owner)
        old.valid_until = timezone.now() - timedelta(seconds=1)
        old.save(update_fields=["valid_until", "updated_at"])
        count = Mandate.objects.filter(space=self.space).count()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(response.json()["space_id"], str(self.space.pk))
        rows = {row["profile"]["id"]: row for row in response.json()["candidates"]}
        self.assertNotIn(str(self.owner.pk), rows)
        self.assertNotIn(str(expired.pk), rows)
        self.assertNotIn(str(inactive.pk), rows)
        self.assertTrue(rows[str(self.member.pk)]["can_add_coowner"])
        self.assertTrue(rows[str(self.member.pk)]["can_transmit"])
        self.assertFalse(rows[str(coowner.pk)]["can_add_coowner"])
        self.assertTrue(rows[str(coowner.pk)]["can_transmit"])
        self.assertEqual(Mandate.objects.filter(space=self.space).count(), count)
        self.client.force_login(self.admin)
        denied = self.client.get(self.url)
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied["Cache-Control"], "private, no-store")

    def test_appointment_then_transmission_with_exact_effect_and_replay_rejected(self):
        grant_space_role(profile=self.owner, space=self.space, role=SystemRoleCode.FINANCE,
                         granted_by=self.owner)
        response = self.send()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["ownership_change"], {
            "space_id": str(self.space.pk),
            "actor_profile_id": str(self.owner.pk),
            "target_membership_id": str(self.target.pk),
            "target_profile_id": str(self.member.pk),
            "kind": "coowner_added", "actor_relinquished": False,
        })
        self.assertTrue(can(self.owner, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))
        self.assertTrue(can(self.member, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))
        self.assertEqual(self.send().status_code, 400)  # stale confirmed state, no second grant
        self.assertEqual(Mandate.objects.filter(
            space=self.space, profile=self.member, role__code=SystemRoleCode.SPACE_OWNER,
            status=MandateStatus.ACTIVE,
        ).count(), 1)
        response = self.send(target_owner=True, relinquish=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["ownership_change"]["kind"], "ownership_transmitted")
        self.assertTrue(response.json()["ownership_change"]["actor_relinquished"])
        self.assertFalse(can(self.owner, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))
        self.assertTrue(can(self.member, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))
        self.assertTrue(can(self.member, PermissionCode.FINANCE_VIEW, self.space))
        self.assertTrue(can(self.owner, PermissionCode.FINANCE_VIEW, self.space))
        self.assertEqual(self.send(target_owner=True, relinquish=True).status_code, 403)

    def test_legacy_appointment_replay_does_not_create_a_second_effect(self):
        audit = OperationsAuditLog.objects.filter(
            target_id=str(self.space.pk), action="organization.ownership_transferred",
        )
        before = audit.count()
        data = {
            "target_membership_id": str(self.target.pk),
            "relinquish_current_owner": False,
        }
        first = self.client.post(self.url, data, content_type="application/json")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["ownership_change"]["kind"], "coowner_added")
        self.assertEqual(self.client.post(
            self.url, data, content_type="application/json",
        ).status_code, 400)
        self.assertEqual(audit.count(), before + 1)
        self.assertEqual(Mandate.objects.filter(
            space=self.space, profile=self.member, role__code=SystemRoleCode.SPACE_OWNER,
            status=MandateStatus.ACTIVE,
        ).count(), 1)

    def test_expired_actor_admin_preserves_owner_and_rejects_whole_transmission(self):
        expired = grant_space_role(
            profile=self.owner, space=self.space, role=SystemRoleCode.SPACE_ADMIN,
            granted_by=self.owner,
        )
        expired.valid_until = timezone.now() - timedelta(seconds=1)
        expired.save(update_fields=["valid_until", "updated_at"])
        audit = OperationsAuditLog.objects.filter(
            target_id=str(self.space.pk), action="organization.ownership_transferred",
        )
        before = audit.count()
        rows = self.client.get(self.url).json()["candidates"]
        candidate = next(row for row in rows if row["membership_id"] == str(self.target.pk))
        self.assertTrue(candidate["can_add_coowner"])
        self.assertFalse(candidate["can_transmit"])
        response = self.send(relinquish=True)
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("ownership_change", response.json())
        self.assertTrue(can(self.owner, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))
        self.assertFalse(can(self.member, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))
        self.assertFalse(Mandate.objects.filter(
            space=self.space, profile=self.member, role__code=SystemRoleCode.SPACE_OWNER,
        ).exists())
        self.assertEqual(audit.count(), before)

        # The distinct appointment remains legitimate and does not renew Admin.
        self.assertEqual(self.send().status_code, 200)
        self.assertEqual(self.send(target_owner=True, relinquish=True).status_code, 400)
        self.assertTrue(can(self.owner, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))
        self.assertTrue(can(self.member, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))
        self.assertEqual(audit.count(), before + 1)
        expired.refresh_from_db()
        self.assertFalse(expired.is_current())
        self.assertEqual(expired.status, MandateStatus.ACTIVE)
        self.assertIsNotNone(expired.valid_until)

    def test_crossed_target_self_and_inactive_after_selection_do_not_mutate(self):
        owner_row = TeamMembership.objects.get(
            team__organization=self.space, team__is_default=True, user=self.owner,
        )
        before = Mandate.objects.filter(space=self.space, status=MandateStatus.ACTIVE).count()
        self.assertEqual(self.send(owner_row, target_owner=True).status_code, 400)
        self.assertEqual(self.send(expected_target_profile_id=str(self.admin.pk)).status_code, 400)
        other = create_organization(creator=self.owner, name="Other ownership space")
        foreign = add_or_update_member(organization=other, actor=self.owner,
                                       user=self.member, role=SystemRoleCode.FINANCE)
        self.assertEqual(self.send(foreign).status_code, 404)
        # A previously visible target may cease to be an active collaborator.
        self.target.status = TeamMembershipStatus.INACTIVE
        self.target.save(update_fields=["status"])
        self.assertEqual(self.send().status_code, 400)
        self.assertEqual(Mandate.objects.filter(space=self.space,
            status=MandateStatus.ACTIVE).count(), before)
        self.assertTrue(can(self.owner, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))


    def test_web_transmission_uses_the_same_owner_candidate_and_confirmation_state(self):
        url = reverse("organizations:member-responsibilities", kwargs={
            "slug": self.space.slug, "membership_id": self.target.pk,
        })
        response = self.client.get(url)
        self.assertContains(response, "Transmettre mon rôle de propriétaire")
        self.assertContains(response, 'name="expected_target_owner" value="false"')
        self.assertContains(response, 'name="expected_target_profile_id"')
        grant_space_role(profile=self.member, space=self.space, role=SystemRoleCode.SPACE_OWNER,
                         granted_by=self.owner)
        # A concurrent appointment changes the explicit confirmation state.
        self.client.post(url, {
            "action": "ownership-transfer",
            "expected_target_profile_id": str(self.member.pk),
            "expected_target_owner": "false",
        })
        self.assertTrue(can(self.owner, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))
        response = self.client.get(url)
        self.assertContains(response, 'name="expected_target_owner" value="true"')
        self.client.post(url, {
            "action": "ownership-transfer",
            "expected_target_profile_id": str(self.member.pk),
            "expected_target_owner": "true",
        })
        self.assertFalse(can(self.owner, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))
        self.assertTrue(can(self.member, PermissionCode.SPACE_OWNERSHIP_MANAGE, self.space))


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row-level locking")
class OwnershipConcurrentAppointmentTests(TransactionTestCase):
    def test_two_appointments_prepared_from_same_target_state_have_one_effect(self):
        owner = User.objects.create_user(username="gov-concurrent-owner")
        target = User.objects.create_user(username="gov-concurrent-target")
        space = create_organization(creator=owner, name="Concurrent ownership")
        member = add_or_update_member(organization=space, actor=owner,
                                     user=target, role=SystemRoleCode.FINANCE)
        barrier = Barrier(2)

        def attempt():
            close_old_connections()
            try:
                actor = User.objects.get(pk=owner.pk)
                membership = TeamMembership.objects.select_related("team__organization", "user").get(pk=member.pk)
                barrier.wait(timeout=10)
                transfer_space_ownership(membership=membership, actor=actor,
                    relinquish_current_owner=False, expected_target_owner=False,
                    expected_target_profile_id=target.pk)
                return "confirmed"
            except ValidationError:
                return "changed"
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(lambda _: attempt(), range(2)))
        self.assertCountEqual(outcomes, ["confirmed", "changed"])
        self.assertEqual(Mandate.objects.filter(space=space, profile=target,
            role__code=SystemRoleCode.SPACE_OWNER, status=MandateStatus.ACTIVE).count(), 1)
        self.assertTrue(can(owner, PermissionCode.SPACE_OWNERSHIP_MANAGE, space))
