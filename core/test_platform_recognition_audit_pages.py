"""Recognition audit history: independently bounded pages of already admitted rows."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from recognition.models import RecognitionLedgerEntry, RecognitionPolicy, RewardDefinition
from recognition.services import get_or_create_account


class PlatformRecognitionAuditPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.operator = users.objects.create_user(username="recognition-audit-operator", first_name="Synthetic", last_name="Operator")
        cls.mandate = grant_platform_role(profile=cls.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        cls.holder = users.objects.create_user(username="recognition-private-holder", email="private-holder@example.test")
        account = get_or_create_account(profile=cls.holder)
        instant = timezone.now()
        with patch("django.utils.timezone.now", return_value=instant):
            OperationsAuditLog.objects.bulk_create([
                OperationsAuditLog(actor=cls.operator, action="recognition.policy_draft_prepared",
                    target_type="recognition_policy", target_id=f"fixture-target-{i}",
                    summary="fixture-private-summary", before={"private": "fixture-private-before"},
                    after={"private": "fixture-private-after"}, metadata={"reason": "fixture-private-reason"})
                for i in range(103)
            ])
            OperationsAuditLog.objects.create(actor=cls.operator, action="incident.created",
                target_type="incident", target_id="fixture-incident", summary="not-recognition")
            RecognitionLedgerEntry.objects.bulk_create([
                RecognitionLedgerEntry(account=account, kind="grant", points=i+1,
                    description="fixture-private-ledger-description", idempotency_key=f"synthetic-private-key-{i}",
                    actor_profile=cls.holder, metadata={"private": "fixture-private-ledger-metadata"},
                    policy_version="fixture-policy:v1") for i in range(102)
            ])
        cls.policy = RecognitionPolicy.objects.create(code="fixture-policy", name="Synthetic policy")
        cls.reward = RewardDefinition.objects.create(code="fixture-reward", name="Synthetic reward",
                                                    points_cost=1, fulfillment={"owner_domain": "fixture"})

    def setUp(self):
        self.client.force_login(self.operator)
        self.url = reverse("platform_web:recognition")

    def test_both_histories_traversable_independent_without_duplicates_or_wider_fields(self):
        expected_actions = list(OperationsAuditLog.objects.filter(action__startswith="recognition.")
                                .order_by("-created_at", "-pk").values_list("pk", flat=True))
        expected_ledger = list(RecognitionLedgerEntry.objects.order_by("-created_at", "-pk").values_list("pk", flat=True))
        before = (OperationsAuditLog.objects.count(), RecognitionLedgerEntry.objects.count())
        first = self.client.get(self.url, {"policy_q": self.policy.code, "reward_q": self.reward.code})
        self.assertEqual(first.context["recognition_actions"].number, 1)
        self.assertEqual(first.context["recognition_ledger"].number, 1)
        self.assertIn("no-store", first["Cache-Control"])
        self.assertContains(first, "Pages des décisions")
        self.assertContains(first, "Pages des mouvements")
        pages = {"recognition_actions": [], "recognition_ledger": []}
        for number in (1, 2, 3):
            for key, other in (("recognition_actions", "recognition_ledger"), ("recognition_ledger", "recognition_actions")):
                response = self.client.get(self.url, {f"{key}_page": number, f"{other}_page": 1,
                                                     "policy_q": self.policy.code, "reward_q": self.reward.code})
                self.assertEqual(response.status_code, 200)
                page = response.context[key]
                self.assertEqual(page.number, number)
                self.assertEqual(response.context[other].number, 1)
                self.assertLessEqual(len(page), 50)
                pages[key].extend(row.pk for row in page)
                self.assertContains(response, 'name="policy_q" value="fixture-policy"')
                self.assertContains(response, f'name="{key}_page" value="{number}"')
                if page.has_next():
                    self.assertContains(response, f"{key}_page={number+1}")
                for marker in ("fixture-private-summary", "fixture-private-reason", "fixture-private-before",
                               "fixture-private-ledger-description", "fixture-private-ledger-metadata",
                               "private-holder@example.test", "recognition-private-holder", "not-recognition"):
                    self.assertNotContains(response, marker)
                row = page[0]
                if key == "recognition_actions":
                    self.assertTrue({"target_id", "before", "after", "summary", "metadata"} <= row.get_deferred_fields())
                    self.assertIn("email", row.actor.get_deferred_fields())
                else:
                    self.assertTrue({"account_id", "actor_profile_id", "description", "metadata", "idempotency_key"} <= row.get_deferred_fields())
                    self.assertFalse(row._state.fields_cache)
        self.assertEqual(pages["recognition_actions"], expected_actions)
        self.assertEqual(pages["recognition_ledger"], expected_ledger)
        self.assertEqual(len(set(pages["recognition_actions"])), 103)
        self.assertEqual(len(set(pages["recognition_ledger"])), 102)
        self.assertEqual((OperationsAuditLog.objects.count(), RecognitionLedgerEntry.objects.count()), before)

    def test_bad_page_values_have_stable_announced_bounds(self):
        response = self.client.get(self.url, {"recognition_actions_page": "bad", "recognition_ledger_page": "9999"})
        self.assertEqual(response.context["recognition_actions"].number, 1)
        self.assertEqual(response.context["recognition_ledger"].number, 3)
        self.assertContains(response, "Page 3 sur 3")
        self.assertNotContains(response, "recognition_ledger_page=4")

    def test_explicit_audit_scope_neither_infers_catalogue_rights_nor_accepts_other_roles(self):
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_RECOGNITION_AUDIT_VIEW,
        ).delete()
        response = self.client.get(self.url, {"policy_q": self.policy.code, "reward_q": self.reward.code,
                                             "recognition_actions_page": 2, "recognition_ledger_page": 3})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["recognition_actions"].number, 2)
        self.assertEqual(response.context["recognition_ledger"].number, 3)
        self.assertNotIn("policies", response.context)
        self.assertNotIn("rewards", response.context)
        self.assertNotContains(response, self.policy.name)
        self.assertNotContains(response, self.reward.name)
        # Test an operator with economy authority only, not audit authority.
        from authorization.models import Permission
        RolePermission.objects.filter(role=self.mandate.role).delete()
        RolePermission.objects.create(role=self.mandate.role, permission=Permission.objects.get(
            code=PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE))
        with CaptureQueriesContext(connection) as recorded:
            refused = self.client.get(self.url, {"recognition_actions_page": 2, "recognition_ledger_page": 3})
        self.assertEqual(refused.status_code, 200)
        self.assertNotIn("recognition_actions", refused.context)
        self.assertNotIn("recognition_ledger", refused.context)
        self.assertFalse(any("operations_operationsauditlog" in q["sql"].lower() or
                             "recognition_recognitionledgerentry" in q["sql"].lower() for q in recorded))
        self.assertNotContains(refused, "Pages des décisions")
        self.assertNotContains(refused, 'name="recognition_actions_page"')
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.get(self.url).status_code, 403)
