"""Explicit ordinary personal Group transmission, synthetic accounts only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.device_accounts import DEVICE_COOKIE_NAME, _hash_device_key
from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_group_transfer import (
    own_group_transfer_proposals, offered_group_transfers, record_group_transfer_proposal,
    record_group_transfer_acceptance, confirm_group_transmission, own_group_transfer_receipts,
)
from accounts.merge_plan import build_merge_dry_run_plan, record_merge_review_checkpoint
from accounts.models import AccountMergeGroupTransferReceipt, AccountMergeReviewCheckpoint, UserDevice
from authorization.constants import SystemRoleCode
from authorization.models import Mandate, MandateStatus
from authorization.services import grant_group_role, revoke_mandate
from groups.models import Group, GroupMembership, GroupMembershipSource, GroupMembershipStatus
from groups.services import create_group, transfer_personal_group_ownership

PASSWORD = "Synthetic-Q07-Group-Transfer!"
DEVICE = "q07-group-transmission-browser"


def member(group, profile):
    return GroupMembership.objects.create(group=group, profile=profile,
        status=GroupMembershipStatus.ACTIVE, source=GroupMembershipSource.MANUAL)


class GroupTransmissionTests(TestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.source, self.target, self.other = [
            User.objects.create_user(username=f"q07-group-transfer-{name}", password=PASSWORD)
            for name in ("source", "target", "other")]
        for user in (self.source, self.target):
            UserDevice.objects.create(user=user, device_key_hash=_hash_device_key(DEVICE),
                                      device_name="Synthetic browser", device_type="web")
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)
        self.group = create_group(actor=self.source, name="PRIVATE synthetic Group")
        self.membership = member(self.group, self.target)

    def source_choices(self):
        return own_group_transfer_proposals(actor=self.source, request_id=self.req.pk)

    def target_choices(self):
        return offered_group_transfers(actor=self.target, request_id=self.req.pk)

    def propose(self, disposition="offer", group=None, revision=None):
        group = group or self.group
        rev = revision or next(e["revision"] for e in self.source_choices() if e["group_id"] == group.pk)
        return record_group_transfer_proposal(actor=self.source, request_id=self.req.pk,
            group_id=group.pk, revision=rev, disposition=disposition)

    def accept(self, proposal, disposition="accept", revision=None):
        rev = revision or next(e["revision"] for e in self.target_choices() if e["proposal_id"] == proposal.pk)
        return record_group_transfer_acceptance(actor=self.target, request_id=self.req.pk,
            proposal_id=proposal.pk, revision=rev, disposition=disposition)

    def execute(self, proposal, revision=None):
        rev = revision or next(e["execution_revision"] for e in self.source_choices() if e.get("proposal_id") == proposal.pk)
        return confirm_group_transmission(actor=self.source, request_id=self.req.pk, proposal_id=proposal.pk, revision=rev)

    def ownership(self, actor):
        return Mandate.objects.filter(profile=actor, group=self.group, role__code=SystemRoleCode.GROUP_OWNER)

    def plan(self):
        return build_merge_dry_run_plan(actor=self.target, request_id=self.req.pk)

    def test_actual_bilateral_group_owner_transmission_and_receipt_preserves_independent_roles(self):
        independent_source = grant_group_role(profile=self.source, group=self.group,
                                               role=SystemRoleCode.GROUP_MODERATOR, granted_by=self.source)
        independent_target = grant_group_role(profile=self.target, group=self.group,
                                               role=SystemRoleCode.GROUP_ADMIN, granted_by=self.source)
        original = self.ownership(self.source).get()
        proposal = self.propose()
        self.assertFalse(self.ownership(self.target).exists())
        with self.assertRaises(ValidationError):
            self.execute(proposal, revision="early")
        self.accept(proposal)
        with self.assertRaises(PermissionDenied):
            confirm_group_transmission(actor=self.target, request_id=self.req.pk, proposal_id=proposal.pk, revision="forged")
        with self.assertRaises(PermissionDenied):
            record_group_transfer_acceptance(actor=self.source, request_id=self.req.pk, proposal_id=proposal.pk,
                                              revision="forged", disposition="accept")
        self.assertFalse(self.ownership(self.target).exists())
        self.group.refresh_from_db()
        self.assertEqual(self.group.owner_profile_id, self.source.pk)
        token = self.source_choices()[0]["execution_revision"]
        receipt = self.execute(proposal, token)
        self.group.refresh_from_db()
        original.refresh_from_db()
        independent_source.refresh_from_db()
        independent_target.refresh_from_db()
        self.assertEqual(self.group.owner_profile_id, self.target.pk)
        self.assertEqual(receipt.original_owner_mandate_id, original.pk)
        self.assertEqual(receipt.destination_owner_mandate_id, self.ownership(self.target).get().pk)
        self.assertFalse(original.is_current())
        self.assertTrue(independent_source.is_current())
        self.assertTrue(independent_target.is_current())
        self.assertTrue(self.ownership(self.target).get().is_current())
        self.assertEqual(self.execute(proposal, token).pk, receipt.pk)
        self.assertEqual(AccountMergeGroupTransferReceipt.objects.count(), 1)
        with self.assertRaises(ValidationError):
            self.execute(proposal, "forged")
        self.assertEqual(self.source_choices(), [])
        self.assertEqual(self.target_choices(), [])
        for actor in (self.source, self.target):
            rows = own_group_transfer_receipts(actor=actor, request_id=self.req.pk)
            self.assertEqual(len(rows), 1)
            self.assertEqual(set(rows[0]), {"created_at"})
        self.assertFalse(self.plan()["execution_available"])
        self.assertEqual(self.plan()["mutations"], [])

    def test_decline_withdraw_stale_tokens_and_new_group_version(self):
        proposal = self.propose()
        first = self.target_choices()[0]["revision"]
        self.accept(proposal, "decline")
        with self.assertRaises(ValidationError):
            self.execute(proposal, "early")
        with self.assertRaises(ValidationError):
            self.accept(proposal, revision=first)
        self.accept(proposal)
        token = self.source_choices()[0]["execution_revision"]
        self.accept(proposal, "decline")
        with self.assertRaises(ValidationError):
            self.execute(proposal, token)
        self.accept(proposal)
        stale = self.source_choices()[0]["execution_revision"]
        self.group.name = "Changed version of Group"
        self.group.save(update_fields=["name","updated_at"])
        self.assertEqual(self.target_choices(), [])
        with self.assertRaises(PermissionDenied):
            self.execute(proposal, stale)
        replacement = self.propose()
        self.assertNotEqual(replacement.pk, proposal.pk)
        self.accept(replacement)
        token2 = self.source_choices()[0]["execution_revision"]
        self.propose("withdraw")
        with self.assertRaises(PermissionDenied):
            self.execute(replacement, token2)
        self.assertFalse(self.ownership(self.target).exists())

    def test_hidden_group_and_revoked_recipient_never_implicitly_granted(self):
        self.membership.status = GroupMembershipStatus.REMOVED
        self.membership.save(update_fields=["status","updated_at"])
        proposal = self.propose()
        self.assertEqual(self.target_choices(), [])
        with self.assertRaises(PermissionDenied):
            self.accept(proposal, revision="forged")
        self.membership.status = GroupMembershipStatus.ACTIVE
        self.membership.save(update_fields=["status","updated_at"])
        self.accept(proposal)
        token = self.source_choices()[0]["execution_revision"]
        self.membership.status = GroupMembershipStatus.REMOVED
        self.membership.save(update_fields=["status","updated_at"])
        with self.assertRaises(PermissionDenied):
            self.execute(proposal, token)
        self.membership.status = GroupMembershipStatus.ACTIVE
        self.membership.save(update_fields=["status","updated_at"])
        self.assertIsNone(self.target_choices()[0]["disposition"])
        self.accept(proposal)
        target_owner = grant_group_role(profile=self.target, group=self.group,
                                        role=SystemRoleCode.GROUP_OWNER, granted_by=self.source)
        revoke_mandate(mandate=target_owner, actor=self.source)
        self.assertEqual(self.target_choices(), [])
        with self.assertRaises(PermissionDenied):
            self.execute(proposal, token)
        self.assertFalse(self.ownership(self.target).filter(status=MandateStatus.ACTIVE).exists())
        self.group.refresh_from_db()
        self.assertEqual(self.group.owner_profile_id, self.source.pk)

    def test_source_authority_and_reconsent_stale_and_historical_checkpoint(self):
        old = AccountMergeReviewCheckpoint.objects.create(request=self.req, sequence=1, schema_version=12,
                                                           observation_fingerprint="a"*64)
        checkpoint = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual((checkpoint.schema_version, checkpoint.sequence), (13, 2))
        before = self.plan()["group_transfer_observation"]
        proposal = self.propose()
        self.accept(proposal)
        self.assertNotEqual(self.plan()["group_transfer_observation"], before)
        token = self.source_choices()[0]["execution_revision"]
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)
        self.assertEqual(self.target_choices(), [])
        with self.assertRaises(PermissionDenied):
            self.execute(proposal, token)
        new = self.propose()
        self.accept(new)
        token2 = self.source_choices()[0]["execution_revision"]
        original = self.ownership(self.source).get()
        original.valid_until = timezone.now() - timedelta(seconds=1)
        original.save(update_fields=["valid_until","updated_at"])
        self.assertEqual(self.source_choices(), [])
        self.assertEqual(self.target_choices(), [])
        with self.assertRaises(PermissionDenied):
            self.execute(new, token2)
        old.refresh_from_db()
        self.assertEqual((old.schema_version, old.observation_fingerprint), (12, "a"*64))
        self.assertFalse(AccountMergeGroupTransferReceipt.objects.exists())

    def test_owner_failure_rolls_back_transmission_receipt_and_grants(self):
        proposal = self.propose()
        self.accept(proposal)
        def failing(*args, **kwargs):
            transfer_personal_group_ownership(*args, **kwargs)
            raise ValidationError("Synthetic lost acknowledgement")
        with patch("accounts.merge_group_transfer.transfer_personal_group_ownership", side_effect=failing):
            with self.assertRaises(ValidationError):
                self.execute(proposal)
        self.group.refresh_from_db()
        self.assertEqual(self.group.owner_profile_id, self.source.pk)
        self.assertTrue(self.ownership(self.source).get().is_current())
        self.assertFalse(self.ownership(self.target).exists())
        self.assertFalse(AccountMergeGroupTransferReceipt.objects.exists())

    def test_web_real_bilateral_actions_and_no_cross_scope_api_disclosure(self):
        source_client = Client()
        source_client.force_login(self.source)
        source_client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        target_client = Client()
        target_client.force_login(self.target)
        target_client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        path = reverse("account:merge-preparation")
        self.assertNotContains(target_client.get(path), self.group.name)
        self.assertContains(source_client.get(path), self.group.name)
        self.assertEqual(source_client.post(path, {"action":"group-transfer-proposal","profile":self.source.pk,
            "request_id":self.req.pk,"group_id":self.group.pk,"revision":self.source_choices()[0]["revision"],
            "disposition":"offer"}).status_code, 302)
        target = self.target_choices()[0]
        self.assertContains(target_client.get(path), self.group.name)
        self.assertEqual(target_client.post(path, {"action":"group-transfer-acceptance","profile":self.target.pk,
            "request_id":self.req.pk,"proposal_id":target["proposal_id"],"revision":target["revision"],
            "disposition":"accept"}).status_code, 302)
        self.assertFalse(self.ownership(self.target).exists())
        source = self.source_choices()[0]
        self.assertEqual(source_client.post(path, {"action":"group-transfer-confirm","profile":self.source.pk,
            "request_id":self.req.pk,"proposal_id":source["proposal_id"],"revision":source["execution_revision"]}).status_code, 302)
        self.assertTrue(self.ownership(self.target).get().is_current())
        self.assertNotContains(source_client.get(path), self.group.name)
        self.assertContains(source_client.get(path), "Une transmission de Groupe a été enregistrée")
        api = APIClient()
        api.force_authenticate(user=self.target)
        response = api.get("/api/v1/accounts/account/merge/preparation/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(str(source["proposal_id"]), str(response.json()))
        self.assertNotIn(str(self.group.pk), str(response.json()))
        self.assertNotIn(self.group.name, str(response.json()))
        with self.assertRaises(PermissionDenied):
            own_group_transfer_proposals(actor=self.other, request_id=self.req.pk)


@skipUnless(connection.vendor == "postgresql", "Verrous PostgreSQL requis.")
class GroupTransmissionConcurrencyTests(TransactionTestCase):
    serialized_rollback = True

    def test_same_confirmation_two_threads_one_ordinary_transfer(self):
        User = get_user_model()
        source, target = [User.objects.create_user(username=f"q07-group-concurrency-{name}",password=PASSWORD)
                          for name in ("source","target")]
        group = create_group(actor=source,name="Synthetic concurrent personal Group")
        member(group,target)
        req = create_merge_request(actor=target,source_user_ids=[source.pk],password=PASSWORD)
        accept_merge_request(actor=source,request_id=req.pk,password=PASSWORD)
        initial = own_group_transfer_proposals(actor=source,request_id=req.pk)[0]
        proposal = record_group_transfer_proposal(actor=source,request_id=req.pk,group_id=group.pk,
                                                   revision=initial["revision"],disposition="offer")
        option = offered_group_transfers(actor=target,request_id=req.pk)[0]
        record_group_transfer_acceptance(actor=target,request_id=req.pk,proposal_id=proposal.pk,
                                          revision=option["revision"],disposition="accept")
        token = own_group_transfer_proposals(actor=source,request_id=req.pk)[0]["execution_revision"]
        barrier = Barrier(2)
        def submit(_):
            close_old_connections()
            try:
                actor = User.objects.get(pk=source.pk)
                barrier.wait(timeout=10)
                return confirm_group_transmission(actor=actor,request_id=req.pk,
                                                   proposal_id=proposal.pk,revision=token).pk
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as executor:
            receipts = list(executor.map(submit,(1,2)))
        self.assertEqual(receipts[0],receipts[1])
        self.assertEqual(AccountMergeGroupTransferReceipt.objects.count(),1)
        group.refresh_from_db()
        self.assertEqual(group.owner_profile_id,target.pk)
        self.assertEqual(Mandate.objects.filter(profile=target,group=group,role__code=SystemRoleCode.GROUP_OWNER,
                                                status=MandateStatus.ACTIVE).count(),1)
