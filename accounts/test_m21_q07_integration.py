"""Cross-owner qualification: logout is not consent transfer or fusion."""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_interest_choices import (
    own_private_interest_choices,
    record_private_interest_choice,
)
from accounts.models import AccountMergeInterestChoice, AccountMergeParticipant, AccountMergeRequest
from notifications.models import PushEndpoint
from topics.models import ProfileInterest, Topic


class LogoutPreparationBoundaryTests(TestCase):
    def test_old_session_cleanup_preserves_new_registration_and_private_preparation(self):
        cache.clear()
        User = get_user_model()
        password = "Synthetic-M21-Q07-only-password!"
        source = User.objects.create_user(username="cross-source", password=password)
        target = User.objects.create_user(username="cross-target", password=password)
        request = create_merge_request(actor=target, source_user_ids=[source.pk], password=password)
        accept_merge_request(actor=source, request_id=request.pk, password=password)
        topic = Topic.objects.create(code="cross-private", label="Synthetic source-only topic")
        interest = ProfileInterest.objects.create(profile=source, topic=topic, is_public=False)
        option = own_private_interest_choices(actor=source, request_id=request.pk)[0]
        record_private_interest_choice(actor=source, request_id=request.pk, interest_id=interest.pk,
                                       revision=option["revision"], disposition="request_private")
        request_before = AccountMergeRequest.objects.filter(pk=request.pk).values().get()
        participants_before = list(AccountMergeParticipant.objects.filter(request=request).order_by("pk").values())
        choices_before = list(AccountMergeInterestChoice.objects.order_by("pk").values())
        source_choice_before = own_private_interest_choices(actor=source, request_id=request.pk)

        old = RefreshToken.for_user(source)
        current = RefreshToken.for_user(source)
        other = RefreshToken.for_user(target)

        def authenticated(refresh):
            client = APIClient()
            client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
            return client

        def register(refresh, installation, token):
            response = authenticated(refresh).post(
                "/api/v1/notifications/push/endpoints/",
                {"provider": "fcm", "platform": "android", "installation_id": installation, "token": token},
                format="json",
            )
            self.assertEqual(response.status_code, 200, response.data)
            return response.data

        old_receipt = register(old, "cross-source-installation", "cross-old-synthetic-token")
        new_receipt = register(current, "cross-source-installation", "cross-new-synthetic-token")
        target_receipt = register(other, "cross-target-installation", "cross-target-synthetic-token")
        self.assertEqual(old_receipt["id"], new_receipt["id"])
        self.assertGreater(new_receipt["registration_generation"], old_receipt["registration_generation"])
        logout = authenticated(old).post("/api/v1/accounts/auth/logout/", {
            "refresh": str(old),
            "push_registration": {"endpoint_id": old_receipt["id"],
                                  "generation": old_receipt["registration_generation"]},
        }, format="json")
        self.assertEqual(logout.status_code, 200, logout.data)
        self.assertFalse(logout.data["push_revoked"])
        new_endpoint = PushEndpoint.objects.get(pk=new_receipt["id"])
        target_endpoint = PushEndpoint.objects.get(pk=target_receipt["id"])
        self.assertEqual(new_endpoint.registration_generation, new_receipt["registration_generation"])
        self.assertTrue(new_endpoint.active)
        self.assertEqual(new_endpoint.user_id, source.pk)
        self.assertTrue(target_endpoint.active)
        self.assertEqual(target_endpoint.user_id, target.pk)

        # The logout is only a session/transport operation. It does not mutate
        # the consent, private choice, Profile interest or historical ownership.
        self.assertEqual(AccountMergeRequest.objects.filter(pk=request.pk).values().get(), request_before)
        self.assertEqual(list(AccountMergeParticipant.objects.filter(request=request).order_by("pk").values()), participants_before)
        self.assertEqual(list(AccountMergeInterestChoice.objects.order_by("pk").values()), choices_before)
        self.assertEqual(own_private_interest_choices(actor=source, request_id=request.pk), source_choice_before)
        interest.refresh_from_db()
        self.assertEqual(interest.profile_id, source.pk)
        self.assertFalse(interest.is_public)
        self.assertFalse(ProfileInterest.objects.filter(profile=target).exists())
        source.refresh_from_db()
        target.refresh_from_db()
        self.assertTrue(source.is_active)
        self.assertTrue(target.is_active)

        root = "/api/v1/accounts/account/merge/preparation/"
        for refresh in (current, other):
            response = authenticated(refresh).get(root)
            self.assertEqual(response.status_code, 200, response.data)
            self.assertTrue(response.data["preparations"][0]["all_consents_current"])
            self.assertFalse(response.data["preparations"][0]["execution_available"])
            self.assertNotIn(topic.label, str(response.data))
            self.assertNotIn(str(interest.pk), str(response.data))
            self.assertEqual(authenticated(refresh).post(root, {"action": "execute"}, format="json").status_code, 405)

        public = APIClient()
        self.assertEqual(public.post("/api/v1/accounts/auth/refresh/", {"refresh": str(old)}, format="json").status_code, 401)
        self.assertEqual(public.post("/api/v1/accounts/auth/refresh/", {"refresh": str(current)}, format="json").status_code, 200)
