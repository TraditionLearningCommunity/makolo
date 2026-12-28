"""Concurrent API reconciliation, executed only with real PostgreSQL row locks."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.db import close_old_connections, connection
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from accounts.models import User, UserProfile
from recognition.economy import redeem_reward
from recognition.models import RecognitionLedgerEntry, RecognitionRedemption, RewardDefinition, RewardKind
from recognition.services import get_or_create_account


@skipUnless(connection.vendor == "postgresql", "Ce test exige PostgreSQL.")
class RecognitionGiftConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.owner = self._user("owner")
        self.other_owner = self._user("owner2")
        self.recipient = self._user("recipient")
        self.other_recipient = self._user("recipient2")
        self.public, _ = UserProfile.objects.get_or_create(user=self.recipient)
        self.other_public, _ = UserProfile.objects.get_or_create(user=self.other_recipient)
        for profile in (self.public, self.other_public):
            profile.searchable = True
            profile.save(update_fields=["searchable"])
        self.accounts = [get_or_create_account(profile=owner) for owner in (self.owner, self.other_owner)]
        for account in self.accounts:
            account.points_balance = 100
            account.lifetime_earned = 100
            account.save()
        self.reward = self._reward("same")
        self.other_reward = self._reward("other")

    def _user(self, name):
        return User.objects.create_user(username=f"gift-race-{name}", email=f"gift-race-{name}@example.test")

    def _reward(self, code):
        return RewardDefinition.objects.create(
            code=f"gift-race-{code}", version=1, name=code,
            kind=RewardKind.OTHER, points_cost=20, beneficiary_allowed=True,
            acceptance_required=True, eligibility={"beneficiary_subject_types": ["profile"]},
            fulfillment={"owner_domain": "test"},
        )

    def _request(self, owner_id, reward_id, recipient_id):
        close_old_connections()
        try:
            api = APIClient()
            api.force_authenticate(User.objects.get(pk=owner_id))
            response = api.post(
                f"/api/v1/recognition/rewards/{reward_id}/redeem/",
                {"idempotency_key": "same-race-key",
                 "beneficiary_public_profile_id": str(recipient_id),
                 "expected_points_cost": 20},
                format="json",
            )
            return response.status_code, response.json()
        finally:
            connection.close()

    def _run(self, second_owner, second_reward, second_recipient):
        barrier = Barrier(2)
        # Both requests have reached the service after the API's first read
        # of the idempotency key. Force the contested lock window.
        def simultaneous(**kwargs):
            barrier.wait(timeout=10)
            return redeem_reward(**kwargs)

        with patch("recognition.api.views.redeem_reward", side_effect=simultaneous):
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = (
                    pool.submit(self._request, self.owner.pk, self.reward.pk, self.public.pk),
                    pool.submit(self._request, second_owner.pk, second_reward.pk, second_recipient.pk),
                )
                result = [future.result(timeout=30) for future in futures]

        row = RecognitionRedemption.objects.get(idempotency_key="same-race-key")
        ledger = RecognitionLedgerEntry.objects.get(idempotency_key="reward-spend:same-race-key")
        self.assertEqual(ledger.account_id, row.owner_account_id)
        self.assertEqual(ledger.points, -20)
        self.assertEqual(row.points_cost, 20)
        for account in self.accounts:
            account.refresh_from_db()
            self.assertEqual(account.points_balance, 80 if account.pk == row.owner_account_id else 100)
            self.assertEqual(account.lifetime_spent, 20 if account.pk == row.owner_account_id else 0)
        return result, row

    def test_exact_simultaneous_replay_is_one_creation_one_replay(self):
        result, row = self._run(self.owner, self.reward, self.public)
        self.assertEqual(sorted(status for status, _ in result), [200, 201])
        self.assertEqual({data["id"] for _, data in result}, {str(row.pk)})
        self.assertEqual(row.beneficiary_profile_id, self.recipient.pk)

    def _assert_contested_mismatch(self, result, row):
        self.assertEqual(sorted(status for status, _ in result), [201, 400])
        success = next(data for status, data in result if status == 201)
        denied = next(data for status, data in result if status == 400)
        self.assertEqual(success["id"], str(row.pk))
        self.assertNotIn(str(row.pk), str(denied))

    def test_same_key_different_beneficiary(self):
        self._assert_contested_mismatch(*self._run(self.owner, self.reward, self.other_public))

    def test_same_key_different_reward_same_owner(self):
        self._assert_contested_mismatch(*self._run(self.owner, self.other_reward, self.public))

    def test_same_key_different_owner_same_reward(self):
        self._assert_contested_mismatch(*self._run(self.other_owner, self.reward, self.public))

    def test_same_key_different_reward_and_owner(self):
        self._assert_contested_mismatch(*self._run(self.other_owner, self.other_reward, self.other_public))
