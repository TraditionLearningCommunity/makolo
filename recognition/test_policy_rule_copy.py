from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from recognition.governance_services import prepare_policy_draft, policy_draft_preparation_review
from recognition.models import RecognitionLedgerEntry, PolicyStatus
from recognition.ingest import record_signal
from recognition.runtime import active_policy
from recognition.simulation import simulate_policy
from recognition.test_policy_draft_preparation import make_reference


class PolicyRuleCopyTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="rule-copy-test")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.source = make_reference()
        reviewed = policy_draft_preparation_review(actor=self.operator, source=self.source)
        self.draft = prepare_policy_draft(actor=self.operator, source_id=self.source.pk,
                                         confirmation=reviewed["confirmation"], reason="Préparation synthétique")
        self.rule = self.draft.rules.get()
        self.client.force_login(self.operator)

    def copy_url(self, policy=None, rule=None):
        return reverse("platform_web:recognition-rule-copy", args=[(policy or self.draft).pk, (rule or self.rule).pk])

    def request_data(self):
        return {"code": "sample-copy", "name": "Copie désactivée", "reason": "Préparation de recette",
                "confirm": "1", "confirmation": self.client.get(self.copy_url()).context["confirmation"]}

    def test_copy_inert_validated_and_audited_without_changing_simulation(self):
        self.assertContains(self.client.get(reverse("platform_web:recognition-edit", args=[self.draft.pk])),
                            self.copy_url())
        now = timezone.now()
        record_signal(signal_id="rule-copy-fixture", signal_kind=self.rule.signal_kind,
            object_type="occurrence", object_id="synthetic", occurred_at=now-timedelta(minutes=1),
            available_at=now-timedelta(minutes=1), outcome_identity="fixture-copy",
            values={"count": 1}, contributors=[{"subject_type": "profile", "subject_id": str(self.operator.pk), "causal_mode": "enable", "weight": "1"}])
        before = simulate_policy(policy=self.draft, starts_at=now-timedelta(hours=1), ends_at=now)
        self.assertGreater(before["signals"], 0)
        self.assertGreater(before["matches"], 0)
        original = self.rule.pk
        ledger = RecognitionLedgerEntry.objects.count()
        self.assertEqual(self.client.post(self.copy_url(), self.request_data()).status_code, 302)
        copied = self.draft.rules.get(code="sample-copy")
        self.assertNotEqual(copied.pk, original)
        self.assertFalse(copied.enabled)
        for field in ("measure", "conditions", "scope", "signal_kind", "normalization", "modulators",
                      "outcome_identity", "attribution", "channel", "temporal_profile", "combination"):
            self.assertEqual(getattr(copied, field), getattr(self.rule, field))
        self.assertEqual(simulate_policy(policy=self.draft, starts_at=now-timedelta(hours=1), ends_at=now), before)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, PolicyStatus.DRAFT)
        self.assertEqual(active_policy(at=now).pk, self.source.pk)
        self.assertEqual(self.source.rules.count(), 1)
        self.assertEqual(RecognitionLedgerEntry.objects.count(), ledger)
        log = OperationsAuditLog.objects.get(action="recognition.policy_rule_copied", target_id=str(self.draft.pk))
        self.assertEqual(log.metadata["source_rule_id"], str(original))
        self.assertEqual(log.metadata["copied_rule_id"], str(copied.pk))
        self.assertNotEqual(log.before["configuration"], log.after["configuration"])

    def test_wrong_code_status_source_replayed_or_extra_fields_refused(self):
        data = self.request_data()
        self.assertEqual(self.client.post(self.copy_url(), {**data, "code": self.rule.code}).status_code, 409)
        self.assertEqual(self.client.post(self.copy_url(), {**data, "enabled": "on"}).status_code, 400)
        self.assertEqual(self.client.get(self.copy_url(self.source, self.source.rules.get())).status_code, 404)
        self.assertEqual(self.client.get(self.copy_url(self.draft, self.source.rules.get())).status_code, 404)
        self.assertEqual(self.client.post(self.copy_url(), data).status_code, 302)
        self.assertEqual(self.client.post(self.copy_url(), {**data, "code": "other-copy"}).status_code, 409)
        self.assertEqual(self.draft.rules.count(), 2)

    def test_audit_failure_rolls_back_and_revocation_refuses_post(self):
        data = self.request_data()
        with patch("recognition.draft_edit_services.audit_action", side_effect=RuntimeError("fixture rollback")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.copy_url(), data)
        self.assertEqual(self.draft.rules.count(), 1)
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.post(self.copy_url(), data).status_code, 403)
        self.assertEqual(self.draft.rules.count(), 1)
