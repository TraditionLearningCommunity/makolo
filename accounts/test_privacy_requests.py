from unittest.mock import patch

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.deletion_confirmation import verify_deletion_confirmation
from accounts.models import PrivacyRequest
from accounts.services import delete_account
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role


User = get_user_model()


class PrivacyRequestTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = User.objects.create_user(username="privacy-person", password="password")
        self.staff = User.objects.create_user(username="privacy-staff", password="password", is_staff=True)
        self.operator = User.objects.create_user(username="privacy-operator", password="password")
        grant_platform_role(
            profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=self.operator,
        )
        self.url = reverse("account:privacy-request")

    def _payload(self, **overrides):
        page = self.client.get(self.url)
        self.assertIn("no-store", page["Cache-Control"])
        return {
            "submission": page.context["form"]["submission"].value(),
            "topic": "deletion",
            "contact_email": "person@example.test",
            "message": "Je souhaite fermer mon compte.",
            **overrides,
        }

    def test_public_request_is_persisted_once_and_does_not_delete(self):
        payload = self._payload()
        for _ in range(2):
            response = self.client.post(self.url, payload, follow=True)
            self.assertContains(response, "Demande reçue")
        row = PrivacyRequest.objects.get()
        self.assertIsNone(row.requester_id)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_actor_is_server_owned_and_form_is_signed(self):
        self.client.force_login(self.user)
        payload = self._payload(requester=str(self.staff.pk))
        self.client.post(self.url, payload)
        self.assertEqual(PrivacyRequest.objects.get().requester_id, self.user.pk)
        payload["submission"] = "forged"
        self.client.post(self.url, payload)
        self.assertEqual(PrivacyRequest.objects.count(), 1)

    def test_public_form_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        page = client.get(self.url)
        response = client.post(self.url, {
            "submission": page.context["form"]["submission"].value(),
            "topic": "deletion", "contact_email": "person@example.test",
        })
        self.assertEqual(response.status_code, 403)
        self.assertFalse(PrivacyRequest.objects.exists())

    def test_platform_authority_is_required_for_read_and_close(self):
        self.client.post(self.url, self._payload())
        row = PrivacyRequest.objects.get()
        detail = reverse("platform_web:privacy-request", args=[row.pk])
        queue = reverse("platform_web:privacy-requests")
        self.assertEqual(self.client.get(queue).status_code, 302)
        for actor in (self.user, self.staff):
            self.client.force_login(actor)
            self.assertEqual(self.client.get(queue).status_code, 403)
            self.assertEqual(self.client.get(detail).status_code, 403)
            self.assertEqual(self.client.post(detail, {
                "resolution": "Réponse communiquée.", "confirm": "on",
            }).status_code, 403)
        self.client.force_login(self.operator)
        self.assertContains(self.client.get(queue), str(row.pk))
        self.assertNotContains(self.client.get(queue), row.contact_email)
        response = self.client.get(detail)
        self.assertContains(response, row.contact_email)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(self.client.post(detail, {
            "resolution": "Réponse communiquée.",
        }).status_code, 400)
        row.refresh_from_db()
        self.assertIsNone(row.closed_at)
        self.assertRedirects(self.client.post(detail, {
            "resolution": "Réponse communiquée.", "confirm": "on",
        }), queue)
        row.refresh_from_db()
        self.assertIsNotNone(row.closed_at)
        self.assertEqual(row.closed_by_id, self.operator.pk)
        self.assertEqual(self.client.post(detail, {
            "resolution": "Autre réponse.", "confirm": "on",
        }).status_code, 400)
        row.refresh_from_db()
        self.assertEqual(row.resolution, "Réponse communiquée.")


class GoogleAccountDeletionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = User.objects.create_user(
            username="google-delete", email="google-delete@example.test",
            email_verified=True, password=None,
        )
        SocialAccount.objects.create(user=self.user, provider="google", uid="google-delete-sub")
        EmailAddress.objects.get_or_create(
            user=self.user, email=self.user.email, defaults={"verified": True, "primary": True},
        )
        self.client.force_login(self.user)
        self.url = reverse("account:delete")

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    @patch("accounts.web_views.email_delivery_mode", return_value="external")
    @patch("accounts.services.email_delivery_mode", return_value="external")
    def test_verified_email_confirmation_and_social_identity_removal(self, delivery, web_delivery):
        self.assertContains(self.client.get(self.url), "Recevoir un code")
        response = self.client.post(self.url, {"action": "send_code"})
        self.assertRedirects(response, self.url)
        self.assertEqual(len(mail.outbox), 1)
        code = mail.outbox[0].body.split("\n\n")[2]
        other = User.objects.create_user(
            username="other-google", email="other-google@example.test",
            password=None, email_verified=True,
        )
        SocialAccount.objects.create(user=other, provider="google", uid="other-google-sub")
        EmailAddress.objects.get_or_create(
            user=other, email=other.email, defaults={"verified": True, "primary": True},
        )
        with self.assertRaises(ValidationError):
            verify_deletion_confirmation(other, code)
        self.assertContains(self.client.post(self.url, {
            "confirmation_code": "invalid", "confirm": "on",
        }), "Le code est invalide ou expiré.")
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertRedirects(self.client.post(self.url, {
            "confirmation_code": code, "confirm": "on",
        }), reverse("core:home"))
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertFalse(self.user.email_verified)
        self.assertFalse(SocialAccount.objects.filter(user=self.user).exists())
        self.assertFalse(EmailAddress.objects.filter(user=self.user).exists())
        with self.assertRaises(ValidationError):
            verify_deletion_confirmation(self.user, code)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_unavailable_delivery_has_real_request_route(self):
        response = self.client.get(self.url)
        self.assertContains(response, reverse("account:privacy-request"))
        self.assertNotContains(response, "Recevoir un code")
        response = self.client.post(self.url, {"action": "send_code"}, follow=True)
        self.assertContains(response, "L’envoi du code n’est pas disponible")
        self.assertFalse(getattr(mail, "outbox", []))

    def test_password_account_cleanup_still_requires_password(self):
        self.user.set_password("password")
        self.user.save(update_fields=["password"])
        with self.assertRaises(ValidationError):
            delete_account(user=self.user, current_password="incorrect")
        self.assertTrue(SocialAccount.objects.filter(user=self.user).exists())
        delete_account(user=self.user, current_password="password")
        self.assertFalse(SocialAccount.objects.filter(user=self.user).exists())
