"""A recorded simulation is review evidence, not an irreversible publication."""
from datetime import timedelta
from threading import Barrier, Lock, Thread
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from recognition.draft_edit_services import draft_edit_review, edit_policy_draft
from recognition.governance_services import (
    policy_configuration_fingerprint, policy_publication_review, prepare_policy_draft,
    policy_draft_preparation_review, publish_policy_for_actor, record_policy_simulation,
)
from recognition.ingest import record_signal
from recognition.models import PolicyStatus, RecognitionLedgerEntry, RecognitionPolicy, RecognitionSignal
from recognition.runtime import active_policy, policy_for_fact
from recognition.test_policy_draft_preparation import make_reference


class PolicySimulatedEditTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="simulated-edit-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.source = make_reference()
        reviewed = policy_draft_preparation_review(actor=self.operator, source=self.source)
        self.policy = prepare_policy_draft(actor=self.operator, source_id=self.source.pk,
            confirmation=reviewed["confirmation"], reason="Préparation synthétique")
        self.rule = self.policy.rules.get()
        self.client.force_login(self.operator)
        self.edit = reverse("platform_web:recognition-edit", args=[self.policy.pk])
        self.rule_edit = reverse("platform_web:recognition-rule-edit", args=[self.policy.pk, self.rule.pk])
        self.simulate_url = reverse("platform_web:recognition-action", args=[self.policy.pk, "simulate"])
        self.publish_url = reverse("platform_web:recognition-action", args=[self.policy.pk, "publish"])
        now = timezone.now() - timedelta(hours=1)
        record_signal(signal_id="simulated-edit-signal", signal_kind="access.used", object_type="occurrence",
            object_id="simulated-edit-object", outcome_identity="simulated-edit-outcome", occurred_at=now,
            available_at=now, values={"count": 1},
            contributors=[{"subject_type": "profile", "subject_id": str(self.operator.pk),
                           "causal_mode": "enable", "weight": "1"}])

    def simulate(self):
        self.policy.refresh_from_db()
        page = self.client.get(self.simulate_url)
        result = self.client.post(self.simulate_url, {"expected_status": self.policy.status,
            "expected_configuration": page.context["expected_configuration"], "reason": "Simulation synthétique", "confirm": "1"})
        self.assertEqual(result.status_code, 302)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.status, PolicyStatus.SIMULATED)

    def metadata(self):
        response = self.client.get(self.edit)
        self.assertIn("no-store", response["Cache-Control"])
        return {"name": "Politique corrigée", "description": "Correction après simulation", "standard_window_hours": 24,
                "confirmation": response.context["confirmation"], "reason": "Motif de correction", "confirm": "1"}

    def rule_data(self):
        return {"name": "Règle corrigée", "temporal_profile": "pulse", "aggregation": "SUM_DISTINCT_OUTCOME",
                "combination": "additive", "priority": 50, "enabled": "on", "constant_value": "2",
                "confirmation": self.client.get(self.rule_edit).context["confirmation"],
                "reason": "Correction de recette", "confirm": "1"}

    def publish(self, token):
        return self.client.post(self.publish_url, {"expected_status": "simulated", "expected_configuration": token,
            "reason": "Publication synthétique", "confirm": "1"})

    def test_simulation_edit_resimulation_publication_with_old_evidence_rejected(self):
        ledger = RecognitionLedgerEntry.objects.count()
        active = active_policy()
        draft_review = self.metadata()
        self.simulate()
        first = self.client.get(self.publish_url).context["publication_review"]
        self.assertTrue(first["current"])
        self.assertEqual(self.client.post(self.edit, draft_review).status_code, 409)
        catalogue = self.client.get(reverse("platform_web:recognition"), {"policy_q": self.policy.version_key})
        self.assertContains(catalogue, "Corriger la version simulée")
        self.assertContains(self.client.get(self.edit), "Toute modification impose une nouvelle simulation")
        self.assertEqual(self.client.post(self.edit, self.metadata()).status_code, 302)
        self.assertEqual(self.client.post(self.rule_edit, self.rule_data()).status_code, 302)
        self.assertContains(self.client.get(self.edit), "ne correspond plus à la configuration actuelle")
        self.assertEqual(self.client.post(self.rule_edit, self.rule_data() | {"signal_kind": "invented"}).status_code, 400)
        self.assertEqual(self.client.get(reverse("platform_web:recognition-rule-copy", args=[self.policy.pk, self.rule.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("platform_web:recognition-rule-remove", args=[self.policy.pk, self.rule.pk])).status_code, 404)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.status, PolicyStatus.SIMULATED)
        self.assertEqual(active_policy(), active)
        rejected = self.publish(first["confirmation"])
        self.assertEqual(rejected.status_code, 409)
        self.assertContains(rejected, "simulation", status_code=409)
        self.assertEqual(RecognitionLedgerEntry.objects.count(), ledger)
        self.simulate()
        second = self.client.get(self.publish_url).context["publication_review"]
        self.assertTrue(second["current"])
        self.assertNotEqual(second["simulation_audit_id"], first["simulation_audit_id"])
        self.assertNotEqual(second["configuration_fingerprint"], first["configuration_fingerprint"])
        self.assertGreater(second["summary"]["projected_credits"], first["summary"]["projected_credits"])
        self.assertEqual(self.publish(first["confirmation"]).status_code, 409)
        self.assertEqual(self.publish(second["confirmation"]).status_code, 302)
        self.policy.refresh_from_db()
        self.assertEqual(policy_for_fact(at=self.policy.effective_from), self.policy)
        self.assertEqual(policy_for_fact(at=self.policy.effective_from-timedelta(microseconds=1)), active)
        self.assertEqual(self.client.get(self.edit).status_code, 404)
        self.assertEqual(RecognitionLedgerEntry.objects.count(), ledger)
        self.assertTrue(RecognitionSignal.objects.filter(signal_id="simulated-edit-signal", processed_at__isnull=True).exists())
        audit = OperationsAuditLog.objects.filter(action="recognition.policy_draft_edited", target_id=str(self.policy.pk)).order_by("created_at")
        self.assertEqual(audit.count(), 2)
        self.assertEqual(audit.first().before["configuration_v1"], first["configuration_fingerprint"])
        self.assertNotEqual(audit.first().after["configuration_v1"], first["configuration_fingerprint"])
        self.assertTrue(audit.first().before["simulation_current"])
        self.assertFalse(audit.first().after["simulation_current"])
        self.assertEqual(audit.first().after["simulation_id"], first["simulation_audit_id"])

    def test_new_simulation_same_configuration_and_permissions_invalidate_prior_edit(self):
        self.simulate()
        review = self.metadata()
        before = policy_configuration_fingerprint(self.policy)
        self.simulate()
        self.assertEqual(policy_configuration_fingerprint(self.policy), before)
        self.assertEqual(self.client.post(self.edit, review).status_code, 409)
        fresh = self.metadata()
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE).delete()
        self.assertEqual(self.client.get(self.edit).status_code, 200)
        self.assertEqual(self.client.get(self.publish_url).status_code, 403)
        self.assertEqual(self.client.post(self.edit, fresh).status_code, 302)
        second = self.metadata()
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.edit, second).status_code, 403)


