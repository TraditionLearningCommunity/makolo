"""Recognition provenance is not wallet ownership, transfer or authority."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_interest_choices import _token
from accounts.merge_plan import (
    _historical_preservations, build_merge_dry_run_plan, record_merge_review_checkpoint,
)
from accounts.merge_preparation_ack import own_preparation_review, record_preparation_acknowledgement
from accounts.merge_preflight import EXECUTION_BLOCKERS
from accounts.models import AccountMergePreparationAcknowledgement, AccountMergeReviewCheckpoint
from recognition.models import RecognitionAccount, RecognitionLedgerEntry

PASSWORD = "Synthetic-Q07-recognition-only!"
RELATION = "recognition.recognitionledgerentry.actor_profile"


class RecognitionOriginalPreservationTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.source, self.target, self.other = [users.objects.create_user(
            username=f"q07-recognition-{name}", password=PASSWORD,
        ) for name in ("source", "target", "other")]
        self.request = create_merge_request(
            actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD,
        )
        self.account = RecognitionAccount.objects.create(profile=self.other, points_balance=47)
        self.source_account = RecognitionAccount.objects.create(profile=self.source, points_balance=12)

    def entry(self, actor, account=None, suffix="source"):
        # Synthetic historical fixtures: the actor is not the wallet holder.
        # No Recognition service or economic transaction is executed by Q07.
        return RecognitionLedgerEntry.objects.create(
            account=account or self.account, kind="adjustment", points=9,
            actor_profile=actor, description="PRIVATE synthetic description",
            idempotency_key=f"private-q07-recognition-{suffix}", metadata={"private": "synthetic"},
        )

    def accept(self):
        accept_merge_request(actor=self.source, request_id=self.request.pk, password=PASSWORD)

    def plan(self, actor=None):
        return build_merge_dry_run_plan(actor=actor or self.target, request_id=self.request.pk)

    def original(self, plan):
        return next(item for item in plan["immutable_originals"] if item["relation"] == RELATION)

    def snapshot(self):
        return [list(model.objects.order_by("pk").values()) for model in (RecognitionAccount, RecognitionLedgerEntry)]

    def test_exact_historical_actor_not_wallet_owner_or_beneficiary(self):
        original = self.entry(self.source)
        target = self.entry(self.target, suffix="target")
        other = self.entry(self.other, self.source_account, suffix="other")
        before = self.snapshot()
        with self.assertRaises(ValidationError):
            self.plan()
        self.accept()
        plan = self.plan()
        self.assertEqual(self.original(plan)["records"], [{
            "record_id": str(original.pk), "original_actor_id": str(self.source.pk),
            "disposition": "retain_original_reference", "rewrite_authorized": False,
        }])
        for prohibited in (target.pk, other.pk, self.account.pk, self.source_account.pk,
                           self.other.pk, "PRIVATE", original.idempotency_key, "synthetic"):
            self.assertNotIn(str(prohibited), str(self.original(plan)))
        self.assertEqual(plan["schema_version"], 14)
        self.assertTrue(set(EXECUTION_BLOCKERS) <= set(plan["unresolved_owner_decisions"]))
        self.assertFalse(plan["execution_available"])
        self.assertFalse(plan["final_confirmation_available"])
        self.assertFalse(plan["identity"]["source_deactivation_authorized"])
        self.assertEqual(plan["mutations"], [])
        for actor in (self.source, self.other):
            with self.assertRaises(PermissionDenied):
                self.plan(actor)
        record_merge_review_checkpoint(actor=self.target, request_id=self.request.pk)
        for actor in (self.source, self.target):
            api = APIClient()
            api.force_authenticate(user=actor)
            payload = api.get("/api/v1/accounts/account/merge/preparation/")
            self.assertEqual(payload.status_code, 200)
            for prohibited in (original.pk, self.account.pk, original.idempotency_key, "PRIVATE"):
                self.assertNotIn(str(prohibited), str(payload.json()))
            review = own_preparation_review(actor=actor, request_id=self.request.pk)
            self.assertNotIn(str(original.pk), str(review))
            self.assertNotIn(str(self.account.pk), str(review))
        self.assertEqual(before, self.snapshot())
        original.actor_profile = self.target
        with self.assertRaises(ValidationError):
            original.save()
        with self.assertRaises(ValidationError):
            RecognitionLedgerEntry.objects.filter(pk=original.pk).update(actor_profile=self.target)
        with self.assertRaises(ValidationError):
            original.delete()
        with self.assertRaises(ValidationError):
            RecognitionLedgerEntry.objects.filter(pk=original.pk).delete()
        original.refresh_from_db()
        self.assertEqual(original.actor_profile_id, self.source.pk)
        self.assertEqual(before, self.snapshot())

    def test_bounded_minimal_projection_does_not_read_wallet_or_amount(self):
        self.entry(self.source)
        self.accept()
        with CaptureQueriesContext(connection) as captured:
            _historical_preservations([self.source.pk])
        sql = [row["sql"].lower() for row in captured.captured_queries
               if "recognition_recognitionledgerentry" in row["sql"].lower()]
        self.assertEqual(len(sql), 1)
        self.assertIn('"actor_profile_id"', sql[0])
        for field in ('"account_id"', '"kind"', '"points"', '"description"', '"idempotency_key"', '"metadata"'):
            self.assertNotIn(field, sql[0])
        with patch("accounts.merge_plan.MAX_ROWS_PER_OWNER_RELATION", 0):
            plan = self.plan()
            self.assertEqual(self.original(plan)["status"], "owner_scope_cap_exceeded")
            self.assertEqual(self.original(plan)["records"], [])
            self.assertIn("historical_original_scope_incomplete", plan["unresolved_owner_decisions"])
            self.assertFalse(plan["execution_available"])

    def test_v13_historical_ack_cannot_be_replayed_and_new_owner_fact_invalidates_v14(self):
        self.entry(self.source)
        self.accept()
        old = AccountMergeReviewCheckpoint.objects.create(
            request=self.request, sequence=1, schema_version=13,
            observation_fingerprint="a" * 64,
        )
        participant = self.request.participants.get(user=self.source)
        old_ack = AccountMergePreparationAcknowledgement.objects.create(
            checkpoint=old, participant=participant, sequence=1, disposition="acknowledge",
        )
        old_token = _token("makolo.merge.preparation-ack.v1", [
            self.request.pk, old.pk, old.schema_version, old.observation_fingerprint,
            participant.pk, old_ack.pk,
        ])
        with self.assertRaises(ValidationError):
            own_preparation_review(actor=self.source, request_id=self.request.pk)
        with self.assertRaises(ValidationError):
            record_preparation_acknowledgement(actor=self.source, request_id=self.request.pk,
                                               revision=old_token, disposition="acknowledge")
        first = record_merge_review_checkpoint(actor=self.target, request_id=self.request.pk)
        self.assertEqual((first.schema_version, first.sequence), (14, 2))
        self.assertNotEqual(first.observation_fingerprint, old.observation_fingerprint)
        current = own_preparation_review(actor=self.source, request_id=self.request.pk)
        self.assertIsNone(current["disposition"])
        self.assertFalse(current["all_acknowledged"])
        with self.assertRaises(ValidationError):
            record_preparation_acknowledgement(actor=self.source, request_id=self.request.pk,
                                               revision=old_token, disposition="acknowledge")
        first_ack = record_preparation_acknowledgement(actor=self.source, request_id=self.request.pk,
                                                       revision=current["revision"], disposition="acknowledge")
        self.assertEqual(record_merge_review_checkpoint(actor=self.target, request_id=self.request.pk).pk, first.pk)
        self.entry(self.source, suffix="new-owner-fact")
        with self.assertRaises(ValidationError):
            own_preparation_review(actor=self.source, request_id=self.request.pk)
        second = record_merge_review_checkpoint(actor=self.target, request_id=self.request.pk)
        self.assertEqual((second.schema_version, second.sequence), (14, 3))
        self.assertNotEqual(second.observation_fingerprint, first.observation_fingerprint)
        self.assertIsNone(own_preparation_review(actor=self.source, request_id=self.request.pk)["disposition"])
        old.refresh_from_db()
        old_ack.refresh_from_db()
        first_ack.refresh_from_db()
        self.assertEqual((old.schema_version, old.sequence, old.observation_fingerprint), (13, 1, "a" * 64))
        self.assertEqual((old_ack.checkpoint_id, old_ack.disposition), (old.pk, "acknowledge"))
        self.assertEqual((first_ack.checkpoint_id, first_ack.disposition), (first.pk, "acknowledge"))
        self.assertFalse(self.plan()["execution_available"])
