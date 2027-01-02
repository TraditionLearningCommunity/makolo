from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection
from django.test import TransactionTestCase
from django.utils import timezone

from .contracts import ImpactChannel, TemporalProfile
from .models import RecognitionLedgerEntry
from .policy import SimulationPolicyV0
from .services import (
    AttributionShare,
    ensure_cursor,
    get_due_window,
    get_or_create_account,
    process_impact_slice,
    spend_points,
)


User = get_user_model()



@skipUnless(connection.vendor == "postgresql", "Ce test exerce le verrouillage PostgreSQL réel.")
class RecognitionSpendConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def setUp(self):
        self.profile = User.objects.create_user(
            username="recognition-spend-concurrency",
            email="recognition-spend-concurrency@example.com",
            password="Recognition-2026!",
        )
        self.policy = SimulationPolicyV0()
        self.start = timezone.now().replace(microsecond=0)
        cursor = ensure_cursor(
            key="recognition-spend-concurrency",
            policy_version=self.policy.version,
            start_at=self.start,
        )
        window = get_due_window(cursor=cursor, now=self.start + timedelta(hours=24))
        process_impact_slice(
            window=window,
            slice_key="recognition:concurrency:funding",
            accrual_key="recognition:concurrency:funding:real-action",
            channel=ImpactChannel.REAL_ACTION.value,
            temporal_profile=TemporalProfile.PULSE.value,
            occurred_at=self.start + timedelta(hours=1),
            available_at=self.start + timedelta(hours=1),
            impact_delta=Decimal("10"),
            attribution_shares=(AttributionShare(profile=self.profile, share=Decimal("1.00")),),
            points_target_for_cumulative=self.policy.target_points,
            policy_version=self.policy.version,
        )
        self.account = get_or_create_account(profile=self.profile)
        self.account.refresh_from_db()
        self.initial_balance = self.account.points_balance
        self.assertGreater(self.initial_balance, 0)

    def _spend_entire_balance(self, barrier, suffix):
        close_old_connections()
        try:
            account = type(self.account).objects.get(pk=self.account.pk)
            actor_profile = User.objects.get(pk=self.profile.pk)
            barrier.wait(timeout=5)
            try:
                spend_points(
                    account=account,
                    points=self.initial_balance,
                    idempotency_key=f"recognition:concurrent-spend:{suffix}",
                    description="Concurrent Recognition spend test",
                    actor_profile=actor_profile,
                )
            except ValidationError as exc:
                if "Solde de Points insuffisant" not in str(exc):
                    raise
                return "insufficient"
            return "spent"
        finally:
            connection.close()

    def test_two_simultaneous_spends_cannot_consume_same_balance(self):
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(self._spend_entire_balance, barrier, "a"),
                pool.submit(self._spend_entire_balance, barrier, "b"),
            ]
            results = [future.result(timeout=10) for future in futures]

        self.assertEqual(results.count("spent"), 1)
        self.assertEqual(results.count("insufficient"), 1)

        self.account.refresh_from_db()
        self.assertEqual(self.account.points_balance, 0)
        self.assertEqual(self.account.lifetime_spent, self.initial_balance)
        self.assertEqual(
            RecognitionLedgerEntry.objects.filter(account=self.account, kind="spend").count(),
            1,
        )

    def _spend_with_shared_idempotency_key(self, barrier):
        close_old_connections()
        try:
            account = type(self.account).objects.get(pk=self.account.pk)
            actor_profile = User.objects.get(pk=self.profile.pk)
            barrier.wait(timeout=5)
            entry = spend_points(
                account=account,
                points=self.initial_balance,
                idempotency_key="recognition:concurrent-spend:shared",
                description="Concurrent Recognition idempotency test",
                actor_profile=actor_profile,
            )
            return str(entry.pk)
        finally:
            connection.close()

    def test_simultaneous_retries_with_same_key_are_one_spend(self):
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(self._spend_with_shared_idempotency_key, barrier),
                pool.submit(self._spend_with_shared_idempotency_key, barrier),
            ]
            entry_ids = [future.result(timeout=10) for future in futures]

        self.assertEqual(len(set(entry_ids)), 1)
        self.account.refresh_from_db()
        self.assertEqual(self.account.points_balance, 0)
        self.assertEqual(self.account.lifetime_spent, self.initial_balance)
        self.assertEqual(
            RecognitionLedgerEntry.objects.filter(
                account=self.account,
                idempotency_key="recognition:concurrent-spend:shared",
            ).count(),
            1,
        )


    def _redeem_concurrently(self, barrier, account_id, reward_id, profile_id, key):
        from .economy import redeem_reward
        from .models import RecognitionAccount, RewardDefinition

        close_old_connections()
        try:
            account = RecognitionAccount.objects.get(pk=account_id)
            reward = RewardDefinition.objects.get(pk=reward_id)
            profile = User.objects.get(pk=profile_id)
            barrier.wait(timeout=10)
            try:
                result = redeem_reward(owner_account=account, reward=reward, idempotency_key=key,
                                       actor_profile=profile, beneficiary_profile=profile)
            except ValidationError as exc:
                if "Cette clé d'idempotence n'est pas disponible." not in str(exc):
                    raise
                return None
            return str(result.pk)
        finally:
            connection.close()

    def test_simultaneous_exact_redemption_retries_return_one_receipt(self):
        from .models import RecognitionRedemption, RewardDefinition, RewardKind

        reward = RewardDefinition.objects.create(
            code="parallel-redemption-fixture", name="Fixture reward",
            kind=RewardKind.OTHER, points_cost=1, fulfillment={"owner_domain": "fixture"},
        )
        barrier = Barrier(2)
        key = "fixture-parallel-redemption"
        args = (barrier, self.account.pk, reward.pk, self.profile.pk, key)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [f.result(timeout=20) for f in (pool.submit(self._redeem_concurrently, *args),
                                                     pool.submit(self._redeem_concurrently, *args))]
        self.assertIsNotNone(results[0])
        self.assertEqual(results[0], results[1])
        self.assertEqual(RecognitionRedemption.objects.filter(idempotency_key=key).count(), 1)
        self.account.refresh_from_db()
        self.assertEqual(self.account.points_balance, self.initial_balance - 1)
        self.assertEqual(RecognitionLedgerEntry.objects.filter(account=self.account, kind="spend").count(), 1)

    def test_simultaneous_conflicting_redemption_retries_have_one_debit_only(self):
        from .models import RecognitionRedemption, RewardDefinition, RewardKind

        other = User.objects.create_user(username="recognition-parallel-other")
        other_account = get_or_create_account(profile=other)
        other_account.points_balance = self.initial_balance
        other_account.lifetime_earned = self.initial_balance
        other_account.save(update_fields=["points_balance", "lifetime_earned", "updated_at"])
        rewards = [RewardDefinition.objects.create(
            code=f"parallel-reward-{i}", name=f"Fixture {i}",
            kind=RewardKind.OTHER, points_cost=1, fulfillment={"owner_domain": "fixture"},
        ) for i in range(2)]
        barrier = Barrier(2)
        key = "fixture-parallel-distinct"
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(self._redeem_concurrently, barrier, self.account.pk, rewards[0].pk, self.profile.pk, key),
                pool.submit(self._redeem_concurrently, barrier, other_account.pk, rewards[1].pk, other.pk, key),
            ]
            results = [f.result(timeout=20) for f in futures]
        self.assertEqual(results.count(None), 1)
        receipt = RecognitionRedemption.objects.get(idempotency_key=key)
        self.assertIn(str(receipt.pk), results)
        self.account.refresh_from_db()
        other_account.refresh_from_db()
        self.assertEqual(self.account.points_balance + other_account.points_balance, 2 * self.initial_balance - 1)
        self.assertEqual(RecognitionLedgerEntry.objects.filter(account__in=[self.account, other_account], kind="spend").count(), 1)


