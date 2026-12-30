from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection, connections
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from notifications.models import PushEndpoint
from notifications.push import register_push_endpoint, revoke_push_registration


class GenerationFixture:
    def setUp(self):
        super().setUp()
        self.user = get_user_model().objects.create_user(
            username="generation-user", email="generation@example.test", password="test-password"
        )
        self.other = get_user_model().objects.create_user(
            username="generation-other", email="generation-other@example.test", password="test-password"
        )

    def register(self, *, user=None, token="synthetic-token", reactivate=False):
        return register_push_endpoint(user=user or self.user, provider="fcm",
            platform="android", installation_id="synthetic-installation",
            token=token, reactivate=reactivate)

    def revoke(self, endpoint, *, user=None):
        return revoke_push_registration(user=user or self.user, endpoint_id=endpoint.pk,
                                        generation=endpoint.registration_generation)

    def logout(self, refresh, receipt=None, *, actor=None):
        client = APIClient()
        client.force_authenticate(actor or self.user)
        data = {"refresh": str(refresh)}
        if receipt is not None:
            data["push_registration"] = {"endpoint_id": str(receipt.pk),
                                         "generation": receipt.registration_generation}
        return client.post("/api/v1/accounts/auth/logout/", data, format="json")


class PushLogoutGenerationTests(GenerationFixture, TestCase):
    def test_late_cleanup_does_not_revoke_new_same_profile_registration(self):
        old = self.register()
        first = RefreshToken.for_user(self.user)
        new = self.register(token="new-synthetic-token")
        second = RefreshToken.for_user(self.user)
        self.assertEqual(old.pk,new.pk)
        self.assertGreater(new.registration_generation,old.registration_generation)
        response = self.logout(first,old)
        self.assertEqual(response.status_code,200,response.data)
        self.assertFalse(response.data["push_revoked"])
        new.refresh_from_db()
        self.assertTrue(new.active)
        self.assertEqual(self.logout(second,new).data["push_revoked"],True)
        new.refresh_from_db()
        self.assertFalse(new.active)

    def test_receipt_generation_idempotent_and_cross_profile_refused(self):
        old = self.register()
        self.assertFalse(self.revoke(old,user=self.other))
        self.assertTrue(self.revoke(old))
        self.assertFalse(self.revoke(old))
        inactive = self.register()
        self.assertFalse(inactive.active)
        self.assertEqual(inactive.registration_generation,old.registration_generation)
        moved = self.register(user=self.other,reactivate=True)
        self.assertTrue(moved.active)
        self.assertFalse(self.revoke(old))
        moved.refresh_from_db()
        self.assertTrue(moved.active)
        self.assertEqual(moved.user,self.other)

    def test_invalid_refresh_or_receipt_never_revoke_and_legacy_logout_compatible(self):
        endpoint = self.register()
        invalid = self.logout(RefreshToken.for_user(self.other),endpoint)
        self.assertEqual(invalid.status_code,400)
        endpoint.refresh_from_db()
        self.assertTrue(endpoint.active)
        client=APIClient()
        client.force_authenticate(self.user)
        refresh=RefreshToken.for_user(self.user)
        malformed=client.post("/api/v1/accounts/auth/logout/",{
            "refresh":str(refresh),"push_registration":{"endpoint_id":str(endpoint.pk),"generation":0}
        },format="json")
        self.assertEqual(malformed.status_code,400)
        endpoint.refresh_from_db()
        self.assertTrue(endpoint.active)
        self.assertEqual(self.logout(refresh).status_code,200)
        endpoint.refresh_from_db()
        self.assertTrue(endpoint.active)

    def test_registration_receipt_visible_only_to_current_registrant(self):
        client=APIClient()
        client.force_authenticate(self.user)
        response=client.post("/api/v1/notifications/push/endpoints/",{
            "provider":"fcm","platform":"android","installation_id":"synthetic-installation",
            "token":"synthetic-token"
        },format="json")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.data["registration_generation"],1)
        listing=client.get("/api/v1/notifications/push/endpoints/")
        self.assertNotIn("registration_generation",listing.data["results"][0])
        self.assertNotIn("token",response.data)

    def test_repeated_logout_cannot_disable_reactivated_endpoint(self):
        first=self.register()
        refresh=RefreshToken.for_user(self.user)
        self.assertTrue(self.logout(refresh,first).data["push_revoked"])
        new=self.register(reactivate=True)
        self.assertGreater(new.registration_generation,first.registration_generation)
        self.assertEqual(self.logout(refresh,first).status_code,400)
        new.refresh_from_db()
        self.assertTrue(new.active)


class PushLogoutGenerationConcurrencyTests(GenerationFixture,TransactionTestCase):
    # Match the serialized owner fixtures used by Q07. A normal flush emits
    # post_migrate and can allocate fresh content-type PKs; the subsequent
    # serialized rollback would then restore the same natural keys twice.
    serialized_rollback = True

    @skipUnlessDBFeature("has_select_for_update")
    def test_registration_and_old_generation_cleanup_serialize(self):
        old=self.register()
        barrier=Barrier(2)

        def concurrent(fn):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return fn()
            finally:
                connections["default"].close()

        with ThreadPoolExecutor(max_workers=2) as executor:
            registration=executor.submit(concurrent,lambda:self.register(reactivate=True))
            cleanup=executor.submit(concurrent,lambda:self.revoke(old))
            new=registration.result(timeout=30)
            cleanup.result(timeout=30)
        current=PushEndpoint.objects.get(pk=old.pk)
        self.assertEqual(current.registration_generation,new.registration_generation)
        self.assertGreater(current.registration_generation,old.registration_generation)
        self.assertTrue(current.active)

    @skipUnlessDBFeature("has_select_for_update")
    def test_two_cleanups_same_generation_are_effectively_idempotent(self):
        old=self.register()
        barrier=Barrier(2)
        def run():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return self.revoke(old)
            finally:
                connections["default"].close()
        with ThreadPoolExecutor(max_workers=2) as executor:
            results=[executor.submit(run) for _ in range(2)]
            self.assertCountEqual([f.result(timeout=30) for f in results],[True,False])
        old.refresh_from_db()
        self.assertFalse(old.active)
