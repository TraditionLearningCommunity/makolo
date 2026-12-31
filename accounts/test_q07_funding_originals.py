"""Funding originals in the Q07 advisory plan; no payment/transfer action."""
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_plan import (
    _historical_preservations, build_merge_dry_run_plan, record_merge_review_checkpoint,
)
from accounts.models import AccountMergeReviewCheckpoint
from activities.models import ActivityStatus, ActivityVisibility
from funding.models import FundingContribution
from funding.selectors import funding_progress
from funding.services import create_funding, create_funding_contribution
from payments.models import LedgerEntry, Payment, PaymentObligation, PaymentObligationStatus

RELATION = "funding.fundingcontribution.contributor_profile"
PASSWORD = "Synthetic-Q07-funding-only!"


class FundingOriginalPreservationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.source = User.objects.create_user(username="q07-funding-source", password=PASSWORD)
        self.target = User.objects.create_user(username="q07-funding-target", password=PASSWORD)
        self.other = User.objects.create_user(username="q07-funding-other", password=PASSWORD)
        self.funding = create_funding(
            actor=self.other, title="PRIVATE funding qualification",
            currency="USD", status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC,
        )
        self.request = create_merge_request(
            actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD,
        )

    def contribution(self, actor, ref):
        return create_funding_contribution(
            funding=self.funding, actor=actor, amount=Decimal("87.63"),
            client_reference=f"PRIVATE-{ref}", expected_currency="USD",
        )

    def plan(self):
        return build_merge_dry_run_plan(actor=self.target, request_id=self.request.pk)

    def accept(self):
        return accept_merge_request(
            actor=self.source, request_id=self.request.pk, password=PASSWORD,
        )

    def entry(self, plan):
        return next(x for x in plan["immutable_originals"] if x["relation"] == RELATION)

    def economic_snapshot(self):
        return [list(model.objects.order_by("pk").values()) for model in
                (FundingContribution, PaymentObligation, Payment, LedgerEntry)]

    def test_original_contributor_and_obligation_unchanged_no_data_disclosure(self):
        original = self.contribution(self.source, "source")
        target_contribution = self.contribution(self.target, "target")
        other_contribution = self.contribution(self.other, "other")
        before = self.economic_snapshot()
        with self.assertRaises(ValidationError):
            self.plan()
        self.accept()
        plan = self.plan()
        entry = self.entry(plan)
        self.assertEqual(entry["records"], [{
            "record_id": str(original.pk), "original_actor_id": str(self.source.pk),
            "disposition": "retain_original_reference", "rewrite_authorized": False,
        }])
        self.assertEqual(len(entry["opaque_owner_revision"]), 64)
        self.assertNotIn(str(target_contribution.pk), str(entry))
        self.assertNotIn(str(other_contribution.pk), str(entry))
        self.assertNotIn(str(original.payment_obligation_id), str(entry))
        self.assertNotIn(str(self.funding.pk), str(entry))
        self.assertNotIn("PRIVATE", str(entry))
        self.assertNotIn("87.63", str(entry))
        self.assertNotIn("USD", str(entry))
        self.assertFalse(plan["execution_available"])
        self.assertFalse(plan["final_confirmation_available"])
        self.assertFalse(plan["identity"]["common_person_established"])
        self.assertEqual(plan["mutations"], [])
        for actor in (self.source, self.other):
            with self.assertRaises(PermissionDenied):
                build_merge_dry_run_plan(actor=actor, request_id=self.request.pk)
        record_merge_review_checkpoint(actor=self.target, request_id=self.request.pk)
        self.assertEqual(before, self.economic_snapshot())
        self.assertEqual(funding_progress(self.funding).raised_amount, Decimal("0.00"))
        self.assertEqual(original.payment_obligation.status, PaymentObligationStatus.PENDING)
        original.contributor_profile = self.target
        with self.assertRaises(ValidationError):
            original.save()
        with self.assertRaises(ValidationError):
            original.delete()
        original.refresh_from_db()
        self.assertEqual(original.contributor_profile_id, self.source.pk)
        self.assertEqual(before, self.economic_snapshot())

    def test_projection_sql_boundary_and_cap(self):
        self.contribution(self.source, "cap")
        self.accept()
        with CaptureQueriesContext(connection) as captured:
            _historical_preservations([self.source.pk])
        sql = [q["sql"].lower() for q in captured.captured_queries
               if "funding_fundingcontribution" in q["sql"].lower()]
        self.assertEqual(len(sql), 1)
        self.assertIn('"contributor_profile_id"', sql[0])
        self.assertIn('"payment_obligation_id"', sql[0])
        for field in ('"amount"', '"currency"', '"client_reference"', '"funding_id"'):
            self.assertNotIn(field, sql[0])
        with patch("accounts.merge_plan.MAX_ROWS_PER_OWNER_RELATION", 0):
            plan = self.plan()
        self.assertEqual(self.entry(plan)["status"], "owner_scope_cap_exceeded")
        self.assertEqual(self.entry(plan)["records"], [])
        self.assertIn("historical_original_scope_incomplete", plan["unresolved_owner_decisions"])
        self.assertFalse(plan["execution_available"])

    def test_v4_checkpoint_retained_and_v5_observations_repeat_exactly(self):
        self.accept()
        old = AccountMergeReviewCheckpoint.objects.create(
            request=self.request, sequence=1, schema_version=4,
            observation_fingerprint="a" * 64,
        )
        first = record_merge_review_checkpoint(actor=self.target, request_id=self.request.pk)
        self.assertEqual((first.schema_version, first.sequence), (10, 2))
        self.assertEqual(record_merge_review_checkpoint(
            actor=self.target, request_id=self.request.pk).pk, first.pk)
        self.contribution(self.source, "new")
        second = record_merge_review_checkpoint(actor=self.target, request_id=self.request.pk)
        self.assertEqual((second.schema_version, second.sequence), (10, 3))
        self.assertNotEqual(second.observation_fingerprint, first.observation_fingerprint)
        old.refresh_from_db()
        self.assertEqual((old.schema_version, old.sequence, old.observation_fingerprint), (4, 1, "a" * 64))
        self.assertFalse(self.plan()["execution_available"])
