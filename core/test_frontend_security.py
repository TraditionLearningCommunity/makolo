from urllib.parse import parse_qs, urlsplit

from allauth.socialaccount.models import SocialApp
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


User = get_user_model()


class FrontendSecurityHeaderTests(TestCase):
    def test_public_home_uses_strict_script_policy(self):
        response = self.client.get(reverse("core:home"))

        self.assertEqual(response.status_code, 200)
        csp = response.headers["Content-Security-Policy"]
        self.assertIn("default-src 'self'", csp)
        self.assertIn("script-src 'self'", csp)
        self.assertIn("worker-src 'self' blob:", csp)
        self.assertNotIn("'unsafe-eval'", csp)
        script_policy = next(
            directive for directive in csp.split("; ") if directive.startswith("script-src")
        )
        self.assertNotIn("'unsafe-inline'", script_policy)

    def test_browser_security_headers_are_present(self):
        response = self.client.get(reverse("core:home"))

        self.assertEqual(response.headers["Permissions-Policy"], "camera=(self), microphone=(), geolocation=(self)")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["Referrer-Policy"], "strict-origin-when-cross-origin")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")

    def test_authenticated_participant_shell_keeps_same_policy(self):
        user = User.objects.create_user(
            username="frontend-security-user",
            email="frontend-security@example.com",
            password="Strong-frontend-security-2026!",
        )
        self.client.force_login(user)

        dashboard = self.client.get(reverse("core:dashboard"))
        self.assertRedirects(dashboard, reverse("core:participant-home"))

        response = self.client.get(reverse("core:participant-home"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("script-src 'self'", response.headers["Content-Security-Policy"])
        self.assertIn("camera=(self)", response.headers["Permissions-Policy"])
        self.assertIn("geolocation=(self)", response.headers["Permissions-Policy"])
        self.assertEqual(response.headers["Referrer-Policy"], "strict-origin-when-cross-origin")

    def test_google_form_redirect_is_allowed_only_on_auth_entry(self):
        SocialApp.objects.create(
            provider="google",
            name="Google",
            client_id="test-google-client",
            secret="test-google-secret",
        )
        for name in ("core:login", "account:register"):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertContains(response, "Continuer avec Google")
                self.assertContains(response, "mk-google-signin")
                self.assertContains(response, "google-g.")
                policy = response.headers["Content-Security-Policy"]
                self.assertIn("form-action 'self' https://accounts.google.com", policy)
                self.assertIn("script-src 'self'", policy)
                self.assertIn("frame-src 'none'", policy)
        response = self.client.post(reverse("google_login") + "?process=login")
        self.assertEqual(response.status_code, 302)
        destination = urlsplit(response.headers["Location"])
        self.assertEqual(destination.scheme, "https")
        self.assertEqual(destination.hostname, "accounts.google.com")
        query = parse_qs(destination.query)
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertTrue(query.get("state"))
        self.assertIn(
            "form-action 'self' https://accounts.google.com",
            response.headers["Content-Security-Policy"],
        )

    def test_google_origin_is_not_added_to_other_pages(self):
        for name in ("core:home", "core:privacy", "account:password-forgot"):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                policy = response.headers["Content-Security-Policy"]
                self.assertNotIn("https://accounts.google.com", policy)
                self.assertIn("form-action 'self'", policy)
