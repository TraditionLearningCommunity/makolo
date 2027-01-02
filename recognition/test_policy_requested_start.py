"""F16: owner-backed requested start, simulation and effective publication."""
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
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from recognition.draft_edit_services import draft_schedule_review, edit_policy_requested_start
from recognition.governance_services import (policy_configuration_fingerprint, policy_draft_preparation_review,
    policy_publication_review, prepare_policy_draft, publish_policy_for_actor, record_policy_simulation)
from recognition.models import PolicyStatus, RecognitionCursor, RecognitionLedgerEntry, RecognitionPolicy, RecognitionSignal
from recognition.runtime import active_policy, activate_due_policy, policy_for_fact
from recognition.test_policy_draft_preparation import make_reference


class PolicyRequestedStartTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="requested-start-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.source = make_reference()
        self.policy = prepare_policy_draft(actor=self.operator, source_id=self.source.pk,
            confirmation=policy_draft_preparation_review(actor=self.operator, source=self.source)["confirmation"],
            reason="Préparation synthétique")
        self.client.force_login(self.operator)
        self.edit = reverse("platform_web:recognition-edit", args=[self.policy.pk])
        self.simulate_url = reverse("platform_web:recognition-action", args=[self.policy.pk, "simulate"])
        self.publish_url = reverse("platform_web:recognition-action", args=[self.policy.pk, "publish"])

    def payload(self, desired=None):
        page = self.client.get(self.edit)
        self.assertContains(page, timezone.get_current_timezone_name())
        self.assertContains(page, "Prise d’effet souhaitée")
        return {"action": "requested_start", "mode": "date" if desired else "automatic",
            "effective_from": timezone.localtime(desired).strftime("%Y-%m-%dT%H:%M:%S") if desired else "",
            "schedule_confirmation": page.context["schedule_confirmation"], "schedule_reason": "Date synthétique",
            "schedule_confirm": "1"}

    def simulate(self):
        self.policy.refresh_from_db()
        page = self.client.get(self.simulate_url)
        result = self.client.post(self.simulate_url, {"expected_status": self.policy.status,
            "expected_configuration": page.context["expected_configuration"], "reason": "Simulation synthétique", "confirm": "1"})
        self.assertEqual(result.status_code, 302)
        self.policy.refresh_from_db()
        return self.client.get(self.publish_url).context["publication_review"]

    def publish(self, token):
        return self.client.post(self.publish_url, {"expected_status": "simulated", "expected_configuration": token,
            "reason": "Publication synthétique", "confirm": "1"})

    def test_requested_start_requires_fresh_simulation_and_owner_boundary(self):
        now = timezone.now().replace(microsecond=0)
        desired_first = now + timedelta(hours=26)
        desired_second = now + timedelta(hours=30)
        RecognitionCursor.objects.update_or_create(pk="recognition-v1", defaults={"policy_version": self.source.version_key,
            "window_size_hours": 24, "last_completed_end": now})
        ledger = RecognitionLedgerEntry.objects.count()
        signals = RecognitionSignal.objects.count()
        with timezone.override("Africa/Lubumbashi"):
            payload = self.payload(desired_first)
            self.assertEqual(self.client.post(self.edit, payload).status_code, 302)
            self.policy.refresh_from_db()
            self.assertEqual(self.policy.effective_from, desired_first)
            self.assertEqual(self.policy.status, PolicyStatus.DRAFT)
            self.assertEqual(active_policy(at=now), self.source)
            self.assertEqual(self.client.post(self.edit, payload).status_code, 409)
            first = self.simulate()
            self.assertTrue(first["current"])
            catalogue = self.client.get(reverse("platform_web:recognition"), {"policy_q": self.policy.version_key})
            self.assertContains(catalogue, "Date souhaitée")
            review_page = self.client.get(self.publish_url)
            self.assertContains(review_page, "Date souhaitée")
            self.assertContains(review_page, "Prise d’effet estimée")
            self.assertContains(review_page, "+0200")
            self.assertEqual(self.client.post(self.edit, self.payload(desired_second)).status_code, 302)
            self.policy.refresh_from_db()
            self.assertEqual(self.policy.status, PolicyStatus.SIMULATED)
            self.assertEqual(self.policy.effective_from, desired_second)
            self.assertFalse(policy_publication_review(actor=self.operator, policy=self.policy)["current"])
            self.assertEqual(self.publish(first["confirmation"]).status_code, 409)
            second = self.simulate()
            self.assertTrue(second["current"])
            self.assertNotEqual(first["configuration_fingerprint"], second["configuration_fingerprint"])
            self.assertEqual(self.publish(first["confirmation"]).status_code, 409)
            self.assertEqual(self.publish(second["confirmation"]).status_code, 302)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.status, PolicyStatus.SCHEDULED)
        self.assertEqual(self.policy.effective_from, now + timedelta(hours=48))
        self.assertEqual(active_policy(at=now), self.source)
        self.assertEqual(self.client.get(self.edit).status_code, 404)
        # Scheduling is not activation. Owner waits until its cursor has
        # completed the window at the effective boundary, even when due.
        cursor = RecognitionCursor.objects.get(pk="recognition-v1")
        self.assertEqual(activate_due_policy(now=self.policy.effective_from, cursor=cursor), self.source)
        self.assertEqual(policy_for_fact(at=self.policy.effective_from), self.source)
        cursor.last_completed_end = self.policy.effective_from
        cursor.save(update_fields=["last_completed_end"])
        self.assertEqual(activate_due_policy(now=self.policy.effective_from, cursor=cursor), self.policy)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.status, PolicyStatus.ACTIVE)
        self.assertEqual(policy_for_fact(at=self.policy.effective_from-timedelta(microseconds=1)), self.source)
        self.assertEqual(policy_for_fact(at=self.policy.effective_from), self.policy)
        self.assertEqual(RecognitionLedgerEntry.objects.count(), ledger)
        self.assertEqual(RecognitionSignal.objects.count(), signals)
        audits = OperationsAuditLog.objects.filter(action="recognition.policy_requested_start_edited",
            target_id=str(self.policy.pk)).order_by("created_at")
        self.assertEqual(audits.count(), 2)
        self.assertIsNone(audits[0].before["effective_from"])
        self.assertEqual(audits[1].before["configuration_v1"], first["configuration_fingerprint"])
        self.assertTrue(audits[1].before["simulation_current"])
        self.assertFalse(audits[1].after["simulation_current"])
        self.assertEqual(audits[1].after["configuration_v1"], second["configuration_fingerprint"])

    def test_clear_date_and_validation_preserve_end_and_authority(self):
        desired = timezone.now().replace(microsecond=0) + timedelta(days=3)
        self.policy.effective_until = desired + timedelta(days=1)
        self.policy.save(update_fields=["effective_until"])
        with timezone.override("Africa/Lubumbashi"):
            payload = self.payload(desired)
            with timezone.override("UTC"):
                self.assertEqual(self.client.post(self.edit, payload).status_code, 409)
            self.assertEqual(self.client.post(self.edit, {**payload, "effective_from": "2027-01-04T10:00:00+02:00"}).status_code, 400)
            self.assertEqual(self.client.post(self.edit, {**payload, "effective_until": "invented"}).status_code, 400)
            self.assertEqual(self.client.post(self.edit, self.payload(desired + timedelta(days=2))).status_code, 409)
            self.assertEqual(self.client.post(self.edit, payload).status_code, 302)
            self.policy.refresh_from_db()
            self.assertEqual(self.policy.effective_from, desired)
            self.assertEqual(self.policy.effective_until, desired + timedelta(days=1))
            self.simulate()
            self.assertEqual(self.client.post(self.edit, self.payload()).status_code, 302)
            self.policy.refresh_from_db()
            self.assertIsNone(self.policy.effective_from)
            self.assertEqual(self.policy.effective_until, desired + timedelta(days=1))
            self.assertFalse(policy_publication_review(actor=self.operator, policy=self.policy)["current"])
            review = self.payload(desired)
            revoke_mandate(mandate=self.mandate)
            self.assertEqual(self.client.post(self.edit, review).status_code, 403)
        self.policy.refresh_from_db()
        self.assertIsNone(self.policy.effective_from)
        self.assertEqual(self.policy.status, PolicyStatus.SIMULATED)


