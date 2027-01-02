import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Event
from time import monotonic, sleep
from unittest import skipUnless
from unittest.mock import patch

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from accounts.email_verification import confirm_email, request_verification
from accounts.google_identity import link_existing_google
from accounts.merge_consents import accept_merge_request, create_merge_request, merge_consent_summary
from accounts.merge_security_epoch import read_account_merge_epoch
from accounts.models import AccountMergeSecurityEpoch, EmailVerificationRequest
from accounts.services import change_password, reset_password

PASSWORD = "Synthetic-Q07-epoch-password!"
NEW_PASSWORD = "Synthetic-Q07-epoch-new-password!"


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                   MAKOLO_PUBLIC_BASE_URL="https://makolo.test")
class SecurityEpochTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.target = User.objects.create_user(username="epoch-target", password=PASSWORD)
        self.source = User.objects.create_user(username="epoch-source", password=PASSWORD,
                                               email="epoch-old@example.test", email_verified=True)
        EmailAddress.objects.create(user=self.source, email=self.source.email, verified=True, primary=True)
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        self.consent()

    def consent(self, password=PASSWORD):
        return accept_merge_request(actor=self.source, request_id=self.req.pk, password=password)

    def current(self):
        return merge_consent_summary(actor=self.source, request_id=self.req.pk)["all_consents_current"]

    def epoch(self):
        return read_account_merge_epoch(self.source.pk)

    def link(self, uid="synthetic-epoch-google"):
        return link_existing_google(uid=uid, claims={}, authenticated_user=self.source)

    def test_link_unlink_roundtrip_cannot_revive_old_proof_and_noop_preserved(self):
        self.assertEqual(self.epoch(), 0)
        self.assertTrue(self.current())
        account = self.link()
        self.assertEqual(self.epoch(), 1)
        self.assertFalse(self.current())
        self.assertEqual(self.link().pk, account.pk)
        self.assertEqual(self.epoch(), 1)
        account.delete()
        self.assertEqual(self.epoch(), 2)
        self.assertFalse(self.current())
        self.consent()
        self.assertTrue(self.current())

    def test_link_and_unlink_rollback_restore_together(self):
        with self.assertRaises(ValidationError):
            with transaction.atomic():
                self.link()
                self.assertEqual(self.epoch(), 1)
                raise ValidationError("synthetic rollback")
        self.assertFalse(SocialAccount.objects.filter(user=self.source).exists())
        self.assertEqual(self.epoch(), 0)
        self.assertTrue(self.current())
        linked = self.link()
        self.consent()
        pk = linked.pk
        before = self.epoch()
        with self.assertRaises(ValidationError):
            with transaction.atomic():
                linked.delete()
                self.assertEqual(self.epoch(), before + 1)
                raise ValidationError("synthetic rollback")
        self.assertTrue(SocialAccount.objects.filter(pk=pk).exists())
        self.assertEqual(self.epoch(), before)
        self.assertTrue(self.current())

    def test_owner_event_failure_rolls_back_binding_in_same_transaction(self):
        with patch("accounts.google_identity.advance_account_merge_epoch", side_effect=RuntimeError("synthetic failure")):
            with self.assertRaises(RuntimeError):
                self.link()
        self.assertFalse(SocialAccount.objects.filter(user=self.source).exists())
        self.assertEqual(self.epoch(), 0)
        self.assertTrue(self.current())
        linked = self.link()
        self.consent()
        pk = linked.pk
        with patch("accounts.merge_security_epoch.advance_account_merge_epoch", side_effect=RuntimeError("synthetic failure")):
            with self.assertRaises(RuntimeError):
                with transaction.atomic():
                    linked.delete()
        self.assertTrue(SocialAccount.objects.filter(pk=pk).exists())
        self.assertEqual(self.epoch(), 1)
        self.assertTrue(self.current())

    def test_v2_digest_obsolete_even_before_any_new_owner_event(self):
        user = self.source
        payload = [
            str(self.req.pk), str(self.req.target_id),
            sorted([str(self.target.pk), str(user.pk)]),
            self.req.expires_at.isoformat(), str(user.pk),
            user.username, user.username_configured, user.password,
            user.username_changed_at.isoformat() if user.username_changed_at else None,
            user.email, user.email_verified, user.phone, user.phone_verified,
            user.is_active, user.is_staff, user.is_superuser, user.require_2fa,
            user.account_locked_until.isoformat() if user.account_locked_until else None,
            list(SocialAccount.objects.filter(user=user).order_by("pk").values_list("pk", "provider", "uid")),
            list(EmailAddress.objects.filter(user=user).order_by("pk").values_list("pk", "email", "verified", "primary")),
        ]
        old = salted_hmac("makolo.accounts.merge-consent.v2",
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            algorithm="sha256").hexdigest()
        self.req.participants.filter(user=user).update(consent_fingerprint=old)
        self.assertFalse(self.current())
        self.assertEqual(self.epoch(), 0)
        self.consent()
        self.assertTrue(self.current())
        self.assertEqual(self.epoch(), 0)

    def _confirm_address(self, address):
        # Exercise the existing one-minute owner limit by moving only the
        # synthetic fixture's previous request time; no production setting.
        EmailVerificationRequest.objects.filter(user=self.source).update(
            last_requested_at=timezone.now() - timedelta(minutes=2))
        self.source.refresh_from_db()
        request_verification(user=self.source, email=address, password=PASSWORD)
        token = re.search(r"/account/email/confirm/#([A-Za-z0-9_-]{43})", mail.outbox[-1].body).group(1)
        confirm_email(token)

    def test_confirmed_recovery_change_advances_epoch_not_failed_or_pending_attempt(self):
        with self.assertRaises(ValidationError):
            request_verification(user=self.source, email="epoch-failure@example.test", password="wrong")
        self.assertEqual(self.epoch(), 0)
        request_verification(user=self.source, email="epoch-new@example.test", password=PASSWORD)
        self.assertEqual(self.epoch(), 0)
        self.assertTrue(self.current())
        token = re.search(r"/account/email/confirm/#([A-Za-z0-9_-]{43})", mail.outbox[-1].body).group(1)
        confirm_email(token)
        self.assertEqual(self.epoch(), 1)
        self.assertFalse(self.current())
        self._confirm_address("epoch-old@example.test")
        self.assertEqual(self.epoch(), 2)
        self.assertFalse(self.current())
        self.consent()
        self.assertTrue(self.current())
        with self.assertRaises(ValidationError):
            request_verification(user=get_user_model().objects.get(pk=self.source.pk),
                                 email="epoch-old@example.test", password=PASSWORD)
        self.assertEqual(self.epoch(), 2)
        self.assertTrue(self.current())

    def test_password_owner_change_and_recovery_advance_no_failed_attempt(self):
        with self.assertRaises(ValidationError):
            change_password(user=self.source, current_password="wrong", new_password=NEW_PASSWORD)
        self.assertEqual(self.epoch(), 0)
        change_password(user=self.source, current_password=PASSWORD, new_password=NEW_PASSWORD)
        self.assertEqual(self.epoch(), 1)
        self.assertFalse(self.current())
        self.consent(NEW_PASSWORD)
        self.source.refresh_from_db()
        uid = urlsafe_base64_encode(force_bytes(self.source.pk))
        token = default_token_generator.make_token(self.source)
        with self.assertRaises(ValidationError):
            reset_password(uid=uid, token="invalid", new_password=PASSWORD)
        self.assertEqual(self.epoch(), 1)
        reset_password(uid=uid, token=token, new_password=PASSWORD)
        self.assertEqual(self.epoch(), 2)
        self.assertFalse(self.current())

    def test_physical_account_cascade_does_not_recreate_epoch(self):
        User = get_user_model()
        other = User.objects.create_user(username="epoch-cascade", password=PASSWORD)
        link_existing_google(uid="synthetic-cascade", claims={}, authenticated_user=other)
        pk = other.pk
        self.assertIsNotNone(read_account_merge_epoch(pk))
        other.delete()
        self.assertFalse(AccountMergeSecurityEpoch.objects.filter(user_id=pk).exists())


