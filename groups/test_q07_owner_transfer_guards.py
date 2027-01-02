from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from unittest import skipUnless
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from authorization.constants import SystemRoleCode
from authorization.models import Mandate, MandateStatus
from authorization.services import grant_group_role
from groups.services import create_group, transfer_personal_group_ownership


class OwnerTransferGuardTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="q07-guard-owner", password="Synthetic!")
        self.target = User.objects.create_user(username="q07-guard-target", password="Synthetic!")
        self.group = create_group(actor=self.owner, name="Guard Group")

    def _assert_original_owner(self):
        self.group.refresh_from_db()
        self.assertEqual(self.group.owner_profile_id, self.owner.pk)
        self.assertTrue(Mandate.objects.get(
            group=self.group, profile=self.owner, role__code=SystemRoleCode.GROUP_OWNER,
        ).is_current())

    def test_expired_active_recipient_mandate_must_not_become_owner(self):
        recipient_mandate = grant_group_role(profile=self.target, group=self.group,
            role=SystemRoleCode.GROUP_OWNER, granted_by=self.owner)
        recipient_mandate.valid_until = timezone.now() - timedelta(seconds=1)
        recipient_mandate.save(update_fields=["valid_until", "updated_at"])
        with self.assertRaises(ValidationError):
            transfer_personal_group_ownership(actor=self.owner, group=self.group, new_owner=self.target)
        self._assert_original_owner()
        recipient_mandate.refresh_from_db()
        self.assertFalse(recipient_mandate.is_current())
        self.assertEqual(recipient_mandate.status, MandateStatus.ACTIVE)

    def test_stale_active_recipient_object_does_not_bypass_inactive_account(self):
        get_user_model().objects.filter(pk=self.target.pk).update(is_active=False)
        with self.assertRaises(ValidationError):
            transfer_personal_group_ownership(actor=self.owner, group=self.group, new_owner=self.target)
        self._assert_original_owner()
        self.assertFalse(Mandate.objects.filter(group=self.group, profile=self.target).exists())



@skipUnless(connection.vendor == "postgresql", "PostgreSQL owner/account lock qualification")
class ConcurrentOwnerTransferGuardTests(TransactionTestCase):
    serialized_rollback = True

    def test_recipient_deactivation_and_transfer_share_account_lock(self):
        User = get_user_model()
        owner = User.objects.create_user(username="race-handoff-owner", password="Synthetic!")
        target = User.objects.create_user(username="race-handoff-target", password="Synthetic!")
        group = create_group(actor=owner, name="Race Guard Group")
        ready = Event()
        worker = {}

        def transfer():
            close_old_connections()
            try:
                actor = User.objects.get(pk=owner.pk)
                recipient = User.objects.get(pk=target.pk)
                with connection.cursor() as cursor:
                    cursor.execute("select pg_backend_pid()")
                    worker["pid"] = cursor.fetchone()[0]
                ready.set()
                try:
                    transfer_personal_group_ownership(actor=actor, group=group, new_owner=recipient)
                except ValidationError:
                    return "refused"
                return "transferred"
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=1) as executor:
            with transaction.atomic():
                locked = User.objects.select_for_update().get(pk=target.pk)
                with connection.cursor() as cursor:
                    cursor.execute("select pg_backend_pid()")
                    blocker = cursor.fetchone()[0]
                future = executor.submit(transfer)
                self.assertTrue(ready.wait(5))
                deadline = monotonic() + 8
                observed = False
                while monotonic() < deadline:
                    with connection.cursor() as cursor:
                        cursor.execute("select pg_blocking_pids(%s)", [worker["pid"]])
                        blockers = cursor.fetchone()[0]
                    if blocker in blockers:
                        observed = True
                        break
                    sleep(0.02)
                self.assertTrue(observed, "Ownership transfer must wait for recipient account lock")
                locked.is_active = False
                locked.save(update_fields=["is_active"])
            self.assertEqual(future.result(timeout=15), "refused")
        group.refresh_from_db()
        self.assertEqual(group.owner_profile_id, owner.pk)
        self.assertFalse(Mandate.objects.filter(group=group, profile=target).exists())
