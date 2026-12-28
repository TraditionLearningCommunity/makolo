from unittest.mock import patch

from allauth.socialaccount.models import SocialAccount, SocialApp
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

User = get_user_model()
BASE = "/api/v1/accounts/auth/google/"


class NativeGoogleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        SocialApp.objects.create(provider="google", name="Google", client_id="web-client", secret="test-secret")
        self.claims = {"sub": "google-stable-subject", "email": "amina@example.test",
                       "email_verified": True, "given_name": "Amina", "family_name": "Kivu"}

    def challenge(self):
        return self.client.post(BASE + "challenge/").json()["nonce"]

    def exchange(self, nonce, **extra):
        with patch("accounts.api.google_native.verify_google_token", return_value=self.claims):
            return self.client.post(BASE + "exchange/", {"nonce": nonce, "id_token": "test-token", **extra})

    def test_new_account_requires_identifier_and_reuses_identity(self):
        nonce = self.challenge()
        response = self.exchange(nonce)
        self.assertEqual(response.status_code, 200)
        pending = response.json()
        self.assertTrue(pending["identifier_required"])
        self.assertNotIn("access", pending)
        replayed = self.exchange(nonce)
        self.assertEqual(replayed.status_code, 401)
        self.assertEqual(replayed["WWW-Authenticate"], 'Google realm="Makolo"')
        self.assertNotIn("access", replayed.json())
        ticket = pending["setup_ticket"]
        response = self.client.post(BASE + "complete/", {"setup_ticket": ticket, "username": "amina-kivu"})
        self.assertEqual(response.status_code, 200)
        user_id = response.json()["user"]["id"]
        self.assertIn("access", response.json())
        self.assertEqual(self.client.post(BASE + "complete/", {"setup_ticket": ticket, "username": "other-name"}).status_code, 401)
        returning = self.exchange(self.challenge())
        self.assertEqual(returning.json()["user"]["id"], user_id)
        self.assertEqual(SocialAccount.objects.filter(provider="google", uid=self.claims["sub"]).count(), 1)

    def test_existing_web_identity_is_reused(self):
        user = User.objects.create_user(username="web-amina")
        SocialAccount.objects.create(user=user, provider="google", uid=self.claims["sub"])
        response = self.exchange(self.challenge())
        self.assertEqual(response.json()["user"]["id"], str(user.pk))

    def test_unverified_email_needs_existing_password(self):
        self.claims["email"] = "amina@gmail.com"
        user = User.objects.create_user(username="classic-amina", email=self.claims["email"], password="Existing-password-2026!")
        nonce = self.challenge()
        response = self.exchange(nonce)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["link_required"])
        self.assertNotIn("access", response.json())
        self.assertFalse(SocialAccount.objects.exists())
        self.assertEqual(self.exchange(nonce, password="wrong").status_code, 400)
        self.assertFalse(SocialAccount.objects.exists())
        response = self.exchange(nonce, password="Existing-password-2026!")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["id"], str(user.pk))
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(self.exchange(nonce).status_code, 401)

    def test_verified_gmail_links_without_duplicate_or_identifier_setup(self):
        self.claims["email"] = "amina@gmail.com"
        user = User.objects.create_user(username="classic-amina", email=self.claims["email"], email_verified=True)
        response = self.exchange(self.challenge())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["id"], str(user.pk))
        self.assertEqual(SocialAccount.objects.get().user_id, user.pk)
        self.assertEqual(User.objects.count(), 1)

    def test_verified_external_email_is_not_automatic_authority(self):
        User.objects.create_user(username="classic-amina", email=self.claims["email"], email_verified=True)
        self.assertTrue(self.exchange(self.challenge()).json()["link_required"])
        self.assertFalse(SocialAccount.objects.exists())

    def test_different_google_subject_does_not_replace_link(self):
        self.claims["email"] = "amina@gmail.com"
        user = User.objects.create_user(username="classic-amina", email=self.claims["email"], email_verified=True)
        SocialAccount.objects.create(user=user, provider="google", uid="another-subject")
        self.assertEqual(self.exchange(self.challenge()).status_code, 400)
        self.assertEqual(SocialAccount.objects.count(), 1)

    def test_inactive_account_cannot_be_linked(self):
        self.claims["email"] = "amina@gmail.com"
        User.objects.create_user(username="classic-amina", email=self.claims["email"], email_verified=True, is_active=False)
        self.assertEqual(self.exchange(self.challenge()).status_code, 400)
        self.assertFalse(SocialAccount.objects.exists())

    def test_ambiguous_configuration_is_not_available(self):
        SocialApp.objects.create(provider="google", name="duplicate", client_id="other", secret="test-secret")
        self.assertFalse(self.client.get(BASE + "challenge/").json()["available"])
        self.assertEqual(self.client.post(BASE + "challenge/").status_code, 503)

    def test_invalid_proof_does_not_create_user(self):
        response = self.client.post(BASE + "exchange/", {"nonce": self.challenge(), "id_token": "invalid"})
        self.assertEqual(response.status_code, 401)
        self.assertFalse(SocialAccount.objects.exists())
