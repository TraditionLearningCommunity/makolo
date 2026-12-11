from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from allauth.socialaccount.models import SocialApp

from accounts.models import NotificationPreference, UserProfile
from organizations.models import Organization, OrganizationMembership, OrganizationRole


User = get_user_model()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    MAKOLO_PUBLIC_BASE_URL="https://makolo.test",
)
class WebAccountJourneyTests(TestCase):
    password = "Strong-web-account-password-2026!"

    def test_login_surface_accepts_identifier_or_email(self):
        response = self.client.get(reverse("core:login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Identifiant Makolo ou adresse e-mail")
        self.assertContains(response, 'type="text"')
        self.assertNotContains(response, 'type="email" value=')

    def test_registration_surface_marks_email_optional_and_checks_identifier(self):
        response = self.client.get(reverse("account:register"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Adresse e-mail (facultatif)")
        self.assertContains(response, "Identifiant Makolo")
        self.assertContains(response, "data-identifier-check")

    def test_social_provider_buttons_require_usable_selected_configuration(self):
        login = self.client.get(reverse("core:login"))
        register = self.client.get(reverse("account:register"))

        self.assertNotContains(login, "Continuer avec Google")
        self.assertNotContains(register, "Continuer avec Google")

        SocialApp.objects.create(
            provider="google",
            name="Google incomplete",
            client_id="",
            secret="",
        )
        SocialApp.objects.create(
            provider="openid_connect",
            provider_id="other-oidc",
            name="Other OIDC",
            client_id="other-client",
            secret="other-secret",
            settings={"server_url": "https://example.invalid"},
        )

        login = self.client.get(reverse("core:login"))
        register = self.client.get(reverse("account:register"))
        self.assertNotContains(login, "Continuer avec Google")
        self.assertNotContains(register, "Continuer avec Google")
        self.assertNotContains(login, "Other OIDC")
        self.assertNotContains(register, "Other OIDC")

    def test_configured_social_provider_is_rendered_on_login_and_registration(self):
        SocialApp.objects.create(
            provider="google",
            name="Google",
            client_id="test-google-client",
            secret="test-google-secret",
        )

        login = self.client.get(reverse("core:login"), {"next": "/tickets/"})
        register = self.client.get(reverse("account:register"), {"next": "/tickets/"})

        self.assertContains(login, "Continuer avec Google")
        self.assertContains(register, "Continuer avec Google")
        self.assertContains(login, "next=%2Ftickets%2F")
        self.assertContains(register, "next=%2Ftickets%2F")

        login_html = login.content.decode()
        self.assertLess(
            login_html.index("Continuer avec Google"),
            login_html.index("Identifiant Makolo ou adresse e-mail"),
        )

    def test_identifier_setup_requires_authentication(self):
        response = self.client.get(reverse("account:identifier-setup"))

        self.assertRedirects(
            response,
            f"{reverse('core:login')}?next={reverse('account:identifier-setup')}",
        )

    def test_valid_web_registration_reuses_account_initialization(self):
        response = self.client.post(
            reverse("account:register"),
            {
                "email": "new.member@example.com",
                "username": "new-member",
                "first_name": "Nouveau",
                "last_name": "Membre",
                "phone": "+243 999 111 222",
                "password": self.password,
                "password_confirm": self.password,
            },
        )

        parsed = urlparse(response.url)
        self.assertEqual(parsed.path, reverse("core:login"))
        self.assertEqual(parse_qs(parsed.query).get("login"), ["@new-member"])
        self.assertNotIn("password", parse_qs(parsed.query))
        user = User.objects.get(email="new.member@example.com")
        self.assertTrue(user.check_password(self.password))
        self.assertTrue(UserProfile.objects.filter(user=user).exists())
        self.assertTrue(NotificationPreference.objects.filter(user=user).exists())

    def test_web_registration_accepts_no_email(self):
        response = self.client.post(
            reverse("account:register"),
            {
                "email": "",
                "username": "sans-email-web",
                "password": self.password,
                "password_confirm": self.password,
            },
        )

        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="sans-email-web")
        self.assertIsNone(user.email)

    def test_identifier_setup_is_required_only_for_unconfigured_account(self):
        user = User.objects.create_user(
            username="makolo_socialtmp",
            password=self.password,
            username_configured=False,
            username_changed_at=None,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("account:identifier-setup"))
        self.assertEqual(response.status_code, 200)

        saved = self.client.post(
            reverse("account:identifier-setup"),
            {"username": "amina-sociale"},
        )
        self.assertRedirects(saved, reverse("core:participant-home"))
        user.refresh_from_db()
        self.assertEqual(user.username, "amina-sociale")
        self.assertTrue(user.username_configured)
        self.assertIsNotNone(user.username_changed_at)

        already_done = self.client.get(reverse("account:identifier-setup"))
        self.assertRedirects(already_done, reverse("core:participant-home"))

    def test_invalid_web_registration_does_not_create_user(self):
        response = self.client.post(
            reverse("account:register"),
            {
                "email": "invalid.member@example.com",
                "username": "invalid-member",
                "password": self.password,
                "password_confirm": "Different-password-2026!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Les mots de passe ne correspondent pas")
        self.assertFalse(User.objects.filter(email="invalid.member@example.com").exists())

    def test_forgot_password_is_generic_and_sends_reset_link_for_active_user(self):
        user = User.objects.create_user(
            username="forgot-web",
            email="forgot-web@example.com",
            email_verified=True,
            password=self.password,
        )

        response = self.client.post(
            reverse("account:password-forgot"),
            {"email": user.email},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Vérifiez votre boîte e-mail")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("https://makolo.test/account/password/reset/", mail.outbox[0].body)

        response_unknown = self.client.post(
            reverse("account:password-forgot"),
            {"email": "absent@example.com"},
        )
        self.assertEqual(response_unknown.status_code, 200)
        self.assertContains(response_unknown, "Vérifiez votre boîte e-mail")
        self.assertEqual(len(mail.outbox), 1)

    def test_forgot_password_preserves_identifier_and_safe_destination(self):
        forgot_url = reverse("account:password-forgot")
        response = self.client.get(
            forgot_url,
            {"email": "amina@example.com", "next": "/tickets/"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="amina@example.com"')
        self.assertContains(response, 'name="next" value="/tickets/"')

        completed = self.client.post(
            forgot_url,
            {"email": "amina@example.com", "next": "/tickets/"},
        )
        self.assertEqual(completed.status_code, 200)
        self.assertContains(completed, "login=amina%40example.com")
        self.assertContains(completed, "next=%2Ftickets%2F")

    def test_forgot_password_drops_unsafe_destination(self):
        response = self.client.post(
            reverse("account:password-forgot"),
            {
                "email": "amina@example.com",
                "next": "https://evil.example/steal",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "login=amina%40example.com")
        self.assertNotContains(response, "evil.example")

    def test_password_reset_accepts_valid_token_and_rejects_invalid_token(self):
        user = User.objects.create_user(
            username="reset-web",
            email="reset-web@example.com",
            email_verified=True,
            password=self.password,
        )
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        new_password = "Another-strong-web-password-2026!"

        response = self.client.post(
            reverse(
                "account:password-reset-confirm",
                kwargs={"uid": uid, "token": token},
            ),
            {
                "new_password": new_password,
                "new_password_confirm": new_password,
            },
        )
        self.assertRedirects(response, reverse("core:login"))
        user.refresh_from_db()
        self.assertTrue(user.check_password(new_password))

        invalid_response = self.client.post(
            reverse(
                "account:password-reset-confirm",
                kwargs={"uid": uid, "token": "invalid-token"},
            ),
            {
                "new_password": self.password,
                "new_password_confirm": self.password,
            },
        )
        self.assertEqual(invalid_response.status_code, 200)
        self.assertContains(invalid_response, "invalide ou expiré")

    def test_account_settings_and_profile_are_distinct_surfaces(self):
        user = User.objects.create_user(
            username="separate-surfaces",
            email="separate@example.com",
            password=self.password,
        )
        self.client.force_login(user)

        account = self.client.get(reverse("account:home"))
        self.assertEqual(account.status_code, 200)
        self.assertContains(account, "Accès au compte")
        self.assertContains(account, "Comptes mémorisés")
        self.assertNotContains(account, "Centres d’intérêt")

        settings = self.client.get(reverse("account:settings"))
        self.assertEqual(settings.status_code, 200)
        self.assertContains(settings, "Apparence")
        self.assertContains(settings, "Notifications")
        self.assertContains(settings, "Langue et fuseau horaire")
        self.assertNotContains(settings, "Présentation")

        profile = self.client.get(reverse("account:profile"))
        self.assertEqual(profile.status_code, 200)
        self.assertContains(profile, "Présentez-vous à votre rythme")
        self.assertNotContains(profile, "Sécurité du compte")
        self.assertNotContains(profile, "Enregistrer l’apparence")
        self.assertNotContains(profile, "Enregistrer les notifications")

    def test_settings_updates_supported_appearance_without_profile_rewrite(self):
        user = User.objects.create_user(
            username="settings-owner",
            email="settings-owner@example.com",
            password=self.password,
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("account:settings"),
            {"section": "appearance", "appearance": "dark"},
        )

        self.assertRedirects(response, f"{reverse('account:settings')}#appearance")
        user.profile.refresh_from_db()
        self.assertEqual(user.profile.theme, "dark")

    def test_account_deletion_requires_explicit_confirmation_and_anonymizes(self):
        user = User.objects.create_user(
            username="delete-web",
            email="delete-web@example.com",
            password=self.password,
            first_name="Delete",
            last_name="Me",
        )
        self.client.force_login(user)

        missing_confirmation = self.client.post(
            reverse("account:delete"),
            {"password": self.password},
        )
        self.assertEqual(missing_confirmation.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_active)

        response = self.client.post(
            reverse("account:delete"),
            {"password": self.password, "confirm": "on"},
        )
        self.assertRedirects(response, reverse("core:home"))
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertTrue(user.email.endswith("@deleted.invalid"))
        self.assertEqual(user.first_name, "")

    def test_account_deletion_is_blocked_for_last_active_organization_owner(self):
        user = User.objects.create_user(
            username="sole-owner-web",
            email="sole-owner-web@example.com",
            password=self.password,
        )
        organization = Organization.objects.create(
            name="Sole Owner Organization",
            created_by=user,
        )
        OrganizationMembership.objects.create(
            organization=organization,
            user=user,
            role=OrganizationRole.OWNER,
            is_active=True,
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("account:delete"),
            {"password": self.password, "confirm": "on"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Transférez d’abord la propriété")
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(
            OrganizationMembership.objects.get(
                organization=organization,
                user=user,
            ).is_active
        )
