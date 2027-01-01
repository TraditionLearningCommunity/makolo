"""Owner availability catalogues remain traversable and independently scoped."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from operations.models import OperationsAuditLog
from recognition.models import AchievementDefinition, RecognitionLedgerEntry, RewardDefinition


class PlatformRecognitionAvailabilityCatalogueTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = get_user_model().objects.create_user(username="availability-catalogue-operator")
        cls.mandate = grant_platform_role(profile=cls.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        RewardDefinition.objects.bulk_create([
            RewardDefinition(code=f"availability-reward-{i:03d}", name=f"Recette récompense {i:03d}",
                             points_cost=2, fulfillment={"owner_domain": "external"})
            for i in range(61)
        ])
        AchievementDefinition.objects.bulk_create([
            AchievementDefinition(code=f"availability-achievement-{i:03d}", name=f"Recette distinction {i:03d}")
            for i in range(61)
        ])
        cls.reward = RewardDefinition.objects.create(code="availability-reward-final", version=2,
            name="Recette récompense finale", points_cost=4, fulfillment={"owner_domain": "external"})
        RewardDefinition.objects.create(code=cls.reward.code, version=1, name="Recette récompense finale",
                                        points_cost=3, is_active=False, fulfillment={"owner_domain": "external"})
        cls.achievement = AchievementDefinition.objects.create(code="availability-achievement-final",
            name="Recette distinction finale")

    def setUp(self):
        self.client.force_login(self.operator)
        self.url = reverse("platform_web:recognition")

    def path(self, kind, obj):
        return reverse("platform_web:recognition-availability", kwargs={"kind": kind, "pk": obj.pk})

    def test_independent_pagination_all_rows_without_duplicate_and_owner_actions(self):
        before_audit = OperationsAuditLog.objects.count()
        before_ledger = RecognitionLedgerEntry.objects.count()
        before_rewards = list(RewardDefinition.objects.order_by("pk").values_list("pk", "is_active"))
        before_achievements = list(AchievementDefinition.objects.order_by("pk").values_list("pk", "is_active"))
        q = {"reward_q": "Recette récompense", "achievement_q": "Recette distinction"}
        first = self.client.get(self.url, {**q, "reward_page": 1, "achievement_page": 1})
        second_rewards = self.client.get(self.url, {**q, "reward_page": 2, "achievement_page": 1})
        second_achievements = self.client.get(self.url, {**q, "reward_page": 1, "achievement_page": 2})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second_rewards.context["achievements"].number, 1)
        self.assertEqual(second_achievements.context["rewards"].number, 1)
        for key, second, expected in (
            ("rewards", second_rewards, RewardDefinition.objects.filter(name__icontains=q["reward_q"])
             .order_by("name", "code", "-version", "pk")),
            ("achievements", second_achievements, AchievementDefinition.objects.filter(name__icontains=q["achievement_q"])
             .order_by("name", "code", "pk")),
        ):
            found = [x.pk for x in first.context[key]] + [x.pk for x in second.context[key]]
            self.assertEqual(found, list(expected.values_list("pk", flat=True)))
            self.assertEqual(len(found), len(set(found)))
        self.assertContains(second_rewards, self.path("reward", self.reward))
        self.assertContains(second_achievements, self.path("achievement", self.achievement))
        self.assertContains(second_rewards, 'name="achievement_page" value="1"')
        self.assertContains(second_achievements, 'name="reward_page" value="1"')
        self.assertEqual(self.client.get(self.path("reward", self.reward)).status_code, 200)
        self.assertEqual(self.client.get(self.path("achievement", self.achievement)).status_code, 200)
        self.assertEqual(OperationsAuditLog.objects.count(), before_audit)
        self.assertEqual(RecognitionLedgerEntry.objects.count(), before_ledger)
        self.assertEqual(list(RewardDefinition.objects.order_by("pk").values_list("pk", "is_active")), before_rewards)
        self.assertEqual(list(AchievementDefinition.objects.order_by("pk").values_list("pk", "is_active")), before_achievements)

    def test_exact_version_and_activation_filters_do_not_merge_families(self):
        response = self.client.get(self.url, {"reward_q": self.reward.code + ":v2", "reward_status": "active",
            "achievement_q": self.achievement.code, "achievement_status": "inactive"})
        self.assertEqual(list(response.context["rewards"]), [self.reward])
        self.assertEqual(list(response.context["achievements"]), [])
        response = self.client.get(self.url, {"reward_q": self.reward.code, "reward_status": "inactive",
            "achievement_q": self.achievement.code, "achievement_status": "active"})
        self.assertEqual([x.version for x in response.context["rewards"]], [1])
        self.assertEqual(list(response.context["achievements"]), [self.achievement])

    def test_limited_operator_only_sees_authorized_definition_family(self):
        # Narrow the synthetic fixture's mandate to check the existing specialized gates.
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE).delete()
        response = self.client.get(self.url, {"achievement_q": self.achievement.code, "reward_q": self.reward.code})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.path("reward", self.reward))
        self.assertNotContains(response, self.achievement.name)
        self.assertNotContains(response, 'name="achievement_q"')
        self.assertNotIn("achievements", response.context)
        self.assertEqual(self.client.get(self.path("achievement", self.achievement)).status_code, 403)

    def test_owner_availability_action_after_old_cap_preserves_ledger(self):
        before = RecognitionLedgerEntry.objects.count()
        for kind, obj in (("reward", self.reward), ("achievement", self.achievement)):
            path = self.path(kind, obj)
            review = self.client.get(path)
            self.assertEqual(review.status_code, 200)
            changed = self.client.post(path, {"confirm": "1", "activate": "0",
                "expected_version": review.context["expected_version"], "reason": "Qualification synthétique",
                **({"family_confirmation": review.context["reward_family_review"]["confirmation"]} if kind=="reward" else {})})
            self.assertEqual(changed.status_code, 302)
            obj.refresh_from_db()
            self.assertFalse(obj.is_active)
            self.assertTrue(OperationsAuditLog.objects.filter(action=f"recognition.{kind}.pause",
                target_id=str(obj.pk)).exists())
        self.assertEqual(RecognitionLedgerEntry.objects.count(), before)
