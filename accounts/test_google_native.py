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

    def exchange(self, nonce):
        with patch("accounts.api.google_native.verify_google_token", return_value=self.claims):
            return self.client.post(BASE + "exchange/", {"nonce": nonce, "id_token": "test-token"})

    def test_new_account_requires_identifier_and_reuses_identity(self):
        nonce = self.challenge()
        response = self.exchange(nonce)
        self.assertEqual(response.status_code, 200)
        pending = response.json()
        self.assertTrue(pending["identifier_required"])
        self.assertNotIn("access", pending)
        self.assertEqual(self.exchange(nonce).status_code, 401)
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

    def test_email_does_not_link_existing_account(self):
        User.objects.create_user(username="classic-amina", email=self.claims["email"])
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