@skipUnless(connection.vendor == "postgresql", "Ce test exerce le verrouillage PostgreSQL réel.")
class PolicyDraftPreparationConcurrencyTests(TransactionTestCase):
    def test_single_review_creates_only_one_draft_under_parallel_confirmation(self):
        from authorization.constants import PermissionCode, SystemRoleCode
        from authorization.models import AuthorityScope, Permission, Role, RolePermission
        from authorization.platform_services import grant_platform_role
        from .governance_services import prepare_policy_draft, policy_draft_preparation_review
        from .models import PolicyStatus, RecognitionPolicy
        from .test_policy_draft_preparation import make_reference

        # TransactionTestCase flushes the database between tests; restore only
        # the existing canonical authority needed by this synthetic fixture.
        role, _ = Role.objects.get_or_create(code=SystemRoleCode.PLATFORM_ADMIN, is_system=True,
            defaults={"name": "Plateforme", "scope_type": AuthorityScope.PLATFORM})
        permission, _ = Permission.objects.get_or_create(code=PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE,
            defaults={"name": "Préparer Recognition", "domain": "recognition",
                      "scope_type": AuthorityScope.PLATFORM})
        RolePermission.objects.get_or_create(role=role, permission=permission)
        actor = User.objects.create_user(username="draft-preparation-parallel")
        grant_platform_role(profile=actor, role=role)
        source = make_reference()
        review = policy_draft_preparation_review(actor=actor, source=source)
        barrier = Barrier(2)

        def prepare():
            close_old_connections()
            try:
                operator = User.objects.get(pk=actor.pk)
                barrier.wait(timeout=10)
                try:
                    prepare_policy_draft(actor=operator, source_id=source.pk,
                        confirmation=review["confirmation"], reason="Recette concurrence")
                    return "prepared"
                except ValidationError as exc:
                    if "prochain numéro de version" not in str(exc):
                        raise
                    return "stale"
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(prepare), pool.submit(prepare)]
            results = [future.result(timeout=20) for future in futures]
        self.assertCountEqual(results, ["prepared", "stale"])
        self.assertEqual(RecognitionPolicy.objects.filter(code=source.code, status=PolicyStatus.DRAFT).count(), 1)

    def test_single_rule_review_copies_only_once_under_parallel_confirmation(self):
        from authorization.constants import PermissionCode, SystemRoleCode
        from authorization.models import AuthorityScope, Permission, Role, RolePermission
        from authorization.platform_services import grant_platform_role
        from .draft_edit_services import rule_copy_confirmation, copy_draft_rule
        from .governance_services import prepare_policy_draft, policy_draft_preparation_review
        from .test_policy_draft_preparation import make_reference

        role, _ = Role.objects.get_or_create(code=SystemRoleCode.PLATFORM_ADMIN, is_system=True,
            defaults={"name": "Plateforme", "scope_type": AuthorityScope.PLATFORM})
        permission, _ = Permission.objects.get_or_create(code=PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE,
            defaults={"name": "Préparer Recognition", "domain": "recognition",
                      "scope_type": AuthorityScope.PLATFORM})
        RolePermission.objects.get_or_create(role=role, permission=permission)
        actor = User.objects.create_user(username="rule-copy-parallel")
        grant_platform_role(profile=actor, role=role)
        source = make_reference()
        review = policy_draft_preparation_review(actor=actor, source=source)
        draft = prepare_policy_draft(actor=actor, source_id=source.pk,
                                     confirmation=review["confirmation"], reason="Recette concurrence")
        rule = draft.rules.get()
        confirmation = rule_copy_confirmation(actor=actor, policy=draft, rule=rule)
        barrier = Barrier(2)

        def clone(code):
            close_old_connections()
            try:
                operator = User.objects.get(pk=actor.pk)
                barrier.wait(timeout=10)
                try:
                    copy_draft_rule(actor=operator, policy_id=draft.pk, source_rule_id=rule.pk,
                                    code=code, name="Copie de recette", confirmation=confirmation,
                                    reason="Recette concurrence")
                    return "copied"
                except ValidationError as exc:
                    if "Le brouillon a changé" not in str(exc):
                        raise
                    return "stale"
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [future.result(timeout=20) for future in
                       [pool.submit(clone, "copy-one"), pool.submit(clone, "copy-two")]]
        self.assertCountEqual(results, ["copied", "stale"])
        self.assertEqual(draft.rules.count(), 2)
        self.assertEqual(draft.rules.filter(enabled=False).count(), 1)


    def test_same_draft_review_serializes_copy_and_rule_removal(self):
        from authorization.constants import PermissionCode, SystemRoleCode
        from authorization.models import AuthorityScope, Permission, Role, RolePermission
        from authorization.platform_services import grant_platform_role
        from operations.models import OperationsAuditLog
        from .draft_edit_services import (copy_draft_rule, rule_copy_confirmation,
            remove_draft_rule, rule_removal_confirmation)
        from .governance_services import prepare_policy_draft, policy_draft_preparation_review
        from .test_policy_draft_preparation import make_reference

        role, _ = Role.objects.get_or_create(code=SystemRoleCode.PLATFORM_ADMIN, is_system=True,
            defaults={"name": "Plateforme", "scope_type": AuthorityScope.PLATFORM})
        permission, _ = Permission.objects.get_or_create(code=PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE,
            defaults={"name": "Préparer Recognition", "domain": "recognition",
                      "scope_type": AuthorityScope.PLATFORM})
        RolePermission.objects.get_or_create(role=role, permission=permission)
        actor = User.objects.create_user(username="rule-remove-copy-parallel")
        grant_platform_role(profile=actor, role=role)
        source = make_reference()
        review = policy_draft_preparation_review(actor=actor, source=source)
        draft = prepare_policy_draft(actor=actor, source_id=source.pk,
                                     confirmation=review["confirmation"], reason="Recette concurrence")
        rule = draft.rules.get()
        copy_review = rule_copy_confirmation(actor=actor, policy=draft, rule=rule)
        remove_review = rule_removal_confirmation(actor=actor, policy=draft, rule=rule)
        barrier = Barrier(2)

        def act(copy):
            close_old_connections()
            try:
                operator = User.objects.get(pk=actor.pk)
                barrier.wait(timeout=10)
                try:
                    if copy:
                        copy_draft_rule(actor=operator, policy_id=draft.pk, source_rule_id=rule.pk,
                            code="copy-race", name="Copie de recette", confirmation=copy_review,
                            reason="Recette concurrence")
                        return "copied"
                    remove_draft_rule(actor=operator, policy_id=draft.pk, rule_id=rule.pk,
                        confirmation=remove_review, reason="Recette concurrence")
                    return "removed"
                except ValidationError as exc:
                    if "Le brouillon a changé" not in str(exc) and "ne fait pas partie" not in str(exc):
                        raise
                    return "stale"
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [future.result(timeout=20) for future in
                       [pool.submit(act, True), pool.submit(act, False)]]
        self.assertIn("stale", results)
        self.assertIn(draft.rules.count(), [0, 2])
        self.assertEqual(draft.rules.count(), 2 if "copied" in results else 0)
        self.assertEqual(source.rules.count(), 1)
        self.assertEqual(OperationsAuditLog.objects.filter(target_id=str(draft.pk),
            action__in=["recognition.policy_rule_copied", "recognition.policy_rule_removed"]).count(), 1)


