from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User, UserProfile
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from organizations.models import Organization
from recognition.models import RecognitionAccount, RecognitionRedemption, RewardDefinition, RewardKind
from recognition.services import get_or_create_account


class GiftProfileHandoffTests(TestCase):
    def setUp(self):
        self.sender = User.objects.create_user(username="gift-sender", email="sender@example.test")
        self.recipient = User.objects.create_user(username="gift-aline", email="aline@example.test")
        self.other = User.objects.create_user(username="gift-other", email="other@example.test")
        self.public, _ = UserProfile.objects.get_or_create(user=self.recipient)
        self.public.searchable = True
        self.public.save(update_fields=["searchable"])
        self.other_public, _ = UserProfile.objects.get_or_create(user=self.other)
        self.other_public.searchable = True
        self.other_public.save(update_fields=["searchable"])
        self.account = get_or_create_account(profile=self.sender)
        self.account.points_balance = 100
        self.account.lifetime_earned = 100
        self.account.save()
        self.reward = RewardDefinition.objects.create(
            code="profile-gift", version=1, name="Avantage offert",
            kind=RewardKind.OTHER, points_cost=20, beneficiary_allowed=True,
            acceptance_required=True, eligibility={"beneficiary_subject_types": ["profile"]},
            fulfillment={"owner_domain": "gift-test"},
        )
        self.api = APIClient()
        self.api.force_authenticate(self.sender)
        self.path = f"/api/v1/recognition/rewards/{self.reward.pk}/redeem/"
        self.body = {"idempotency_key": "gift-one", "expected_points_cost": 20,
                     "beneficiary_public_profile_id": str(self.public.pk)}

    def test_personal_exact_recipient_retry_refusal_and_refund(self):
        search = self.api.get("/api/v1/sharing/recipients/", {"q": "gift-aline"})
        self.assertEqual(search.status_code, 200, search.data)
        self.assertEqual(search.data["results"][0]["id"], str(self.public.pk))
        self.assertNotIn(self.recipient.email, str(search.data))
        catalog = self.api.get("/api/v1/recognition/me/").json()["rewards"][0]
        self.assertIn("gift_profile", catalog["capabilities"])
        first = self.api.post(self.path, self.body, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(first.data["beneficiary_public_profile_id"], str(self.public.pk))
        self.assertEqual(first.data["consent_state"], "pending")
        row = RecognitionRedemption.objects.get(pk=first.data["id"])
        self.assertEqual(row.beneficiary_profile_id, self.recipient.pk)
        retry = self.api.post(self.path, self.body, format="json")
        self.assertEqual(retry.status_code, 200, retry.data)
        self.assertEqual(retry.data["id"], first.data["id"])
        for delta in [
            {"beneficiary_public_profile_id": str(self.other_public.pk)},
            {"expected_points_cost": 21},
        ]:
            self.assertEqual(self.api.post(self.path, {**self.body, **delta}, format="json").status_code, 400)
        self.account.refresh_from_db()
        self.assertEqual(self.account.points_balance, 80)
        self.assertEqual(RecognitionRedemption.objects.filter(owner_account=self.account).count(), 1)
        self.assertFalse(RecognitionAccount.objects.filter(profile=self.recipient).exists())
        decline = f"/api/v1/recognition/redemptions/{row.pk}/decline/"
        self.api.force_authenticate(self.other)
        self.assertEqual(self.api.post(decline, {}, format="json").status_code, 404)
        self.api.force_authenticate(self.recipient)
        incoming = self.api.get("/api/v1/recognition/me/").data["incoming"]
        self.assertEqual(incoming[0]["id"], str(row.pk))
        self.assertEqual(self.api.post(decline, {}, format="json").status_code, 200)
        self.account.refresh_from_db()
        self.assertEqual(self.account.points_balance, 100)

    def test_private_recipient_and_stale_cost_fail_closed(self):
        self.assertEqual(self.api.post(self.path, {**self.body, "expected_points_cost": 21}, format="json").status_code, 400)
        self.assertEqual(self.api.post(self.path, {**self.body, "beneficiary_public_profile_id": ""}, format="json").status_code, 400)
        self.public.searchable = False
        self.public.save(update_fields=["searchable"])
        self.assertEqual(self.api.post(self.path, self.body, format="json").status_code, 404)
        self.account.refresh_from_db()
        self.assertEqual(self.account.points_balance, 100)

    def test_web_named_selection_and_explicit_gift(self):
        self.client.force_login(self.sender)
        response = self.client.get(reverse("recognition:dashboard"), {"q": "gift-aline"})
        self.assertContains(response, "gift-aline")
        self.assertContains(response, str(self.public.pk))
        self.assertContains(response, 'name="beneficiary_public_profile_id"')
        self.assertNotContains(response, self.recipient.email)
        self.assertEqual(response.headers["Cache-Control"], "private, no-store")
        use = reverse("recognition:reward-use", args=[self.reward.pk])
        self.assertEqual(self.client.post(use, {**self.body, "gift_profile": "1"}).status_code, 302)
        row = RecognitionRedemption.objects.get(owner_account=self.account)
        self.assertEqual(row.beneficiary_profile_id, self.recipient.pk)
        self.assertEqual(row.fulfillment_snapshot["consent_state"], "pending")
        self.account.refresh_from_db()
        self.assertEqual(self.account.points_balance, 80)

    def test_space_gift_uses_space_ledger_and_refuses_outsider(self):
        space = Organization.objects.create(name="Gift space", created_by=self.sender)
        grant_space_role(profile=self.sender, space=space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.sender, source="gift-test")
        account = get_or_create_account(space=space)
        account.points_balance = 100
        account.lifetime_earned = 100
        account.save()
        path = f"/api/v1/recognition/spaces/{space.pk}/rewards/{self.reward.pk}/redeem/"
        self.api.force_authenticate(self.other)
        self.assertEqual(self.api.post(path, self.body, format="json").status_code, 404)
        self.api.force_authenticate(self.sender)
        result = self.api.post(path, self.body, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        row = RecognitionRedemption.objects.get(pk=result.data["id"])
        self.assertEqual(row.owner_account_id, account.pk)
        account.refresh_from_db()
        self.account.refresh_from_db()
        self.assertEqual(account.points_balance, 80)
        self.assertEqual(self.account.points_balance, 100)
