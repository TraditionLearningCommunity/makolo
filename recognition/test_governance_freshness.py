"""A human can publish only the Recognition configuration actually simulated."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from operations.models import OperationsAuditLog
from recognition.models import RecognitionPolicy, RecognitionRule, PolicyStatus, RecognitionLedgerEntry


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