@skipUnless(connection.vendor == "postgresql", "PostgreSQL security epoch concurrency")
class ConcurrentSecurityEpochTests(TransactionTestCase):
    serialized_rollback = True

    def setUp(self):
        User = get_user_model()
        self.source = User.objects.create_user(username="epoch-race-source", password=PASSWORD)
        self.target = User.objects.create_user(username="epoch-race-target", password=PASSWORD)
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)

    def test_concurrent_same_link_is_one_epoch_event(self):
        User = get_user_model()
        barrier = Barrier(2)

        def link():
            close_old_connections()
            try:
                actor = User.objects.get(pk=self.source.pk)
                barrier.wait(timeout=10)
                return link_existing_google(uid="synthetic-epoch-race-link", claims={},
                                            authenticated_user=actor).pk
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as executor:
            first, second = executor.submit(link), executor.submit(link)
            self.assertEqual(first.result(timeout=30), second.result(timeout=30))
        self.assertEqual(read_account_merge_epoch(self.source.pk), 1)
        self.assertEqual(SocialAccount.objects.filter(user=self.source).count(), 1)
        self.assertFalse(merge_consent_summary(actor=self.source, request_id=self.req.pk)["all_consents_current"])

    def test_disconnect_and_reproof_serialize_on_real_epoch_row(self):
        User = get_user_model()
        linked = link_existing_google(uid="synthetic-epoch-race-unlink", claims={}, authenticated_user=self.source)
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)
        ready = Event()
        worker = {}

        def unlink():
            close_old_connections()
            try:
                account = SocialAccount.objects.get(pk=linked.pk)
                with connection.cursor() as cursor:
                    cursor.execute("select pg_backend_pid()")
                    worker["pid"] = cursor.fetchone()[0]
                ready.set()
                account.delete()
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=1) as executor:
            with transaction.atomic():
                # Respect the canonical order User rows, then epoch row.
                list(User.objects.select_for_update().filter(
                    pk__in=[self.source.pk, self.target.pk]).order_by("pk"))
                AccountMergeSecurityEpoch.objects.select_for_update().get(user=self.source)
                with connection.cursor() as cursor:
                    cursor.execute("select pg_backend_pid()")
                    blocker = cursor.fetchone()[0]
                future = executor.submit(unlink)
                self.assertTrue(ready.wait(5))
                deadline = monotonic() + 8
                observed = False
                while monotonic() < deadline:
                    with connection.cursor() as cursor:
                        cursor.execute("select pg_blocking_pids(%s)", [worker["pid"]])
                        blockers = cursor.fetchone()[0]
                    if blocker in blockers:
                        observed = True
                        break
                    sleep(0.02)
                self.assertTrue(observed, "Disconnect must wait for locked security epoch")
                accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)
                self.assertEqual(read_account_merge_epoch(self.source.pk), 1)
            future.result(timeout=20)
        self.assertFalse(SocialAccount.objects.filter(user=self.source).exists())
        self.assertEqual(read_account_merge_epoch(self.source.pk), 2)
        self.assertFalse(merge_consent_summary(actor=self.source, request_id=self.req.pk)["all_consents_current"])
