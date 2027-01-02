from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class MatureMarkContractTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="mark-contract",
            email="mark-contract@test.local",
            password="Strong-Mark-Password-2026!",
        )
        self.client.force_login(self.user)

    def test_mark_web_template_renders_with_and_without_selected_context(self):
        # Exercise the real Django template parser, not a source string
        # assertion: malformed if/endif delimiters must fail this contract.
        plain = self.client.get(reverse("core:makolo-mark"))
        self.assertEqual(plain.status_code, 200)
        self.assertContains(plain, "Qu’est-ce que vous avez en tête ?")
        self.assertNotContains(plain, "Mes réceptions")
        self.assertNotContains(plain, 'data-mk-mark-history')

        selected = self.client.get(
            reverse("core:makolo-mark"),
            {"selected_kind": "journey", "selected_id": "test-selected"},
        )
        self.assertEqual(selected.status_code, 200)
        self.assertContains(selected, "Retirer cet élément")

    def test_personal_mark_response_exposes_actor_context_and_safe_input_contract(self):
        response = self.client.post(
            reverse("personal-mark:mark"),
            {
                "input": {"kind": "text", "value": "Retrouve mon passeport."},
                "context": {
                    "selected": {"kind": "passport", "id": "known"},
                },
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["actor_context"], {"kind": "profile"})
        self.assertEqual(data["accepted_input_kinds"], ["text"])
        self.assertEqual(
            data["request_context"]["selected"],
            {"kind": "passport"},
        )

    def test_personal_mark_rejects_client_authority_context(self):
        response = self.client.post(
            reverse("personal-mark:mark"),
            {
                "input": {"kind": "text", "value": "Ajoute Marie."},
                "context": {"permission": "admin", "role": "owner"},
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
