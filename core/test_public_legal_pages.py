from django.test import TestCase, override_settings
from django.urls import reverse


class PublicLegalPagesTests(TestCase):
    def test_public_pages_are_accessible_without_an_account(self):
        for name, path, title in (
            ("core:privacy", "/privacy/", "Politique de confidentialité"),
            ("core:terms", "/terms/", "Conditions d’utilisation"),
            ("account:deletion-info", "/account/deletion/", "Suppression du compte"),
        ):
            with self.subTest(path=path):
                self.assertEqual(reverse(name), path)
                response = self.client.get(path)
                self.assertContains(response, title)
                self.assertContains(response, reverse("account:privacy-request"))
                self.assertEqual(response.status_code, 200)

    def test_public_and_auth_pages_link_to_legal_information(self):
        for name in ("core:home", "core:login", "account:register"):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                for legal_name in ("core:privacy", "core:terms", "account:deletion-info"):
                    self.assertContains(response, f'href="{reverse(legal_name)}"')

    def test_public_deletion_page_does_not_delete_an_account(self):
        url = reverse("account:deletion-info")
        self.assertContains(self.client.get(url), f'href="{reverse("account:delete")}"')
        self.assertEqual(self.client.post(url).status_code, 405)
        self.assertRedirects(
            self.client.get(reverse("account:delete")),
            f'{reverse("core:login")}?next={reverse("account:delete")}',
        )

    @override_settings(
        MAKOLO_LEGAL_OPERATOR="Éditeur de test",
        MAKOLO_PRIVACY_CONTACT_EMAIL="privacy@example.test",
    )
    def test_configured_public_contact_and_operator(self):
        response = self.client.get(reverse("core:privacy"))
        self.assertContains(response, "Éditeur de test")
        self.assertContains(response, 'href="mailto:privacy@example.test"')

    @override_settings(MAKOLO_PRIVACY_CONTACT_EMAIL="")
    def test_unconfigured_contact_is_not_invented(self):
        response = self.client.get(reverse("core:privacy"))
        self.assertNotContains(response, 'href="mailto:')
