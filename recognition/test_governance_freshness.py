"""A human confirms the exact Recognition configuration and recorded simulation."""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from operations.models import OperationsAuditLog
from recognition.models import RecognitionPolicy, RecognitionRule, PolicyStatus, RecognitionLedgerEntry, RecognitionSignal
from recognition.governance_services import policy_configuration_fingerprint
from recognition.ingest import record_signal
from recognition.runtime import active_policy, policy_for_fact


class RecognitionGovernanceFreshnessTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="recognition-freshness-operator")
        grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.policy = RecognitionPolicy.objects.create(
            code="recognition-freshness", name="Politique synthétique",
            parameters={"credits_per_utility": "1"},
        )
        self.rule = RecognitionRule.objects.create(
            policy=self.policy, code="action", name="Règle synthétique", signal_kind="access.used",
            channel="real_action", temporal_profile="pulse",
            measure={"op": "const", "value": "1"}, aggregation="SUM_DISTINCT_OUTCOME",
            attribution={"strategy": "signal_contributors"},
            outcome_identity={"source": "signal.outcome_identity"},
        )

    def _decision(self, action, expected_status, expected_configuration=None):
        path = reverse("platform_web:recognition-action", kwargs={"pk": self.policy.pk, "action": action})
        version = expected_configuration if expected_configuration is not None else self.client.get(path).context["expected_configuration"]
        return self.client.post(path, {"expected_status": expected_status, "expected_configuration": version,
                                       "confirm": "1", "reason": "Recette synthétique"})

    def _simulate(self):
        self.policy.refresh_from_db()
        self.assertEqual(self._decision("simulate", self.policy.status).status_code, 302)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.status, PolicyStatus.SIMULATED)

    def _assert_old_simulation_refused_and_resimulation_works(self):
        ledgers = RecognitionLedgerEntry.objects.count()
        publication_events = OperationsAuditLog.objects.filter(
            target_id=str(self.policy.pk),
            action__in=["recognition.policy_published", "recognition.policy_scheduled"],
        )
        rejected = self._decision("publish", PolicyStatus.SIMULATED)
        self.assertEqual(rejected.status_code, 409)
        self.assertContains(rejected, "simulation", status_code=409)
        self.assertFalse(publication_events.exists())
        self._simulate()
        self.assertEqual(self._decision("publish", PolicyStatus.SIMULATED).status_code, 302)
        self.policy.refresh_from_db()
        self.assertIn(self.policy.status, {PolicyStatus.ACTIVE, PolicyStatus.SCHEDULED})
        self.assertEqual(publication_events.count(), 1)
        self.assertEqual(RecognitionLedgerEntry.objects.count(), ledgers)

    def test_policy_edit_requires_resimulation_before_publication(self):
        self._simulate()
        self.policy.parameters = {"credits_per_utility": "2"}
        self.policy.save()
        self._assert_old_simulation_refused_and_resimulation_works()

    def test_rule_edit_requires_resimulation_before_publication(self):
        self._simulate()
        self.rule.measure = {"op": "const", "value": "2"}
        self.rule.save()
        self._assert_old_simulation_refused_and_resimulation_works()

    def test_old_human_confirmation_refused_even_after_another_valid_simulation(self):
        self._simulate()
        path = reverse("platform_web:recognition-action", kwargs={"pk": self.policy.pk, "action": "publish"})
        old_version = self.client.get(path).context["expected_configuration"]
        self.policy.parameters = {"credits_per_utility": "3"}
        self.policy.save()
        self._simulate()
        self.assertNotEqual(old_version, self.client.get(path).context["expected_configuration"])
        rejected = self._decision("publish", PolicyStatus.SIMULATED, old_version)
        self.assertEqual(rejected.status_code, 409)
        self.assertEqual(self._decision("publish", PolicyStatus.SIMULATED).status_code, 302)

    def test_administrative_confirmation_uses_same_current_configuration(self):
        # Technical access to the existing Admin plus an explicit Recognition mandate.
        self.operator.is_staff = True
        self.operator.save(update_fields=["is_staff"])
        self._simulate()
        admin_path = reverse("admin:recognition_recognitionpolicy_changelist")
        payload = {"action": "publish_or_schedule", "_selected_action": str(self.policy.pk), "index": "0"}
        confirmation = self.client.post(admin_path, payload)
        self.assertEqual(confirmation.status_code, 200)
        old_version = confirmation.context["form"].initial["expected_configuration"]
        self.policy.parameters = {"credits_per_utility": "4"}
        self.policy.save()
        self._simulate()
        stale = self.client.post(admin_path, {
            **payload, "confirm_governance": "1", "reason": "Recette administrative",
            "expected_status": PolicyStatus.SIMULATED, "expected_configuration": old_version,
        })
        self.assertEqual(stale.status_code, 200)
        self.assertTrue(stale.context["form"].non_field_errors())
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.status, PolicyStatus.SIMULATED)
        refreshed = self.client.post(admin_path, payload)
        fresh_version = refreshed.context["form"].initial["expected_configuration"]
        self.assertNotEqual(old_version, fresh_version)
        self.assertEqual(self.client.post(admin_path, {
            **payload, "confirm_governance": "1", "reason": "Recette administrative",
            "expected_status": PolicyStatus.SIMULATED, "expected_configuration": fresh_version,
        }).status_code, 302)
        self.policy.refresh_from_db()
        self.assertIn(self.policy.status, {PolicyStatus.ACTIVE, PolicyStatus.SCHEDULED})

    def test_new_simulation_of_same_configuration_requires_fresh_publication_review(self):
        def signal(index):
            now = timezone.now() - timedelta(hours=1)
            record_signal(
                signal_id=f"f5-observation-{index}", signal_kind="access.used",
                object_type="occurrence", object_id=f"f5-occurrence-{index}",
                outcome_identity=f"f5-outcome-{index}",
                occurred_at=now, available_at=now, values={"count": 1},
                contributors=[{"subject_type": "profile", "subject_id": str(self.operator.pk),
                               "causal_mode": "enable", "weight": "1"}],
            )
        original = active_policy()
        ledger_count = RecognitionLedgerEntry.objects.count()
        signal(1)
        self._simulate()
        configuration = policy_configuration_fingerprint(self.policy)
        path = reverse("platform_web:recognition-action", kwargs={"pk": self.policy.pk, "action": "publish"})
        first = self.client.get(path)
        old_confirmation = first.context["expected_configuration"]
        first_proof = first.context["publication_review"]
        self.assertTrue(first_proof["current"])
        self.assertContains(first, "Simulation examinée")
        self.assertNotIn("recognition_ledger", first.context)
        self.assertIsNotNone(first_proof["starts_at"])
        self.assertIsNotNone(first_proof["ends_at"])
        signal(2)
        self._simulate()
        self.assertEqual(policy_configuration_fingerprint(self.policy), configuration)
        second = self.client.get(path)
        current = second.context["publication_review"]
        self.assertNotEqual(first_proof["simulation_audit_id"], current["simulation_audit_id"])
        self.assertNotEqual(old_confirmation, second.context["expected_configuration"])
        self.assertEqual(current["summary"]["signals"], first_proof["summary"]["signals"] + 1)
        self.assertGreater(current["summary"]["projected_credits"], first_proof["summary"]["projected_credits"])
        self.assertEqual(RecognitionLedgerEntry.objects.count(), ledger_count)

        rejected = self._decision("publish", PolicyStatus.SIMULATED, old_confirmation)
        self.assertEqual(rejected.status_code, 409)
        self.assertEqual(self._decision("publish", PolicyStatus.SIMULATED).status_code, 302)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.status, PolicyStatus.ACTIVE)
        audit = OperationsAuditLog.objects.get(target_id=str(self.policy.pk), action="recognition.policy_published")
        self.assertEqual(audit.metadata["simulation_audit_id"], current["simulation_audit_id"])
        self.assertEqual(policy_for_fact(at=self.policy.effective_from), self.policy)
        if original is not None:
            self.assertEqual(policy_for_fact(at=self.policy.effective_from - timedelta(microseconds=1)), original)
        self.assertEqual(RecognitionLedgerEntry.objects.count(), ledger_count)
        self.assertEqual(RecognitionSignal.objects.filter(signal_id__startswith="f5-observation-", processed_at__isnull=True).count(), 2)

    def test_publication_rejects_period_that_has_already_ended(self):
        self.policy.effective_until = timezone.now() - timedelta(days=1)
        self.policy.save()
        self._simulate()
        previous = active_policy()
        result = self._decision("publish", PolicyStatus.SIMULATED)
        self.assertContains(result, "fin de validité", status_code=409)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.status, PolicyStatus.SIMULATED)
        self.assertEqual(active_policy(), previous)
        self.assertFalse(OperationsAuditLog.objects.filter(
            target_id=str(self.policy.pk), action__in=["recognition.policy_published", "recognition.policy_scheduled"],
        ).exists())

    def test_technical_fallback_also_requires_current_simulation_review(self):
        self.operator.is_staff = True
        self.operator.save(update_fields=["is_staff"])
        self._simulate()
        admin_path = reverse("admin:recognition_recognitionpolicy_changelist")
        payload = {"action": "publish_or_schedule", "_selected_action": str(self.policy.pk), "index": "0"}
        confirmation = self.client.post(admin_path, payload)
        first_review = confirmation.context["publication_review"]
        self.assertContains(confirmation, "Simulation examinée")
        self._simulate()
        rejected = self.client.post(admin_path, {
            **payload, "confirm_governance": "1", "reason": "Nouvelle simulation à examiner",
            "expected_status": PolicyStatus.SIMULATED,
            "expected_configuration": confirmation.context["form"].initial["expected_configuration"],
        })
        self.assertTrue(rejected.context["form"].non_field_errors())
        refreshed = self.client.post(admin_path, payload)
        self.assertNotEqual(first_review["simulation_audit_id"], refreshed.context["publication_review"]["simulation_audit_id"])
        self.assertEqual(self.client.post(admin_path, {
            **payload, "confirm_governance": "1", "reason": "Simulation actuelle examinée",
            "expected_status": PolicyStatus.SIMULATED,
            "expected_configuration": refreshed.context["form"].initial["expected_configuration"],
        }).status_code, 302)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.status, PolicyStatus.ACTIVE)
