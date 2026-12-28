"""Real PostgreSQL concurrency: exactly one subscription and one bonus."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

from django.db import close_old_connections, connection, connections
from django.test import TransactionTestCase

from .models import LoyaltyAccount, LoyaltyLedgerEntry, MembershipPlan, MembershipStatus, MembershipSubscription
from .services import activate_membership, request_membership
from .tests import LoyaltyFixtureMixin, User


class MembershipConcurrencyTests(LoyaltyFixtureMixin, TransactionTestCase):
    def setUp(self):
        self.build_fixture()

    def test_paid_join_and_activation_retries_are_idempotent(self):
        if connection.vendor != "postgresql":
            self.skipTest("Row locks qualified on PostgreSQL.")
        plan = MembershipPlan.objects.create(
            program=self.program, name="Concurrent paid plan", code="PAID",
            price=Decimal("10.00"), currency="USD", duration_days=30,
            join_bonus_points=10, created_by=self.owner,
        )

        def concurrently(action):
            barrier = Barrier(2)

            def worker():
                close_old_connections()
                try:
                    barrier.wait(timeout=10)
                    result = action()
                    return result.pk, result.status
                finally:
                    connections.close_all()

            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [executor.submit(worker) for _ in range(2)]
                return [future.result(timeout=30) for future in futures]

        joins = concurrently(lambda: request_membership(
            user=User.objects.get(pk=self.participant.pk),
            plan=MembershipPlan.objects.get(pk=plan.pk),
            expected_price=Decimal("10.00"), expected_currency="USD",
            expected_duration_days=30,
        ))
        self.assertEqual(joins[0], joins[1])
        subscription_id, status = joins[0]
        self.assertEqual(status, MembershipStatus.PENDING)
        self.assertEqual(MembershipSubscription.objects.filter(program=self.program, user=self.participant).count(), 1)
        activations = concurrently(lambda: activate_membership(
            subscription=MembershipSubscription.objects.get(pk=subscription_id),
            actor=User.objects.get(pk=self.finance.pk),
        ))
        self.assertEqual(activations, [(subscription_id, MembershipStatus.ACTIVE)] * 2)
        account = LoyaltyAccount.objects.get(program=self.program, user=self.participant)
        self.assertEqual(account.points_balance, 10)
        self.assertEqual(LoyaltyLedgerEntry.objects.filter(account=account).count(), 1)
