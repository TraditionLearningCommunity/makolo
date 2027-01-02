"""F16/F24: an exact replay is a receipt for one contextual owner operation."""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from organizations.models import Organization
from recognition.economy import redeem_reward
from recognition.models import RecognitionLedgerEntry, RecognitionRedemption, RewardDefinition, RewardKind
from recognition.services import get_or_create_account


class RecognitionReplayIdentityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model()
        cls.holder = user.objects.create_user(username="replay-owner")
        cls.other = user.objects.create_user(username="replay-other")
        cls.space = Organization.objects.create(name="Replay Space", created_by=cls.holder)
        grant_space_role(profile=cls.holder, space=cls.space, role=SystemRoleCode.SPACE_OWNER, granted_by=cls.holder)
        cls.reward = RewardDefinition.objects.create(
            code="replay-fixture", name="Fixture reward", kind=RewardKind.OTHER,
            points_cost=10, fulfillment={"owner_domain": "fixture"},
            beneficiary_allowed=True, acceptance_required=True,
        )
        cls.second = RewardDefinition.objects.create(
            code="replay-fixture-second", name="Fixture reward second", kind=RewardKind.OTHER,
            points_cost=10, fulfillment={"owner_domain": "fixture"},
            beneficiary_allowed=True, acceptance_required=True,
        )

    def setUp(self):
        self.account = self.fund(profile=self.holder)
        self.other_account = self.fund(profile=self.other)
        self.space_account = self.fund(space=self.space)
        self.api = APIClient()
        self.api.force_authenticate(self.holder)
        self.client.force_login(self.holder)

    @staticmethod
    def fund(**subject):
        account = get_or_create_account(**subject)
        account.points_balance = 40
        account.lifetime_earned = 40
        account.save(update_fields=["points_balance", "lifetime_earned", "updated_at"])
        return account

    def request(self, key, **overrides):
        args = {"owner_account": self.account, "reward": self.reward, "idempotency_key": key,
                "actor_profile": self.holder, "beneficiary_profile": self.holder}
        args.update(overrides)
        return redeem_reward(**args)

    def assert_single(self, account):
        account.refresh_from_db()
        self.assertEqual(account.points_balance, 30)
        self.assertEqual(RecognitionRedemption.objects.filter(owner_account=account).count(), 1)
        self.assertEqual(RecognitionLedgerEntry.objects.filter(account=account, kind="spend").count(), 1)

    def test_owner_exact_replay_only_even_after_pause(self):
        first = self.request("fixture-exact")
        self.reward.is_active = False
        self.reward.save(update_fields=["is_active", "updated_at"])
        self.assertEqual(self.request("fixture-exact").pk, first.pk)
        for index, different in enumerate((
            {"reward": self.second}, {"beneficiary_profile": self.other},
            {"owner_account": self.other_account, "actor_profile": self.other, "beneficiary_profile": self.other},
        )):
            with self.subTest(index=index), self.assertRaises(ValidationError):
                self.request("fixture-exact", **different)
        self.assert_single(self.account)
        self.other_account.refresh_from_db()
        self.assertEqual(self.other_account.points_balance, 40)

    def test_profile_api_and_web_share_exact_owner_receipt(self):
        first = self.api.post(reverse("recognition_api:reward-redeem", args=[self.reward.pk]),
                              {"idempotency_key": "fixture-profile"}, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        second = self.api.post(reverse("recognition_api:reward-redeem", args=[self.second.pk]),
                               {"idempotency_key": "fixture-profile"}, format="json")
        self.assertEqual(second.status_code, 400)
        self.assertNotIn(first.json()["id"], str(second.json()))
        web = self.client.post(reverse("recognition:reward-use", args=[self.second.pk]),
                               {"idempotency_key": "fixture-profile"}, follow=True)
        self.assertEqual(web.status_code, 200)
        self.assertIn("Cette clé d'idempotence n'est pas disponible.", [str(message) for message in web.context["messages"]])
        self.assertNotContains(web, "Le domaine propriétaire poursuit maintenant la demande.")
        replay = self.api.post(reverse("recognition_api:reward-redeem", args=[self.reward.pk]),
                               {"idempotency_key": "fixture-profile"}, format="json")
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()["id"], first.json()["id"])
        self.assert_single(self.account)

    def test_space_api_replay_requires_same_beneficiary_and_reward(self):
        path = reverse("recognition_api:space-reward-redeem", args=[self.space.pk, self.reward.pk])
        second_path = reverse("recognition_api:space-reward-redeem", args=[self.space.pk, self.second.pk])
        data = {"idempotency_key": "fixture-space", "beneficiary_profile_id": str(self.other.pk)}
        first = self.api.post(path, data, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        for route, payload in ((second_path, data), (path, {"idempotency_key": "fixture-space"}),
                               (path, {**data, "beneficiary_profile_id": str(self.holder.pk)})):
            response = self.api.post(route, payload, format="json")
            self.assertEqual(response.status_code, 400)
            self.assertNotIn(first.json()["id"], str(response.json()))
        self.reward.is_active = False
        self.reward.save(update_fields=["is_active", "updated_at"])
        replay = self.api.post(path, data, format="json")
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()["id"], first.json()["id"])
        self.assert_single(self.space_account)

    def test_preexisting_debit_without_redemption_is_not_a_receipt(self):
        from recognition.services import spend_points

        spend_points(account=self.account, points=10, idempotency_key="reward-spend:fixture-standalone",
                     description="Independent synthetic debit", actor_profile=self.holder)
        with self.assertRaises(ValidationError):
            self.request("fixture-standalone")
        self.account.refresh_from_db()
        self.assertEqual(self.account.points_balance, 30)
        self.assertFalse(RecognitionRedemption.objects.filter(owner_account=self.account).exists())
        self.assertEqual(RecognitionLedgerEntry.objects.filter(account=self.account, kind="spend").count(), 1)
