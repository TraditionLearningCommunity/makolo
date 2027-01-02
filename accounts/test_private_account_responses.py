"""Private identity and credential response headers; no provider involved."""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient


class PrivateAccountResponseTests(TestCase):
    password = "SyntheticRecipe!A93"

    def setUp(self):
        cache.clear()

    def assert_private_no_store(self, response, expected_status):
        self.assertEqual(response.status_code, expected_status)
        self.assertEqual(response.get("Cache-Control"), "private, no-store")

    def test_registration_login_and_refresh_are_private(self):
        client = APIClient()
        registered = client.post("/api/v1/accounts/auth/register/", {
            "email": "cache-identity@example.test", "username": "cache-identity",
            "password": self.password, "password_confirm": self.password,
            "first_name": "Synthetic", "last_name": "Identity",
        }, format="json")
        self.assert_private_no_store(registered, 201)
        self.assertEqual(registered.data["user"]["email"], "cache-identity@example.test")
        logged_in = client.post("/api/v1/accounts/auth/login/", {
            "email": "cache-identity@example.test", "password": self.password,
        }, format="json")
        self.assert_private_no_store(logged_in, 200)
        self.assertIn("access", logged_in.data)
        self.assertIn("refresh", logged_in.data)
        refreshed = client.post("/api/v1/accounts/auth/refresh/", {
            "refresh": logged_in.data["refresh"],
        }, format="json")
        self.assert_private_no_store(refreshed, 200)
        self.assertIn("access", refreshed.data)
        self.assertIn("refresh", refreshed.data)

        # Rotation/blacklist behavior remains the canonical JWT implementation.
        stale = client.post("/api/v1/accounts/auth/refresh/", {
            "refresh": logged_in.data["refresh"],
        }, format="json")
        self.assert_private_no_store(stale, 401)
        self.assertNotIn("access", stale.data)

    def test_legacy_authenticated_user_projection_obeys_same_cache_contract(self):
        User = get_user_model()
        owner = User.objects.create_user(
            email="cache-owner@example.test", username="cache-owner", password=self.password,
        )
        other = User.objects.create_user(
            email="cache-other@example.test", username="cache-other", password=self.password,
        )
        client = APIClient()
        client.force_authenticate(owner)
        me = client.get("/api/v1/accounts/auth/me/")
        self.assert_private_no_store(me, 200)
        detail = client.get(f"/api/v1/accounts/users/{owner.pk}/")
        self.assert_private_no_store(detail, 200)
        self.assertEqual(detail.data["email"], owner.email)
        denied = client.get(f"/api/v1/accounts/users/{other.pk}/")
        self.assert_private_no_store(denied, 404)
        self.assertNotIn("email", denied.data)
        self.assert_private_no_store(client.get("/api/v1/accounts/users/"), 403)

    def test_authorized_staff_collection_is_also_private(self):
        staff = get_user_model().objects.create_user(
            email="cache-staff@example.test", username="cache-staff", password=self.password,
            is_staff=True,
        )
        client = APIClient()
        client.force_authenticate(staff)
        response = client.get("/api/v1/accounts/users/")
        self.assert_private_no_store(response, 200)
