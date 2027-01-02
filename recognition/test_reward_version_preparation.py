"""Versioned Reward preparation must not publish or change existing use history."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from access.models import Access
from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from recognition.models import RecognitionLedgerEntry, RecognitionRedemption, RewardDefinition, RewardKind
from recognition.selectors import active_rewards
from recognition.services import get_or_create_account


class RewardVersionPreparationTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.operator = users.objects.create_user(username="reward-prepare-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.curator = users.objects.create_user(username="reward-prepare-curator")
        grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.holder = users.objects.create_user(username="reward-prepare-holder")
        self.activity = Activity.objects.create(title="Synthetic preparation activity", created_by=self.operator,
                                               owner_profile=self.operator)
        self.source = RewardDefinition.objects.create(
            code="synthetic-versioned-access", name="Synthetic reward", kind=RewardKind.ACCESS,
            points_cost=10, stock=5, fulfillment={"activity_id": str(self.activity.pk), "create_credential": False},
            eligibility={"beneficiary_subject_types": ["profile"], "max_per_owner": 2},
        )
        self.url = reverse("platform_web:recognition-reward-prepare", args=[self.source.pk])
        self.client.force_login(self.operator)

    def fields(self, confirmation=None, **changes):
        if confirmation is None:
            review = self.client.get(self.url)
            self.assertEqual(review.status_code, 200)
            confirmation = review.context["review"]["confirmation"]
        return {"confirmation": confirmation, "confirm": "1", "reason": "Préparation synthétique",
                "points_cost": "12", "stock_mode": "bounded", "stock": "3",
                "valid_from": "", "valid_until": (timezone.now()+timedelta(days=30)).isoformat(),
                **changes}

    def test_prepare_new_version_inactive_with_explicit_terms_and_preserve_history(self):
        account = get_or_create_account(profile=self.holder)
        account.points_balance = 50
        account.lifetime_earned = 50
        account.save(update_fields=["points_balance", "lifetime_earned", "updated_at"])
        api = APIClient()
        api.force_authenticate(self.holder)
        redeem = reverse("recognition_api:reward-redeem", args=[self.source.pk])
        receipt = api.post(redeem, {"idempotency_key": "reward-version-source"}, format="json")
        self.assertEqual(receipt.status_code, 201)
        redemption = RecognitionRedemption.objects.get(pk=receipt.json()["id"])
        source = RewardDefinition.objects.values().get(pk=self.source.pk)
        before = (RecognitionLedgerEntry.objects.count(), RecognitionRedemption.objects.count(), Access.objects.count())
        catalogue = self.client.get(reverse("platform_web:recognition"))
        self.assertContains(catalogue, self.url)
        review = self.client.get(self.url)
        self.assertEqual(review.context["review"]["next_version"], 2)
        self.assertContains(review, "quotas")
        params = self.fields(review.context["review"]["confirmation"])
        result = self.client.post(self.url, params)
        self.assertEqual(result.status_code, 302)
        reward = RewardDefinition.objects.get(code=self.source.code, version=2)
        self.assertFalse(reward.is_active)
        landing = self.client.get(result["Location"])
        self.assertEqual([row.pk for row in landing.context["rewards"]], [reward.pk])
        self.assertIn("no-store", landing["Cache-Control"])
        availability = self.client.get(reverse("platform_web:recognition-availability", args=["reward", reward.pk]))
        self.assertContains(availability, "Le stock et les quotas sont évalués par version")
        self.assertContains(availability, "ne retire pas automatiquement les autres versions")
        reward.refresh_from_db()
        self.assertFalse(reward.is_active)
        self.assertEqual(reward.points_cost, 12)
        self.assertEqual(reward.stock, 3)
        self.assertIsNone(reward.valid_from)
        self.assertIsNotNone(reward.valid_until)
        self.assertEqual(reward.fulfillment, self.source.fulfillment)
        self.assertEqual(reward.eligibility, self.source.eligibility)
        self.assertEqual(reward.beneficiary_allowed, self.source.beneficiary_allowed)
        self.assertEqual(reward.acceptance_required, self.source.acceptance_required)
        self.assertEqual(RewardDefinition.objects.values().get(pk=self.source.pk), source)
        self.assertEqual((RecognitionLedgerEntry.objects.count(), RecognitionRedemption.objects.count(),
                          Access.objects.count()), before)
        self.assertEqual(redemption.reward_id, self.source.pk)
        account.refresh_from_db()
        self.assertIn(self.source, active_rewards(owner_account=account))
        self.assertNotIn(reward, active_rewards(owner_account=account))
        self.assertEqual(api.post(reverse("recognition_api:reward-redeem", args=[reward.pk]),
                                  {"idempotency_key": "not-yet"}, format="json").status_code, 404)
        replay = api.post(redeem, {"idempotency_key": "reward-version-source"}, format="json")
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()["id"], str(redemption.pk))
        trace = OperationsAuditLog.objects.get(action="recognition.reward_version_prepared", target_id=str(reward.pk))
        self.assertEqual(trace.metadata["source_reward_id"], str(self.source.pk))
        self.assertFalse(trace.after["active"])
        self.assertEqual(self.client.post(self.url, params).status_code, 409)
        self.assertEqual(RewardDefinition.objects.filter(code=self.source.code).count(), 2)

    def test_invalid_terms_and_stale_review_refused_without_mutation(self):
        confirmation = self.client.get(self.url).context["review"]["confirmation"]
        for overrides in (
            {"confirm": ""}, {"points_cost": "0"}, {"stock_mode": "bounded", "stock": ""},
            {"stock_mode": "unlimited", "stock": "3"}, {"valid_from": "2027-01-01"},
            {"valid_from": "2027-01-02T10:00:00", "valid_until": ""},
            {"valid_from": "2027-01-02T10:00:00+02:00", "valid_until": "2027-01-01T10:00:00+02:00"},
            {"is_active": "1"}, {"eligibility": "{}"},
        ):
            with self.subTest(overrides=overrides):
                self.assertIn(self.client.post(self.url, self.fields(confirmation, **overrides)).status_code, (400, 409))
        self.assertEqual(RewardDefinition.objects.filter(code=self.source.code).count(), 1)
        self.source.is_active = False
        self.source.save(update_fields=["is_active", "updated_at"])
        self.assertEqual(self.client.post(self.url, self.fields(confirmation)).status_code, 409)
        self.assertFalse(OperationsAuditLog.objects.filter(action="recognition.reward_version_prepared").exists())

    def test_preparation_authority_is_not_inferred_from_curation_or_holder(self):
        params = self.fields()
        self.client.force_login(self.curator)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, params).status_code, 403)
        self.client.force_login(self.holder)
        self.assertEqual(self.client.post(self.url, params).status_code, 403)
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.client.force_login(self.operator)
        self.assertEqual(self.client.post(self.url, params).status_code, 403)
        self.assertEqual(RewardDefinition.objects.filter(code=self.source.code).count(), 1)

    def test_audit_failure_does_not_prepare_a_version(self):
        from unittest.mock import patch
        values = self.fields()
        with patch("recognition.reward_preparation.audit_action", side_effect=RuntimeError("synthetic rollback")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.url, values)
        self.assertEqual(RewardDefinition.objects.filter(code=self.source.code).count(), 1)
        self.assertFalse(OperationsAuditLog.objects.filter(action="recognition.reward_version_prepared").exists())