@skipUnless(connection.vendor == "postgresql", "Ce test exerce le verrouillage PostgreSQL réel.")
class RewardVersionPreparationConcurrencyTests(TransactionTestCase):
    def test_family_review_from_two_versions_has_one_new_inactive_version(self):
        from authorization.constants import PermissionCode, SystemRoleCode
        from authorization.models import AuthorityScope, Permission, Role, RolePermission
        from authorization.platform_services import grant_platform_role
        from operations.models import OperationsAuditLog
        from .models import RewardDefinition, RewardKind
        from .reward_preparation import prepare_reward_version, reward_preparation_review

        role, _ = Role.objects.get_or_create(code=SystemRoleCode.PLATFORM_ADMIN, is_system=True,
            defaults={"name": "Plateforme", "scope_type": AuthorityScope.PLATFORM})
        permission, _ = Permission.objects.get_or_create(code=PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE,
            defaults={"name": "Économie de reconnaissance", "domain": "recognition",
                      "scope_type": AuthorityScope.PLATFORM})
        RolePermission.objects.get_or_create(role=role, permission=permission)
        actor = User.objects.create_user(username="reward-prepare-parallel")
        grant_platform_role(profile=actor, role=role)
        sources = [RewardDefinition.objects.create(
            code="parallel-reward-version", version=version, name="Synthetic reward",
            kind=RewardKind.OTHER, points_cost=1, fulfillment={"owner_domain": "fixture"},
        ) for version in (1, 2)]
        reviews = [reward_preparation_review(actor=actor, source=source) for source in sources]
        self.assertEqual([r["next_version"] for r in reviews], [3, 3])
        barrier = Barrier(2)

        def prepare(source_id, confirmation):
            close_old_connections()
            try:
                operator = User.objects.get(pk=actor.pk)
                barrier.wait(timeout=10)
                try:
                    prepare_reward_version(actor=operator, source_id=source_id,
                        values={"points_cost": 2, "stock": 2, "valid_from": None, "valid_until": None},
                        confirmation=confirmation, reason="Recette concurrence")
                    return "prepared"
                except ValidationError as exc:
                    if "ont changé" not in str(exc):
                        raise
                    return "stale"
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(prepare, source.pk, review["confirmation"])
                       for source, review in zip(sources, reviews)]
            results = [future.result(timeout=20) for future in futures]
        self.assertCountEqual(results, ["prepared", "stale"])
        self.assertEqual(RewardDefinition.objects.filter(code=sources[0].code).count(), 3)
        new = RewardDefinition.objects.get(code=sources[0].code, version=3)
        self.assertFalse(new.is_active)
        self.assertEqual(OperationsAuditLog.objects.filter(action="recognition.reward_version_prepared",
                                                           target_id=str(new.pk)).count(), 1)