@skipUnless(connection.vendor == "postgresql", "Simulated policy edit/publication requires PostgreSQL locks")
class PolicySimulatedEditConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def test_reviewed_edit_and_publication_cannot_both_win(self):
        from test_support.platform_authority import grant_test_platform_permissions

        actor = get_user_model().objects.create_user(username="simulated-edit-race")
        grant_test_platform_permissions(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE,
                                       PermissionCode.PLATFORM_RECOGNITION_POLICY_PUBLISH)
        policy = RecognitionPolicy.objects.create(code="simulated-edit-race", name="Fixture")
        record_policy_simulation(actor=actor, policy_id=policy.pk, expected_status=policy.status,
            expected_configuration=policy_configuration_fingerprint(policy), reason="Simulation de recette")
        policy.refresh_from_db()
        edit_confirmation = draft_edit_review(actor=actor, policy=policy, allow_simulated=True)["confirmation"]
        publication_confirmation = policy_publication_review(actor=actor, policy=policy)["confirmation"]
        barrier, lock = Barrier(2), Lock()
        results = []

        def decide(action):
            close_old_connections()
            try:
                operator = get_user_model().objects.get(pk=actor.pk)
                barrier.wait(timeout=10)
                if action == "edit":
                    edit_policy_draft(actor=operator, policy_id=policy.pk,
                        confirmation=edit_confirmation, reason="Correction concurrente",
                        values={"name": "Modifiée", "description": "", "standard_window_hours": 24})
                else:
                    publish_policy_for_actor(actor=operator, policy_id=policy.pk,
                        expected_status=PolicyStatus.SIMULATED, expected_configuration=publication_confirmation,
                        reason="Publication concurrente")
                result = "ok"
            except ValidationError:
                result = "stale"
            except Exception as exc:
                result = repr(exc)
            finally:
                connections.close_all()
            with lock:
                results.append(result)

        workers = [Thread(target=decide, args=(action,)) for action in ("edit", "publish")]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=30)
        self.assertFalse(any(worker.is_alive() for worker in workers))
        self.assertCountEqual(results, ["ok", "stale"])
        policy.refresh_from_db()
        if policy.status == PolicyStatus.SIMULATED:
            self.assertEqual(policy.name, "Modifiée")
            self.assertFalse(policy_publication_review(actor=actor, policy=policy)["current"])
        else:
            self.assertEqual(policy.name, "Fixture")
            self.assertIn(policy.status, (PolicyStatus.ACTIVE, PolicyStatus.SCHEDULED))
