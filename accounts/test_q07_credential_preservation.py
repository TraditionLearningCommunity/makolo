"""Owner Trust originals in Q07: retention of references, not new authority."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature

from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_plan import build_merge_dry_run_plan, record_merge_review_checkpoint
from accounts.models import AccountMergeReviewCheckpoint
from activities.models import ActivityStatus
from activities.services import create_activity
from trust.credential_models import Credential, CredentialStatus, CredentialType
from trust.credential_services import issue_credential, revoke_credential

PASSWORD = "Synthetic-Q07-Credential-only!"


class CredentialPreservationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.source = User.objects.create_user(username="q07-cred-source", password=PASSWORD)
        self.target = User.objects.create_user(username="q07-cred-target", password=PASSWORD)
        self.other = User.objects.create_user(username="q07-cred-outsider", password=PASSWORD)
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)

    def issue(self, issuer, subject, title):
        activity = create_activity(created_by=issuer, owner_profile=issuer, title="PRIVATE owner activity",
                                   status=ActivityStatus.PUBLISHED)
        return issue_credential(actor=issuer, activity=activity, subject_profile=subject,
                                credential_type=CredentialType.ATTESTATION, title=title,
                                statement="PRIVATE original statement")

    def plan(self):
        return build_merge_dry_run_plan(actor=self.target, request_id=self.req.pk)

    def test_owner_originals_and_revocations_preserved_without_equivalence(self):
        held = self.issue(self.other, self.source, "PRIVATE held credential")
        issued = self.issue(self.source, self.other, "PRIVATE issued credential")
        unrelated = self.issue(self.other, self.target, "PRIVATE target credential")
        before = self.plan()
        checkpoint = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        revoked = revoke_credential(credential=held, actor=self.other, reason="PRIVATE issuer reason")
        own_revoked = revoke_credential(credential=issued, actor=self.source, reason="PRIVATE source reason")
        original_values = list(Credential.objects.order_by("pk").values())
        after = self.plan()
        entries = {entry["relation"]: entry for entry in after["immutable_originals"]}
        for relation, original in (("subject_profile", revoked), ("issuer_profile", own_revoked),
                                   ("issued_by", own_revoked), ("revoked_by", own_revoked)):
            self.assertEqual(entries[f"trust.credential.{relation}"]["records"], [{
                "record_id": str(original.pk), "original_actor_id": str(self.source.pk),
                "disposition": "retain_original_reference", "rewrite_authorized": False,
            }])
        self.assertNotIn("PRIVATE", str(after))
        self.assertNotIn(str(held.public_id), str(after))
        self.assertNotIn(str(unrelated.pk), str(after))
        # Revocation by someone outside the source itself changes the opaque
        # owner observation for the held credential, without creating an access.
        old_subject = next(x for x in before["immutable_originals"] if x["relation"] == "trust.credential.subject_profile")
        self.assertNotEqual(old_subject["opaque_owner_revision"], entries["trust.credential.subject_profile"]["opaque_owner_revision"])
        self.assertNotEqual(before["observation_fingerprint"], after["observation_fingerprint"])
        self.assertEqual(record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk).sequence, checkpoint.sequence + 1)
        self.assertEqual(original_values, list(Credential.objects.order_by("pk").values()))
        self.assertFalse(after["identity"]["common_person_established"])
        self.assertFalse(after["identity"]["identity_continuity_authorized"])
        self.assertFalse(after["final_confirmation_available"])
        self.assertFalse(after["execution_available"])
        self.assertEqual(after["mutations"], [])
        # Even a holder of the other account cannot rewrite an issued subject
        # or revoke a credential issued by an unrelated operator.
        with self.assertRaises(PermissionDenied):
            revoke_credential(credential=revoked, actor=self.target)
        revoked.subject_profile = self.target
        with self.assertRaises(ValidationError):
            revoked.save()
        with self.assertRaises(ValidationError):
            Credential.objects.filter(pk=revoked.pk).update(subject_profile=self.target)
        revoked.refresh_from_db()
        self.assertEqual(revoked.subject_profile_id, self.source.pk)
        self.assertEqual(revoked.status, CredentialStatus.REVOKED)

    def test_old_checkpoint_not_reused_and_credential_cap_fails_closed(self):
        self.issue(self.other, self.source, "PRIVATE capped credential")
        old = AccountMergeReviewCheckpoint.objects.create(request=self.req, sequence=1,
                schema_version=2, observation_fingerprint="a" * 64)
        new = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual((old.schema_version, new.schema_version, new.sequence), (2, 3, 2))
        self.assertEqual(record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk).pk, new.pk)
        with patch("accounts.merge_plan.MAX_ROWS_PER_OWNER_RELATION", 0):
            plan = self.plan()
        subject = next(x for x in plan["immutable_originals"] if x["relation"] == "trust.credential.subject_profile")
        self.assertEqual(subject["records"], [])
        self.assertEqual(subject["status"], "owner_scope_cap_exceeded")
        self.assertIn("historical_original_scope_incomplete", plan["unresolved_owner_decisions"])
        self.assertFalse(plan["execution_available"])
        with self.assertRaises(PermissionDenied):
            build_merge_dry_run_plan(actor=self.other, request_id=self.req.pk)


class CredentialRevocationConcurrencyTests(TransactionTestCase):
    serialized_rollback = True

    @skipUnlessDBFeature("has_select_for_update")
    def test_concurrent_owner_revocation_keeps_one_original_decision(self):
        User = get_user_model()
        owner = User.objects.create_user(username="q07-revoke-owner", password=PASSWORD)
        subject = User.objects.create_user(username="q07-revoke-subject", password=PASSWORD)
        activity = create_activity(created_by=owner, owner_profile=owner,
                                   title="Synthetic revocation race", status=ActivityStatus.PUBLISHED)
        credential = issue_credential(actor=owner, activity=activity, subject_profile=subject,
                                      credential_type=CredentialType.ATTESTATION)
        barrier = Barrier(2)

        def revoke(reason):
            close_old_connections()
            try:
                actor = User.objects.get(pk=owner.pk)
                current = Credential.objects.get(pk=credential.pk)
                barrier.wait(timeout=10)
                result = revoke_credential(credential=current, actor=actor, reason=reason)
                return result.revoked_at, result.revoked_by_id, result.revoke_reason
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(revoke, "left")
            second = executor.submit(revoke, "right")
            results = [first.result(timeout=30), second.result(timeout=30)]
        self.assertEqual(results[0], results[1])
        credential.refresh_from_db()
        self.assertEqual(credential.status, CredentialStatus.REVOKED)
        self.assertEqual((credential.revoked_at, credential.revoked_by_id, credential.revoke_reason), results[0])
        self.assertIn(credential.revoke_reason, ("left", "right"))
        self.assertEqual(credential.subject_profile_id, subject.pk)
        self.assertEqual(credential.issued_by_id, owner.pk)
