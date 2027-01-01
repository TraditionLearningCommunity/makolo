"""Recognition owner draft rule removal: no publication or evaluation deletion."""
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
from recognition.models import (
    PolicyStatus, RecognitionPolicy, RecognitionAccrual, RecognitionCursor, RecognitionEvaluationWindow,
    RecognitionLedgerEntry, RecognitionObjectEvaluation, RecognitionSliceReceipt,
)
from recognition.runtime import active_policy
from recognition.test_policy_draft_preparation import make_reference


class PolicyRuleRemovalTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="rule-remove-test")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.source = make_reference()
        reviewed = policy_draft_preparation_review(actor=self.operator, source=self.source)
        self.draft = prepare_policy_draft(actor=self.operator, source_id=self.source.pk,
            confirmation=reviewed["confirmation"], reason="Préparation synthétique")
        self.rule = self.draft.rules.get()
        self.client.force_login(self.operator)

    def remove_url(self, policy=None, rule=None):
        base = reverse("platform_web:recognition-edit", args=[(policy or self.draft).pk])
        return base.removesuffix("edit/") + f"rules/{(rule or self.rule).pk}/remove/"

    def data(self):
        response = self.client.get(self.remove_url())
        self.assertEqual(response.status_code, 200)
        return {"reason": "Retrait de recette", "confirm": "1",
                "confirmation": response.context["confirmation"]}

    def audit(self):
        return OperationsAuditLog.objects.filter(action="recognition.policy_rule_removed",
            target_id=str(self.draft.pk))

    def test_reviewed_draft_removal_is_audited_and_does_not_change_effective_policy(self):
        ledger = RecognitionLedgerEntry.objects.count()
        self.assertContains(self.client.get(reverse("platform_web:recognition-edit", args=[self.draft.pk])),
                            self.remove_url())
        data = self.data()
        self.assertEqual(self.draft.rules.count(), 1)
        response = self.client.post(self.remove_url(), data)
        self.assertRedirects(response, reverse("platform_web:recognition-edit", args=[self.draft.pk]))
        self.assertEqual(self.draft.rules.count(), 0)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, PolicyStatus.DRAFT)
        self.assertEqual(self.source.rules.count(), 1)
        self.assertEqual(active_policy(at=timezone.now()).pk, self.source.pk)
        self.assertEqual(RecognitionLedgerEntry.objects.count(), ledger)
        log = self.audit().get()
        self.assertEqual(log.metadata["rule_id"], str(self.rule.pk))
        self.assertEqual(log.before["rule_code"], self.rule.code)
        self.assertNotEqual(log.before["configuration"], log.after["configuration"])
        self.assertEqual(self.client.post(self.remove_url(), data).status_code, 404)
        self.assertEqual(self.audit().count(), 1)

    def test_invalid_confirmation_fields_stale_review_and_revocation_refused(self):
        data = self.data()
        self.assertEqual(self.client.post(self.remove_url(), {**data, "confirm": ""}).status_code, 400)
        self.assertEqual(self.client.post(self.remove_url(), {**data, "published": "1"}).status_code, 400)
        self.assertEqual(self.client.post(self.remove_url(), {**data, "reason": "x"}).status_code, 409)
        edit = reverse("platform_web:recognition-rule-edit", args=[self.draft.pk, self.rule.pk])
        self.assertEqual(self.client.post(self.remove_url(), {**data, "confirmation":
            self.client.get(edit).context["confirmation"]}).status_code, 409)
        self.rule.name = "Règle révisée après confirmation"
        self.rule.save(update_fields=["name", "updated_at"])
        self.assertEqual(self.client.post(self.remove_url(), data).status_code, 409)
        self.assertEqual(self.draft.rules.count(), 1)
        data = self.data()
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.post(self.remove_url(), data).status_code, 403)
        self.assertEqual(self.draft.rules.count(), 1)
        self.assertFalse(self.audit().exists())

    def test_wrong_policy_and_published_rule_refused_and_no_store(self):
        self.assertEqual(self.client.get(self.remove_url(self.source, self.source.rules.get())).status_code, 404)
        self.assertEqual(self.client.get(self.remove_url(self.draft, self.source.rules.get())).status_code, 404)
        response = self.client.get(self.remove_url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        curator = get_user_model().objects.create_user(username="rule-remove-curator")
        grant_platform_role(profile=curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.client.force_login(curator)
        self.assertEqual(self.client.get(self.remove_url()).status_code, 403)
        self.assertEqual(self.client.post(self.remove_url(), {}).status_code, 403)

    def test_audit_failure_rolls_back_and_protected_evaluation_is_not_deleted(self):
        data = self.data()
        with patch("recognition.draft_edit_services.audit_action", side_effect=RuntimeError("fixture rollback")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.remove_url(), data)
        self.assertEqual(self.draft.rules.count(), 1)
        self.assertFalse(self.audit().exists())
        # Synthetic historical reference on a DRAFT (normally not produced by simulation):
        # neither the evaluation nor the receipt can be discarded to unblock removal.
        now = timezone.now()
        cursor = RecognitionCursor.objects.create(key="rule-removal-fixture", policy_version=self.draft.version_key,
            window_size_hours=1, last_completed_end=now)
        window = RecognitionEvaluationWindow.objects.create(cursor=cursor, starts_at=now-timedelta(hours=1),
            ends_at=now, policy_version=self.draft.version_key)
        accrual = RecognitionAccrual.objects.create(accrual_key="draft-protected-fixture",
            policy_version=self.draft.version_key, channel=self.rule.channel)
        receipt = RecognitionSliceReceipt.objects.create(window=window, accrual=accrual,
            slice_key="rule-protected-fixture", policy_version=self.draft.version_key,
            channel=self.rule.channel, temporal_profile=self.rule.temporal_profile,
            occurred_at=now, available_at=now, impact_delta=0)
        evaluation = RecognitionObjectEvaluation.objects.create(window=window, rule=self.rule, receipt=receipt,
            object_type="synthetic", object_id="rule-protected-fixture", utility_delta=0)
        self.assertEqual(self.client.post(self.remove_url(), data).status_code, 409)
        self.assertTrue(RecognitionObjectEvaluation.objects.filter(pk=evaluation.pk).exists())
        self.assertEqual(self.draft.rules.count(), 1)
        self.assertFalse(self.audit().exists())


    def test_simulated_draft_remains_outside_this_removal_path(self):
        data = self.data()
        RecognitionPolicy.objects.filter(pk=self.draft.pk).update(status=PolicyStatus.SIMULATED)
        self.assertEqual(self.client.get(self.remove_url()).status_code, 404)
        self.assertEqual(self.client.post(self.remove_url(), data).status_code, 404)
        self.assertEqual(self.draft.rules.count(), 1)
        self.assertFalse(self.audit().exists())