@skipUnless(connection.vendor == "postgresql", "PostgreSQL row locks required")
class PolicyRequestedStartConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def test_requested_date_edit_and_reviewed_publication_cannot_both_win(self):
        from test_support.platform_authority import grant_test_platform_permissions
        actor = get_user_model().objects.create_user(username="requested-date-race")
        grant_test_platform_permissions(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE,
            PermissionCode.PLATFORM_RECOGNITION_POLICY_PUBLISH)
        policy = RecognitionPolicy.objects.create(code="requested-date-race", name="Fixture")
        record_policy_simulation(actor=actor, policy_id=policy.pk, expected_status=policy.status,
            expected_configuration=policy_configuration_fingerprint(policy), reason="Simulation synthétique")
        policy.refresh_from_db()
        edit = draft_schedule_review(actor=actor, policy=policy)["confirmation"]
        publication = policy_publication_review(actor=actor, policy=policy)["confirmation"]
        desired = timezone.now() + timedelta(days=3)
        barrier, lock = Barrier(2), Lock()
        results = []

        def decide(action):
            close_old_connections()
            try:
                operator = get_user_model().objects.get(pk=actor.pk)
                barrier.wait(timeout=10)
                if action == "edit":
                    edit_policy_requested_start(actor=operator, policy_id=policy.pk, effective_from=desired, confirmation=edit,
                        reason="Préparation synthétique")
                else:
                    publish_policy_for_actor(actor=operator, policy_id=policy.pk, expected_status=PolicyStatus.SIMULATED,
                        expected_configuration=publication, reason="Publication synthétique")
                result = "ok"
            except ValidationError:
                result = "stale"
            except Exception as exc:
                result = repr(exc)
            finally:
                connections.close_all()
            with lock:
                results.append((action, result))

        workers = [Thread(target=decide, args=(action,)) for action in ("edit", "publish")]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=30)
        self.assertFalse(any(worker.is_alive() for worker in workers))
        self.assertCountEqual([result for _, result in results], ["ok", "stale"])
        policy.refresh_from_db()
        if dict(results)["edit"] == "ok":
            self.assertEqual(policy.status, PolicyStatus.SIMULATED)
            self.assertEqual(policy.effective_from, desired)
            self.assertFalse(policy_publication_review(actor=actor, policy=policy)["current"])
        else:
            self.assertIn(policy.status, (PolicyStatus.ACTIVE, PolicyStatus.SCHEDULED))
            self.assertNotEqual(policy.effective_from, desired)
