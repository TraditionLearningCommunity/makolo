"""Participant-controlled declarations, not a same-person proof or validation."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.device_accounts import DEVICE_COOKIE_NAME, _hash_device_key
from accounts.merge_consents import accept_merge_request, create_merge_request, withdraw_merge_request
from accounts.merge_identity_declarations import own_identity_declaration, record_identity_declaration
from accounts.merge_plan import build_merge_dry_run_plan, record_merge_review_checkpoint
from accounts.models import AccountMergeIdentityDeclaration, AccountMergeReviewCheckpoint, UserDevice
from authorization.models import Mandate
from notifications.models import Notification
from trust.models import VerificationClaim

PASSWORD = "Synthetic-Q07-declaration-only!"
DEVICE = "q07-declaration-browser"


class IdentityDeclarationTests(TestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.source, self.target, self.other = [
            User.objects.create_user(username=f"q07-declaration-{name}", password=PASSWORD)
            for name in ("source", "target", "other")]
        for user in (self.source, self.target):
            UserDevice.objects.create(user=user, device_key_hash=_hash_device_key(DEVICE),
                                      device_name="Synthetic browser", device_type="web")
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)

    def consent(self):
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)

    def option(self, actor):
        return own_identity_declaration(actor=actor, request_id=self.req.pk)

    def record(self, actor, disposition, revision=None):
        return record_identity_declaration(
            actor=actor, request_id=self.req.pk, disposition=disposition,
            revision=revision if revision is not None else self.option(actor)["revision"],
        )

    def plan(self):
        return build_merge_dry_run_plan(actor=self.target, request_id=self.req.pk)

    def test_declarations_do_not_bind_another_account_or_prove_identity(self):
        with self.assertRaises(ValidationError):
            self.option(self.source)
        self.consent()
        before = (list(Mandate.objects.order_by("pk").values()),
                  VerificationClaim.objects.count(), Notification.objects.count())
        for actor in (self.source, self.target):
            self.assertIsNone(self.option(actor)["disposition"])
        source_token = self.option(self.source)["revision"]
        with self.assertRaises(ValidationError):
            self.record(self.target, "declare_common", source_token)
        with self.assertRaises(ValidationError):
            self.record(self.source, "approve")
        with self.assertRaises(PermissionDenied):
            self.option(self.other)
        self.record(self.source, "declare_common")
        self.assertIsNone(self.option(self.target)["disposition"])
        self.record(self.target, "declare_common")
        plan = self.plan()
        self.assertFalse(plan["identity"]["common_person_established"])
        self.assertFalse(plan["identity"]["identity_continuity_authorized"])
        self.assertEqual(set(plan["identity_declaration_observation"]), {"opaque_revision"})
        self.assertFalse(plan["execution_available"])
        self.assertEqual(plan["mutations"], [])
        self.assertEqual((list(Mandate.objects.order_by("pk").values()),
                          VerificationClaim.objects.count(), Notification.objects.count()), before)

    def test_history_stale_revisions_and_revoked_consent(self):
        self.consent()
        first_revision = self.option(self.source)["revision"]
        first = self.record(self.source, "declare_common", first_revision)
        with self.assertRaises(ValidationError):
            self.record(self.source, "request_review", first_revision)
        latest = self.option(self.source)["revision"]
        self.assertEqual(self.record(self.source, "declare_common", latest).pk, first.pk)
        second = self.record(self.source, "request_review", latest)
        self.assertEqual(second.sequence, 2)
        third = self.record(self.source, "withhold")
        self.assertEqual(third.sequence, 3)
        with self.assertRaises(ValidationError):
            first.save()
        with self.assertRaises(ValidationError):
            first.delete()
        stale = self.option(self.source)["revision"]
        self.consent()
        self.assertIsNone(self.option(self.source)["disposition"])
        with self.assertRaises(ValidationError):
            self.record(self.source, "declare_common", stale)
        self.target.set_password("changed-synthetic-only!")
        self.target.save(update_fields=["password"])
        with self.assertRaises(ValidationError):
            self.option(self.source)
        withdraw_merge_request(actor=self.source, request_id=self.req.pk)
        with self.assertRaises(ValidationError):
            self.option(self.source)
        self.assertEqual(AccountMergeIdentityDeclaration.objects.count(), 3)

    def test_scope_changes_and_versioned_observation(self):
        self.consent()
        old = AccountMergeReviewCheckpoint.objects.create(request=self.req, sequence=1,
             schema_version=8, observation_fingerprint="a"*64)
        first = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual((first.schema_version, first.sequence), (13, 2))
        self.record(self.source, "request_review")
        next_review = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual(next_review.sequence, 3)
        self.assertNotEqual(first.observation_fingerprint, next_review.observation_fingerprint)
        self.assertEqual(record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk).pk, next_review.pk)
        old.refresh_from_db()
        self.assertEqual((old.schema_version, old.observation_fingerprint), (8, "a"*64))
        old_token = self.option(self.source)["revision"]
        withdraw_merge_request(actor=self.source, request_id=self.req.pk)
        new_req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk, self.other.pk], password=PASSWORD)
        self.req = new_req
        self.consent()
        accept_merge_request(actor=self.other, request_id=new_req.pk, password=PASSWORD)
        self.assertIsNone(self.option(self.source)["disposition"])
        with self.assertRaises(ValidationError):
            self.record(self.source, "declare_common", old_token)

    def test_web_choices_are_own_and_api_does_not_disclose_declaration(self):
        self.consent()
        url = reverse("account:merge-preparation")
        source_client = Client()
        source_client.force_login(self.source)
        source_client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        source_option = self.option(self.source)
        self.assertContains(source_client.get(url), source_option["revision"])
        data = {"profile": self.source.pk, "request_id": self.req.pk,
                "action": "identity-declaration", "revision": source_option["revision"],
                "disposition": "request_review"}
        self.assertEqual(source_client.post(url, data).status_code, 302)
        self.assertContains(source_client.get(url), 'value="request_review" required checked')
        target_client = Client()
        target_client.force_login(self.target)
        target_client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        target_page = target_client.get(url)
        self.assertNotContains(target_page, 'value="request_review" required checked')
        self.assertNotContains(target_page, self.option(self.source)["revision"])
        self.assertEqual(target_client.post(url, data).status_code, 403)
        for actor in (self.source, self.target, self.other):
            api = APIClient()
            api.force_authenticate(user=actor)
            response = api.get("/api/v1/accounts/account/merge/preparation/")
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("request_review", str(response.json()))
            self.assertNotIn("opaque_revision", str(response.json()))
        # Remembered device proof is necessary in the browser, not just a form field.
        source_client.cookies.pop(DEVICE_COOKIE_NAME)
        data["revision"] = self.option(self.source)["revision"]
        self.assertEqual(source_client.post(url, data).status_code, 403)


@skipUnless(connection.vendor == "postgresql", "Verrous PostgreSQL requis.")
class DeclarationConcurrencyTests(TransactionTestCase):
    serialized_rollback = True

    def test_same_revision_two_choices_one_write(self):
        User = get_user_model()
        source = User.objects.create_user(username="q07-concurrent-declaration-source", password=PASSWORD)
        target = User.objects.create_user(username="q07-concurrent-declaration-target", password=PASSWORD)
        req = create_merge_request(actor=target, source_user_ids=[source.pk], password=PASSWORD)
        accept_merge_request(actor=source, request_id=req.pk, password=PASSWORD)
        revision = own_identity_declaration(actor=source, request_id=req.pk)["revision"]
        barrier = Barrier(2)
        def choice(disposition):
            close_old_connections()
            try:
                actor = User.objects.get(pk=source.pk)
                barrier.wait(timeout=10)
                record_identity_declaration(actor=actor, request_id=req.pk,
                     revision=revision, disposition=disposition)
                return "accepted"
            except ValidationError:
                return "stale"
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(choice, ("declare_common", "withhold")))
        self.assertCountEqual(results, ["accepted", "stale"])
        self.assertEqual(AccountMergeIdentityDeclaration.objects.filter(participant__request=req).count(), 1)
