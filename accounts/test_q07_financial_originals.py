"""An account preparation cannot rewrite or transfer F3 economic facts."""
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_plan import (
    _historical_preservations, build_merge_dry_run_plan, record_merge_review_checkpoint,
)
from accounts.models import AccountMergeReviewCheckpoint
from payments.f4_models import FinancialDestination, FundMovement, Payout, Settlement
from payments.f4_services import build_settlement
from payments.financial_selectors import financial_position_summary
from payments.financial_services import build_financial_allocation
from payments.models import (
    FinancialAllocation, FinancialAllocationLine, LedgerEntry, Payment, PaymentEvidence,
    PaymentObligation, PaymentObligationProcessingMode, PaymentObligationReason, Refund,
)
from payments.obligation_services import create_payment_obligation

PASSWORD = "Synthetic-Q07-financial-only!"
RELATION = "payments.financialallocationline.beneficiary_profile"
OWNER_MODELS = (
    PaymentObligation, FinancialAllocation, FinancialAllocationLine, LedgerEntry,
    Payment, PaymentEvidence, Refund, FinancialDestination, Settlement, Payout, FundMovement,
)


class FinancialOriginalPreservationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.source = User.objects.create_user(username="q07-f3-source", password=PASSWORD)
        self.target = User.objects.create_user(username="q07-f3-target", password=PASSWORD)
        self.other = User.objects.create_user(username="q07-f3-other", password=PASSWORD)
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)

    def allocation(self, payee, suffix):
        # Owner-created, unpaid synthetic fixture, before consolidation preparation.
        # No payment, settlement, payout, refund, fund movement or provider call.
        obligation = create_payment_obligation(reason=PaymentObligationReason.OTHER,
            label="PRIVATE F3 obligation", amount=Decimal("987.65"), currency="USD",
            processing_mode=PaymentObligationProcessingMode.EXTERNAL, payer_profile=self.other,
            payee_profile=payee, source_key=f"PRIVATE-f3-{suffix}")
        allocation = build_financial_allocation(obligation=obligation)
        return obligation, allocation, allocation.lines.get()

    def plan(self):
        return build_merge_dry_run_plan(actor=self.target, request_id=self.req.pk)

    def accept(self):
        return accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)

    def snapshot(self):
        return [list(model.objects.order_by("pk").values()) for model in OWNER_MODELS]

    def test_exact_original_beneficiary_and_owner_authority_preserved(self):
        obligation, allocation, line = self.allocation(self.source, "source")
        _, _, target_line = self.allocation(self.target, "target")
        _, _, other_line = self.allocation(self.other, "other")
        before = self.snapshot()
        position = financial_position_summary(obligation=obligation)
        with self.assertRaises(ValidationError):
            self.plan()
        self.accept()
        plan = self.plan()
        entry = next(x for x in plan["immutable_originals"] if x["relation"] == RELATION)
        self.assertEqual(entry["records"], [{"record_id": str(line.pk),
            "original_actor_id": str(self.source.pk), "disposition": "retain_original_reference",
            "rewrite_authorized": False}])
        self.assertEqual(plan["schema_version"], 11)
        self.assertNotIn(str(target_line.pk), str(plan))
        self.assertNotIn(str(other_line.pk), str(plan))
        self.assertNotIn("PRIVATE", str(plan))
        self.assertNotIn("987.65", str(plan))
        self.assertNotIn(str(allocation.pk), str(plan))
        self.assertFalse(plan["identity"]["common_person_established"])
        self.assertFalse(plan["identity"]["identity_continuity_authorized"])
        self.assertFalse(plan["execution_available"])
        self.assertFalse(plan["final_confirmation_available"])
        self.assertEqual(plan["mutations"], [])
        with self.assertRaises(PermissionDenied):
            build_settlement(actor=self.target, payee_profile=self.source, currency="USD")
        with self.assertRaises(PermissionDenied):
            build_merge_dry_run_plan(actor=self.other, request_id=self.req.pk)
        record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(position, financial_position_summary(obligation=obligation))
        self.assertEqual(Payment.objects.filter(obligation=obligation).count(), 0)
        self.assertEqual(LedgerEntry.objects.filter(obligation=obligation).count(), 0)
        # Owner contracts refuse both per-row and bulk rewrite/deletion.
        line.beneficiary_profile = self.target
        with self.assertRaises(ValidationError):
            line.save()
        with self.assertRaises(ValidationError):
            FinancialAllocationLine.objects.filter(pk=line.pk).update(beneficiary_profile=self.target)
        # Django bulk_update has an inner atomic(savepoint=False); isolate
        # the deliberately refused mutation from the enclosing TestCase.
        with self.assertRaises(ValidationError), transaction.atomic():
            FinancialAllocationLine.objects.bulk_update([line], ["beneficiary_profile"])
        with self.assertRaises(ValidationError):
            line.delete()
        with self.assertRaises(ValidationError):
            FinancialAllocationLine.objects.filter(pk=line.pk).delete()
        line.refresh_from_db()
        self.assertEqual(line.beneficiary_profile_id, self.source.pk)
        self.assertEqual(before, self.snapshot())

    def test_observation_reads_only_exact_reference_and_caps_scope(self):
        self.allocation(self.source, "capped")
        self.accept()
        with CaptureQueriesContext(connection) as captured:
            _historical_preservations([self.source.pk])
        queries = [q["sql"].lower() for q in captured.captured_queries
                   if "payments_financialallocationline" in q["sql"].lower()]
        self.assertEqual(len(queries), 1)
        self.assertIn("beneficiary_profile_id", queries[0])
        for forbidden in ('"amount"', '"currency"', '"source_metadata"', '"allocation_id"'):
            self.assertNotIn(forbidden, queries[0])
        with patch("accounts.merge_plan.MAX_ROWS_PER_OWNER_RELATION", 0):
            plan = self.plan()
        entry = next(x for x in plan["immutable_originals"] if x["relation"] == RELATION)
        self.assertEqual(entry["status"], "owner_scope_cap_exceeded")
        self.assertEqual(entry["records"], [])
        self.assertIn("historical_original_scope_incomplete", plan["unresolved_owner_decisions"])
        self.assertFalse(plan["execution_available"])

    def test_old_v3_checkpoint_preserved_and_new_f3_observation_revisions(self):
        self.accept()
        old = AccountMergeReviewCheckpoint.objects.create(request=self.req, sequence=1,
            schema_version=3, observation_fingerprint="a" * 64)
        first = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual((first.schema_version, first.sequence), (11, 2))
        self.assertEqual(record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk).pk, first.pk)
        self.allocation(self.source, "new")
        revised = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual((revised.schema_version, revised.sequence), (11, 3))
        self.assertNotEqual(first.observation_fingerprint, revised.observation_fingerprint)
        old.refresh_from_db()
        self.assertEqual((old.schema_version, old.sequence), (3, 1))
        self.assertFalse(self.plan()["execution_available"])
