"""Current checkpoint acknowledgment is not final confirmation or merge authority."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient
from topics.models import ProfileInterest, Topic

from accounts.device_accounts import DEVICE_COOKIE_NAME, _hash_device_key
from accounts.merge_consents import accept_merge_request, create_merge_request, withdraw_merge_request
from accounts.merge_identity_declarations import own_identity_declaration, record_identity_declaration
from accounts.merge_plan import build_merge_dry_run_plan, record_merge_review_checkpoint
from accounts.merge_preflight import EXECUTION_BLOCKERS
from accounts.merge_preparation_ack import (
    assess_final_readiness, own_preparation_review, record_preparation_acknowledgement,
)
from accounts.models import AccountMergePreparationAcknowledgement, AccountMergeReviewCheckpoint, UserDevice

PASSWORD = "Synthetic-Q07-Preparation-Ack!"
DEVICE = "q07-preparation-ack-browser"


class PreparationAcknowledgementTests(TestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.source, self.target, self.other = [
            User.objects.create_user(username=f"q07-ack-{name}", password=PASSWORD)
            for name in ("source", "target", "other")]
        for user in (self.source, self.target):
            UserDevice.objects.create(user=user, device_key_hash=_hash_device_key(DEVICE),
                                      device_name="Synthetic browser", device_type="web")
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)

    def checkpoint(self):
        return record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)

    def option(self, actor):
        return own_preparation_review(actor=actor, request_id=self.req.pk)

    def record(self, actor, disposition="acknowledge", revision=None):
        return record_preparation_acknowledgement(actor=actor, request_id=self.req.pk,
            revision=revision or self.option(actor)["revision"], disposition=disposition)

    def plan(self):
        return build_merge_dry_run_plan(actor=self.target, request_id=self.req.pk)

    def test_empty_source_all_acknowledged_still_no_final_confirmation_or_execution(self):
        with self.assertRaises(ValidationError):
            self.option(self.source)
        checkpoint = self.checkpoint()
        self.assertEqual(checkpoint.schema_version, 13)
        initial = self.plan()
        with self.assertRaises(PermissionDenied):
            build_merge_dry_run_plan(actor=self.source, request_id=self.req.pk)
        with self.assertRaises(PermissionDenied):
            self.option(self.other)
        source = self.option(self.source)
        target = self.option(self.target)
        self.assertEqual(source["sequence"], target["sequence"])
        self.assertNotEqual(source["revision"], target["revision"])
        with self.assertRaises(ValidationError):
            self.record(self.target, revision=source["revision"])
        first = self.record(self.source)
        self.assertFalse(self.option(self.target)["all_acknowledged"])
        self.record(self.target)
        for actor in (self.source, self.target):
            state = self.option(actor)
            self.assertTrue(state["all_acknowledged"])
            self.assertFalse(state["final_confirmation_available"])
            self.assertFalse(state["execution_available"])
            self.assertEqual(len(state["families"]), 6)
            self.assertNotIn(checkpoint.observation_fingerprint, str(state))
        self.assertEqual(self.plan(), initial)
        result = assess_final_readiness(self.plan())
        self.assertTrue(set(EXECUTION_BLOCKERS) <= set(result["blockers"]))
        self.assertFalse(result["final_plan_available"])
        self.assertFalse(result["owner_review_complete"])
        self.assertFalse(self.plan()["identity"]["source_deactivation_authorized"])
        self.assertEqual(self.plan()["mutations"], [])
        self.assertEqual(self.record(self.source).pk, first.pk)
        for user in (self.source, self.target):
            user.refresh_from_db()
            self.assertTrue(user.is_active)
        self.assertEqual(AccountMergeReviewCheckpoint.objects.count(), 1)
        self.assertEqual(AccountMergePreparationAcknowledgement.objects.count(), 2)

    def test_ack_history_withdraw_stale_choice_and_no_final_choice(self):
        self.checkpoint()
        old = self.option(self.source)["revision"]
        first = self.record(self.source, revision=old)
        self.record(self.target)
        with self.assertRaises(ValidationError):
            self.record(self.source, "withdraw", old)
        second = self.record(self.source, "withdraw")
        self.assertEqual(second.sequence, 2)
        self.assertFalse(self.option(self.target)["all_acknowledged"])
        with self.assertRaises(ValidationError):
            self.record(self.source, "execute")
        with self.assertRaises(ValidationError):
            self.record(self.target, "final_confirm")
        with self.assertRaises(ValidationError):
            first.save()
        with self.assertRaises(ValidationError):
            first.delete()
        first.refresh_from_db()
        self.assertEqual(first.disposition, "acknowledge")

    def test_owner_change_and_reconsent_require_fresh_checkpoint(self):
        old = self.checkpoint()
        self.record(self.source)
        stale = self.option(self.target)["revision"]
        record_identity_declaration(actor=self.source, request_id=self.req.pk,
            revision=own_identity_declaration(actor=self.source, request_id=self.req.pk)["revision"],
            disposition="declare_common")
        with self.assertRaises(ValidationError):
            self.option(self.source)
        with self.assertRaises(ValidationError):
            self.record(self.target, revision=stale)
        new = self.checkpoint()
        self.assertEqual(new.sequence, old.sequence+1)
        self.assertIsNone(self.option(self.source)["disposition"])
        self.assertFalse(self.option(self.target)["all_acknowledged"])
        self.record(self.source)
        self.record(self.target)
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)
        with self.assertRaises(ValidationError):
            self.option(self.target)
        self.checkpoint()
        self.assertFalse(self.option(self.target)["all_acknowledged"])
        self.assertEqual(old.participant_acknowledgements.count(), 1)
        self.assertEqual(new.participant_acknowledgements.count(), 2)
        withdraw_merge_request(actor=self.source, request_id=self.req.pk)
        with self.assertRaises(ValidationError):
            self.option(self.target)

    def test_explicit_web_ack_no_final_post_or_private_cross_account_projection(self):
        private_topic = Topic.objects.create(code="q07-private-ack-fixture", label="PRIVATE acknowledgement interest")
        private_interest = ProfileInterest.objects.create(profile=self.source, topic=private_topic, is_public=False)
        checkpoint = self.checkpoint()
        path = reverse("account:merge-preparation")
        client = Client()
        client.force_login(self.source)
        client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        self.assertContains(client.get(path), "Examiner la version actuelle")
        self.assertNotContains(client.get(path), checkpoint.observation_fingerprint)
        with patch("accounts.merge_preparation_ack._build_current_observation") as expensive:
            client.get(path)
            expensive.assert_not_called()
        data = {"profile":self.source.pk,"request_id":self.req.pk,"action":"review-ack-preview"}
        preview = client.post(path, data)
        self.assertEqual(preview.status_code, 200)
        self.assertContains(preview, "Cet examen reste partiel")
        self.assertNotContains(preview, checkpoint.observation_fingerprint)
        target_client = Client()
        target_client.force_login(self.target)
        target_client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        target_preview = target_client.post(path, {"profile":self.target.pk,"request_id":self.req.pk,
            "action":"review-ack-preview"})
        self.assertEqual(target_preview.status_code, 200)
        self.assertNotContains(target_preview, private_topic.label)
        self.assertNotContains(target_preview, str(private_interest.pk))
        self.assertNotContains(target_preview, checkpoint.observation_fingerprint)
        data.update(action="review-ack-choice", disposition="acknowledge", revision=self.option(self.source)["revision"])
        self.assertEqual(client.post(path, data).status_code, 302)
        self.assertEqual(AccountMergePreparationAcknowledgement.objects.count(), 1)
        data.update(action="final-confirm")
        self.assertEqual(client.post(path, data).status_code, 400)
        data.update(action="execute")
        self.assertEqual(client.post(path, data).status_code, 400)
        api = APIClient()
        api.force_authenticate(user=self.target)
        response = api.get("/api/v1/accounts/account/merge/preparation/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(checkpoint.observation_fingerprint, str(response.json()))
        self.assertNotIn("all_acknowledged", str(response.json()))
        client.cookies.pop(DEVICE_COOKIE_NAME)
        data.update(action="review-ack-preview")
        self.assertEqual(client.post(path, data).status_code, 403)


@skipUnless(connection.vendor == "postgresql", "Verrous PostgreSQL requis.")
class PreparationAckConcurrencyTests(TransactionTestCase):
    serialized_rollback = True

    def test_same_revision_two_ack_posts_only_one_current_record(self):
        User = get_user_model()
        source, target = [User.objects.create_user(username=f"q07-ack-concurrent-{name}", password=PASSWORD)
                          for name in ("source", "target")]
        req = create_merge_request(actor=target, source_user_ids=[source.pk], password=PASSWORD)
        accept_merge_request(actor=source, request_id=req.pk, password=PASSWORD)
        checkpoint = record_merge_review_checkpoint(actor=target, request_id=req.pk)
        revision = own_preparation_review(actor=source, request_id=req.pk)["revision"]
        barrier = Barrier(2)
        def submit(disposition):
            close_old_connections()
            try:
                actor = User.objects.get(pk=source.pk)
                barrier.wait(timeout=10)
                record_preparation_acknowledgement(actor=actor, request_id=req.pk,
                                                  revision=revision, disposition=disposition)
                return "recorded"
            except ValidationError:
                return "stale"
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(submit, ("acknowledge", "withdraw")))
        self.assertCountEqual(outcomes, ["recorded", "stale"])
        self.assertEqual(checkpoint.participant_acknowledgements.count(), 1)
