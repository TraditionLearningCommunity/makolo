from django.test import TestCase, override_settings
from django.urls import reverse

from .test_g6_passport import G6PassportFixtureMixin


@override_settings(MAKOLO_PUBLIC_BASE_URL="https://public.makolo.test")
class PassportPublicURLTests(G6PassportFixtureMixin, TestCase):
    def setUp(self):
        self.build_fixture()

    def test_personal_public_origin_and_withdrawal(self):
        self.client.force_login(self.amina)
        path = "/api/v1/me/passport/"
        response = self.client.get(path, HTTP_HOST="testserver")
        self.assertEqual(response.status_code, 200)
        links = response.json()["data"]["links"]
        expected = reverse("public-passport", kwargs={"identifier": self.amina.username})
        self.assertEqual(links["public_web"], expected)
        self.assertEqual(links["public_web_url"], "https://public.makolo.test" + expected)
        self.amina_profile.public_profile = False
        self.amina_profile.save(update_fields=["public_profile", "updated_at"])
        data = self.client.get(path).json()["data"]
        self.assertFalse(data["projection"]["public_profile_enabled"])
        self.assertNotIn("public_web", data["links"])
        self.assertNotIn("public_web_url", data["links"])

    def test_collective_public_origin_and_withdrawal(self):
        self.client.force_login(self.space_owner)
        path = reverse("organizations_api:workspace-passport", kwargs={"slug": self.space.slug})
        response = self.client.get(path, HTTP_HOST="testserver")
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        expected = reverse("public-passport", kwargs={"identifier": self.space.slug})
        self.assertEqual(data["public_path"], expected)
        self.assertEqual(data["public_url"], "https://public.makolo.test" + expected)
        self.space.public_profile = False
        self.space.save(update_fields=["public_profile", "updated_at"])
        data = self.client.get(path).json()["data"]
        self.assertFalse(data["public_profile_enabled"])
        self.assertIsNone(data["public_path"])
        self.assertIsNone(data["public_url"])
