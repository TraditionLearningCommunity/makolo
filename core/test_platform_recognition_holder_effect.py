"""F16: operator availability, actual holder surface and canonical owner effect."""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from access.models import Access
from accounts.models import UserProfile
from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role
from operations.models import OperationsAuditLog
from organizations.models import Organization
from recognition.models import (
    RecognitionAccount, RecognitionLedgerEntry, RecognitionRedemption, RewardDefinition, RewardKind,
)
from recognition.selectors import active_rewards
from recognition.services import get_or_create_account


class PlatformRecognitionHolderEffectTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.operator = User.objects.create_user(username="f16-availability-operator")
        grant_platform_role(profile=cls.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        cls.holder = User.objects.create_user(username="f16-availability-holder")
        cls.other = User.objects.create_user(username="f16-availability-other")
        cls.recipient, _ = UserProfile.objects.get_or_create(user=cls.other)
        cls.recipient.searchable = True
        cls.recipient.save(update_fields=["searchable"])
        cls.space = Organization.objects.create(name="F16 recette Space", created_by=cls.holder)
        grant_space_role(profile=cls.holder, space=cls.space, role=SystemRoleCode.SPACE_OWNER,
                         granted_by=cls.holder, source="f16-synthetic")
        cls.activity = Activity.objects.create(title="F16 activité de recette", created_by=cls.operator,
                                               owner_profile=cls.operator)
        cls.reward = RewardDefinition.objects.create(
            code="f16-synthetic-access", version=1, name="Possibilité F16 de recette",
            kind=RewardKind.ACCESS, points_cost=10, stock=5,
            fulfillment={"activity_id": str(cls.activity.pk), "create_credential": False},
        )

    def setUp(self):
        self.operator_web = Client()
        self.operator_web.force_login(self.operator)
        self.holder_web = Client()
        self.holder_web.force_login(self.holder)
        self.holder_api = APIClient()
        self.holder_api.force_authenticate(self.holder)
        self.other_api = APIClient()
        self.other_api.force_authenticate(self.other)
        self.availability = reverse("platform_web:recognition-availability", kwargs={"kind": "reward", "pk": self.reward.pk})
        self.use = reverse("recognition:reward-use", kwargs={"reward_id": self.reward.pk})
        self.redeem = reverse("recognition_api:reward-redeem", kwargs={"reward_id": self.reward.pk})
        self.dashboard = reverse("recognition:dashboard")
        self.api_dashboard = reverse("recognition_api:me")
        self.space_dashboard = reverse("recognition:space-dashboard", kwargs={"space_id": self.space.pk})
        self.space_api_dashboard = reverse("recognition_api:space", kwargs={"space_id": self.space.pk})

    def _fund(self, *, profile=None, space=None):
        account = get_or_create_account(profile=profile, space=space)
        account.points_balance = 40
        account.lifetime_earned = 40
        account.save(update_fields=["points_balance", "lifetime_earned", "updated_at"])
        return account

    def _change(self, *, active, expected_version=None):
        review = self.operator_web.get(self.availability)
        self.assertEqual(review.status_code, 200)
        return self.operator_web.post(self.availability, {
            "confirm": "1", "activate": "1" if active else "0",
            "expected_version": expected_version or review.context["expected_version"],
            "family_confirmation": review.context["reward_family_review"]["confirmation"],
            "reason": "Qualification synthétique F16",
        })

    def _assert_not_spendable(self, web_url, api_url):
        web = self.holder_web.get(web_url)
        self.assertEqual(web.status_code, 200)
        self.assertNotIn(self.reward, web.context["rewards"])
        self.assertNotContains(web, self.use)
        api = self.holder_api.get(api_url)
        self.assertEqual(api.status_code, 200)
        self.assertNotIn(str(self.reward.pk), [reward["id"] for reward in api.json()["rewards"]])

    def _assert_space_gift_handoff(self):
        # Access is Profile-only. The managed Space can spend for a named
        # recipient, but never for an invented collective Access.
        initial = self.holder_web.get(self.space_dashboard)
        self.assertEqual(initial.status_code, 200)
        self.assertIn(self.reward, initial.context["rewards"])
        self.assertNotContains(initial, self.use)
        self.assertContains(initial, 'name="q"')
        selection = self.holder_web.get(self.space_dashboard, {"q": self.other.username})
        self.assertEqual(selection.status_code, 200)
        self.assertContains(selection, self.use)
        self.assertContains(selection, 'name="owner_space_id" value="%s"' % self.space.pk)
        self.assertContains(selection, 'name="beneficiary_public_profile_id"')
        self.assertContains(selection, 'value="%s"' % self.recipient.pk)
        self.assertContains(selection, 'name="gift_profile" value="1"')
        self.assertNotContains(selection, "Utiliser cette possibilité")
        reward = next(r for r in self.holder_api.get(self.space_api_dashboard).json()["rewards"]
                      if r["id"] == str(self.reward.pk))
        self.assertIn("gift_profile", reward["capabilities"])
        self.assertNotIn("redeem", reward["capabilities"])
        self.assertFalse(reward["self_eligible"])

    def test_absent_account_is_not_the_global_catalogue_profile(self):
        self.assertFalse(RecognitionAccount.objects.filter(profile=self.holder).exists())
        self.assertIn(self.reward, active_rewards())  # definition catalogue intentionally owner-independent
        self._assert_not_spendable(self.dashboard, self.api_dashboard)
        self.assertFalse(RecognitionAccount.objects.filter(profile=self.holder).exists())
        get_or_create_account(profile=self.holder)  # exact zero-credit owner account
        self._assert_not_spendable(self.dashboard, self.api_dashboard)
        self._fund(profile=self.holder)
        web = self.holder_web.get(self.dashboard)
        self.assertIn(self.reward, web.context["rewards"])
        self.assertContains(web, self.use)
        self.assertIn(str(self.reward.pk), [r["id"] for r in self.holder_api.get(self.api_dashboard).json()["rewards"]])

    def test_absent_account_is_not_the_global_catalogue_space(self):
        self.assertFalse(RecognitionAccount.objects.filter(space=self.space).exists())
        self._assert_not_spendable(self.space_dashboard, self.space_api_dashboard)
        self.assertFalse(RecognitionAccount.objects.filter(space=self.space).exists())
        get_or_create_account(space=self.space)
        self._assert_not_spendable(self.space_dashboard, self.space_api_dashboard)
        self._fund(space=self.space)
        self._assert_space_gift_handoff()

    def test_operator_pause_resume_changes_holder_availability_not_history(self):
        account = self._fund(profile=self.holder)
        other_account = self._fund(profile=self.other)
        space_account = self._fund(space=self.space)
        self._assert_space_gift_handoff()
        self.assertContains(self.holder_web.get(self.dashboard), self.use)
        first = self.holder_api.post(self.redeem, {"idempotency_key": "f16-first"}, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        redemption = RecognitionRedemption.objects.get(pk=first.json()["id"])
        self.assertEqual(redemption.status, "fulfilled")
        access = Access.objects.get(pk=redemption.fulfillment_snapshot["access_id"])
        self.assertEqual(access.beneficiary_id, self.holder.pk)
        self.assertEqual(access.activity_id, self.activity.pk)
        account.refresh_from_db()
        self.assertEqual(account.points_balance, 30)
        before = (redemption.fulfillment_snapshot, redemption.status, access.status, access.valid_until,
                  RecognitionLedgerEntry.objects.count(), RecognitionRedemption.objects.count(), Access.objects.count())
        review = self.operator_web.get(self.availability).context["expected_version"]
        self.assertEqual(self._change(active=False, expected_version=review).status_code, 302)
        self._assert_not_spendable(self.dashboard, self.api_dashboard)
        self._assert_not_spendable(self.space_dashboard, self.space_api_dashboard)
        self.assertNotContains(self.holder_web.get(self.space_dashboard, {"q": self.other.username}), self.use)
        self.assertNotIn(str(self.reward.pk), [r["id"] for r in self.other_api.get(self.api_dashboard).json()["rewards"]])
        self.assertEqual(self.other_api.post(self.redeem, {"idempotency_key": "f16-paused"}, format="json").status_code, 404)
        other_web = Client()
        other_web.force_login(self.other)
        self.assertEqual(other_web.post(self.use, {"idempotency_key": "f16-paused-web"}).status_code, 302)
        self.assertTrue(RecognitionRedemption.objects.filter(pk=redemption.pk).exists())
        self.assertIn(str(redemption.pk), [r["id"] for r in self.holder_api.get(self.api_dashboard).json()["redemptions"]])
        replay = self.holder_api.post(self.redeem, {"idempotency_key": "f16-first"}, format="json")
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()["id"], str(redemption.pk))
        self.assertEqual(self._change(active=True, expected_version=review).status_code, 409)
        self.assertEqual(self.holder_web.get(self.availability).status_code, 403)
        self.assertEqual(self.holder_web.post(self.availability, {
            "confirm": "1", "activate": "1", "expected_version": self.operator_web.get(self.availability).context["expected_version"],
            "reason": "Qualification synthétique F16",
        }).status_code, 403)
        other_account.refresh_from_db()
        self.assertEqual(other_account.points_balance, 40)
        redemption.refresh_from_db()
        access.refresh_from_db()
        self.assertEqual(before, (redemption.fulfillment_snapshot, redemption.status, access.status, access.valid_until,
                                 RecognitionLedgerEntry.objects.count(), RecognitionRedemption.objects.count(), Access.objects.count()))
        self.assertEqual(self._change(active=True).status_code, 302)
        self._assert_space_gift_handoff()
        self.assertIn(str(self.reward.pk), [r["id"] for r in self.other_api.get(self.api_dashboard).json()["rewards"]])
        second = self.other_api.post(self.redeem, {"idempotency_key": "f16-resumed"}, format="json")
        self.assertEqual(second.status_code, 201, second.data)
        second_redemption = RecognitionRedemption.objects.get(pk=second.json()["id"])
        self.assertTrue(Access.objects.filter(pk=second_redemption.fulfillment_snapshot["access_id"], beneficiary=self.other,
                                             activity=self.activity).exists())
        self.assertEqual(OperationsAuditLog.objects.filter(target_id=str(self.reward.pk), action="recognition.reward.pause").count(), 1)
        self.assertEqual(OperationsAuditLog.objects.filter(target_id=str(self.reward.pk), action="recognition.reward.activate").count(), 1)
        account.refresh_from_db()
        other_account.refresh_from_db()
        space_account.refresh_from_db()
        self.assertEqual((account.points_balance, other_account.points_balance, space_account.points_balance), (30, 30, 40))
