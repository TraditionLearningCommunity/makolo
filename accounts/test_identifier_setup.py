from django.contrib.auth import get_user_model
from django.http import HttpResponseRedirect
from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.identifier_setup import IdentifierSetupMiddleware, suggested_identifier

User = get_user_model()


class IdentifierSetupTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="makolo_pending123",
            first_name="Amina",
            last_name="Kivu",
            username_configured=False,
        )
        self.setup_url = reverse("account:identifier-setup")

    def test_first_callback_routes_to_setup_before_dashboard(self):
        request = RequestFactory().get("/auth/google/login/callback/")
        request.user = self.user
        middleware = IdentifierSetupMiddleware(
            lambda request: HttpResponseRedirect(reverse("core:dashboard"))
        )
        self.assertEqual(middleware(request).url, self.setup_url)

    def test_callback_preserves_safe_destination_and_rejects_external(self):
        request = RequestFactory().get("/auth/google/login/callback/")
        request.user = self.user
        for destination, expected in (
            ("/tickets/", self.setup_url + "?next=%2Ftickets%2F"),
            ("https://evil.example/", self.setup_url),
        ):
            middleware = IdentifierSetupMiddleware(
                lambda request: HttpResponseRedirect(destination)
            )
            self.assertEqual(middleware(request).url, expected)

    def test_pending_account_cannot_enter_workspace_and_resumes(self):
        self.client.force_login(self.user)
        for name in ("core:dashboard", "core:participant-home"):
            self.assertRedirects(self.client.get(reverse(name)), self.setup_url)
        page = self.client.get(self.setup_url)
        self.assertContains(page, "Bienvenue, Amina.")
        self.assertEqual(page.context["form"].initial["username"], "amina-kivu")
        self.assertNotContains(page, self.user.username)
        response = self.client.post(self.setup_url, {"username": "amina-kivu"})
        self.assertRedirects(response, reverse("core:participant-home"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.username_configured)
        self.client.logout()
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("core:participant-home")).status_code, 200)
        self.assertRedirects(self.client.get(self.setup_url), reverse("core:participant-home"))

    def test_suggestion_avoids_existing_identifier(self):
        User.objects.create_user(username="amina-kivu")
        self.assertEqual(suggested_identifier(self.user), "amina-kivu-2")

    def test_taken_identifier_keeps_setup_pending(self):
        User.objects.create_user(username="amina-kivu")
        self.client.force_login(self.user)
        response = self.client.post(self.setup_url, {"username": "amina-kivu"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "déjà utilisé")
        self.user.refresh_from_db()
        self.assertFalse(self.user.username_configured)

    def test_existing_confirmed_account_callback_is_unchanged(self):
        self.user.username_configured = True
        request = RequestFactory().get("/auth/google/login/callback/")
        request.user = self.user
        middleware = IdentifierSetupMiddleware(
            lambda request: HttpResponseRedirect("/tickets/")
        )
        self.assertEqual(middleware(request).url, "/tickets/")
