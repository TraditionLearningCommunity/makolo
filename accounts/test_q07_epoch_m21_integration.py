"""Cross-owner boundary: old logout cleanup cannot restore a stale Q07 proof."""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.google_identity import link_existing_google
from accounts.merge_consents import accept_merge_request, create_merge_request, merge_consent_summary
from accounts.merge_interest_choices import own_private_interest_choices, record_private_interest_choice
from accounts.merge_plan import record_merge_review_checkpoint
from accounts.merge_security_epoch import read_account_merge_epoch
from accounts.models import AccountMergeInterestChoice, AccountMergeReviewCheckpoint
from notifications.models import PushEndpoint
from topics.models import ProfileInterest, Topic


class SecurityEpochLogoutBoundaryTests(TestCase):
    def test_stale_cleanup_cannot_restore_old_proof_or_plan(self):
        cache.clear()
        User = get_user_model()
        password = "Synthetic-Q07-M21-boundary-only!"
        source = User.objects.create_user(username="epoch-cross-source", password=password)
        target = User.objects.create_user(username="epoch-cross-target", password=password)
        request = create_merge_request(actor=target, source_user_ids=[source.pk], password=password)
        accept_merge_request(actor=source, request_id=request.pk, password=password)
        topic = Topic.objects.create(code="epoch-cross-private", label="SECRET cross-only")
        interest = ProfileInterest.objects.create(profile=source, topic=topic, is_public=False)
        source_option = own_private_interest_choices(actor=source, request_id=request.pk)[0]
        record_private_interest_choice(actor=source, request_id=request.pk, interest_id=interest.pk,
                                       revision=source_option["revision"], disposition="request_private")
        old_plan = record_merge_review_checkpoint(actor=target, request_id=request.pk)
        choice_history = list(AccountMergeInterestChoice.objects.order_by("pk").values())

        old = RefreshToken.for_user(source)
        current = RefreshToken.for_user(source)
        other = RefreshToken.for_user(target)

        def authenticated(refresh):
            client = APIClient()
            client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
            return client

        def register(refresh, installation, token):
            response = authenticated(refresh).post("/api/v1/notifications/push/endpoints/", {
                "provider": "fcm", "platform": "android", "installation_id": installation, "token": token,
            }, format="json")
            self.assertEqual(response.status_code, 200, response.data)
            return response.data

        previous = register(old, "epoch-cross-installation", "synthetic-previous")
        newer = register(current, "epoch-cross-installation", "synthetic-newer")
        target_receipt = register(other, "epoch-cross-target-installation", "synthetic-target")
        self.assertGreater(newer["registration_generation"], previous["registration_generation"])

        # Owner credential-binding event, using a fixture assertion rather
        # than any external provider. It invalidates Q07, not push authority.
        link_existing_google(uid="synthetic-cross-binding-epoch", claims={}, authenticated_user=source)
        self.assertEqual(read_account_merge_epoch(source.pk), 1)
        self.assertEqual(read_account_merge_epoch(target.pk), 0)
        self.assertFalse(merge_consent_summary(actor=source, request_id=request.pk)["all_consents_current"])
        with self.assertRaises(ValidationError):
            record_merge_review_checkpoint(actor=target, request_id=request.pk)

        logout = authenticated(old).post("/api/v1/accounts/auth/logout/", {
            "refresh": str(old),
            "push_registration": {"endpoint_id": previous["id"],
                                  "generation": previous["registration_generation"]},
        }, format="json")
        self.assertEqual(logout.status_code, 200, logout.data)
        self.assertFalse(logout.data["push_revoked"])
        endpoint = PushEndpoint.objects.get(pk=newer["id"])
        target_endpoint = PushEndpoint.objects.get(pk=target_receipt["id"])
        self.assertTrue(endpoint.active)
        self.assertEqual(endpoint.registration_generation, newer["registration_generation"])
        self.assertEqual(endpoint.user_id, source.pk)
        self.assertTrue(target_endpoint.active)
        self.assertEqual(target_endpoint.user_id, target.pk)

        # Logout neither changes the binding generation nor restores an old
        # Q07 proof, private proposal or final plan.
        self.assertEqual(read_account_merge_epoch(source.pk), 1)
        self.assertEqual(read_account_merge_epoch(target.pk), 0)
        self.assertFalse(merge_consent_summary(actor=source, request_id=request.pk)["all_consents_current"])
        self.assertEqual(AccountMergeReviewCheckpoint.objects.filter(request=request).count(), 1)
        self.assertEqual(list(AccountMergeInterestChoice.objects.order_by("pk").values()), choice_history)
        for refresh in (current, other):
            api = authenticated(refresh)
            response = api.get("/api/v1/accounts/account/merge/preparation/")
            self.assertEqual(response.status_code, 200, response.data)
            self.assertFalse(response.data["preparations"][0]["all_consents_current"])
            self.assertFalse(response.data["preparations"][0]["execution_available"])
            self.assertNotIn(topic.label, str(response.data))
            self.assertNotIn(str(interest.pk), str(response.data))
            self.assertEqual(api.post("/api/v1/accounts/account/merge/preparation/",
                                      {"action": "execute"}, format="json").status_code, 405)

        accept_merge_request(actor=source, request_id=request.pk, password=password)
        self.assertTrue(merge_consent_summary(actor=source, request_id=request.pk)["all_consents_current"])
        self.assertIsNone(own_private_interest_choices(actor=source, request_id=request.pk)[0]["disposition"])
        revised = record_merge_review_checkpoint(actor=target, request_id=request.pk)
        self.assertEqual(revised.sequence, 2)
        self.assertNotEqual(revised.observation_fingerprint, old_plan.observation_fingerprint)
        self.assertEqual(read_account_merge_epoch(source.pk), 1)
        interest.refresh_from_db()
        self.assertEqual(interest.profile_id, source.pk)
        self.assertFalse(interest.is_public)
        self.assertFalse(ProfileInterest.objects.filter(profile=target).exists())

        public = APIClient()
        self.assertEqual(public.post("/api/v1/accounts/auth/refresh/", {"refresh": str(old)}, format="json").status_code, 401)
        self.assertEqual(public.post("/api/v1/accounts/auth/refresh/", {"refresh": str(current)}, format="json").status_code, 200)
