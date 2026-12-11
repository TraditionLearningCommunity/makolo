import re
from datetime import timedelta
from unittest.mock import patch

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from accounts.models import EmailVerificationRequest
from accounts.services import request_password_reset, reset_password

User = get_user_model()
API = "/api/v1/accounts/auth/email/"
PASSWORD = "Strong-account-password-2026!"


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", MAKOLO_PUBLIC_BASE_URL="https://makolo.test")
class EmailVerificationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = User.objects.create_user(username="amina", password=PASSWORD)
        self.client.force_login(self.user)

    def token(self):
        return re.search(r"/account/email/confirm/#([A-Za-z0-9_-]{43})", mail.outbox[-1].body).group(1)

    def start(self, email="amina@example.com"):
        return self.client.post(API, {"email": email, "password": PASSWORD})

    def test_signup_remains_optional_without_email_or_delivery(self):
        self.client.logout()
        response = self.client.post("/api/v1/accounts/auth/register/", {
            "username": "sans-mail", "password": PASSWORD, "password_confirm": PASSWORD,
        })
        self.assertEqual(response.status_code, 201)
        self.assertFalse(getattr(mail, "outbox", []))
        self.assertIsNone(User.objects.get(username="sans-mail").email)

    def test_add_requires_password_and_confirmation(self):
        self.assertEqual(self.client.post(API, {"email": "amina@example.com"}).status_code, 400)
        self.assertEqual(self.start().status_code, 200)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.email)
        token = self.token()
        self.assertNotEqual(EmailVerificationRequest.objects.get(user=self.user).digest, token)
        self.client.logout()
        url = reverse("account:email-confirm")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.user.refresh_from_db()
        self.assertFalse(self.user.email_verified)
        self.assertContains(self.client.post(url, {"token": token}), "Adresse e-mail vérifiée.")
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "amina@example.com")
        self.assertTrue(self.user.email_verified)
        self.assertTrue(EmailAddress.objects.filter(user=self.user, email=self.user.email, verified=True, primary=True).exists())
        self.assertContains(self.client.post(url, {"token": token}), "Confirmation indisponible")

    def test_change_keeps_previous_recovery_until_confirmed(self):
        self.user.email = "old@example.com"
        self.user.email_verified = True
        self.user.save()
        EmailAddress.objects.create(user=self.user, email=self.user.email, verified=True, primary=True)
        self.assertEqual(self.start().status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "old@example.com")
        self.assertTrue(self.user.email_verified)
        self.client.post(reverse("account:email-confirm"), {"token": self.token()})
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "amina@example.com")
        self.assertFalse(EmailAddress.objects.filter(user=self.user, email="old@example.com").exists())

    def test_own_unverified_email_can_be_confirmed_without_password(self):
        self.user.email = "amina@example.com"
        self.user.save()
        self.assertEqual(self.client.post(API, {"email": self.user.email}).status_code, 200)

    def test_resend_invalidates_old_token_and_expiry_rejects_new_one(self):
        self.assertEqual(self.start().status_code, 200)
        old = self.token()
        self.assertEqual(self.start().status_code, 429)
        EmailVerificationRequest.objects.filter(user=self.user).update(last_requested_at=timezone.now() - timedelta(minutes=2))
        self.assertEqual(self.start().status_code, 200)
        new = self.token()
        self.assertNotEqual(old, new)
        url = reverse("account:email-confirm")
        self.assertContains(self.client.post(url, {"token": old}), "Confirmation indisponible")
        EmailVerificationRequest.objects.filter(user=self.user).update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertContains(self.client.post(url, {"token": new}), "Confirmation indisponible")

    def test_other_account_email_cannot_be_claimed(self):
        User.objects.create_user(username="other", email="other@example.com", email_verified=True)
        self.assertEqual(self.start("other@example.com").status_code, 400)
        self.assertFalse(getattr(mail, "outbox", []))

    def test_password_reset_only_verified_address(self):
        self.user.email = "amina@example.com"
        self.user.save()
        request_password_reset(email=self.user.email)
        self.assertFalse(getattr(mail, "outbox", []))
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        with self.assertRaises(ValidationError):
            reset_password(uid=uid, token=default_token_generator.make_token(self.user), new_password="Different-password-2026!")
        self.user.email_verified = True
        self.user.save()
        request_password_reset(email=self.user.email)
        self.assertEqual(len(mail.outbox), 1)

    def test_delivery_failure_does_not_report_pending(self):
        with patch("accounts.email_verification.mail.send_mail", side_effect=RuntimeError("offline")):
            self.assertEqual(self.start().status_code, 400)
        self.assertIsNone(self.client.get(API).json()["pending_email"])

    def test_anonymous_cannot_request_verification(self):
        self.client.logout()
        self.assertEqual(self.start().status_code, 401)
