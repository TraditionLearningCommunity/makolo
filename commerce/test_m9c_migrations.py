from decimal import Decimal

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class CommerceFinancialSnapshotMigrationTests(TransactionTestCase):
    # This test is about the Commerce 0002 → 0003 boundary, not a downgrade
    # of every contemporary domain that happens to depend on an old Account,
    # Activity or Journey migration. Django automatically rolls back the
    # descendants of Commerce 0003 that actually depend on its fields.
    migrate_from = [("commerce", "0002_payment_choices_personal_payee_beneficiary")]
    migrate_to = [("commerce", "0003_financial_quote_snapshot")]

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_legacy_order_totals_become_financial_snapshot_without_inventing_provider_truth(self):
        executor = MigrationExecutor(connection)
        from authorization.models import Role

        role_catalog = set(Role.objects.values_list("pk", "scope_type", "code"))
        rollback = executor.migration_plan(self.migrate_from)
        self.assertTrue(all(backwards for _, backwards in rollback))
        self.assertIn("commerce", {migration.app_label for migration, _ in rollback})
        self.assertNotIn("authorization", {migration.app_label for migration, _ in rollback})
        # Use the state of the real migrated database, including unrelated
        # apps that remain at their valid current schema.
        old_apps = executor.migrate(self.migrate_from).apps

        User = old_apps.get_model("accounts", "User")
        Activity = old_apps.get_model("activities", "Activity")
        Journey = old_apps.get_model("journeys", "Journey")
        Offer = old_apps.get_model("commerce", "Offer")
        CommerceOrder = old_apps.get_model("commerce", "CommerceOrder")
        CommerceOrderItem = old_apps.get_model("commerce", "CommerceOrderItem")
        self.assertNotIn("financial_snapshot", {field.name for field in CommerceOrder._meta.get_fields()})

        user = User.objects.create(username="m9c-commerce-legacy", email="m9c-commerce-legacy@example.test", password="!")
        activity = Activity.objects.create(created_by_id=user.pk, title="M9-C historical activity", slug="m9c-historical-activity")
        journey = Journey.objects.create(
            initiated_by_id=user.pk,
            beneficiary_id=user.pk,
            activity_id=activity.pk,
            workflow="purchase",
            status="confirmed",
        )
        offer = Offer.objects.create(
            activity_id=activity.pk,
            name="Historical offer",
            unit_price=Decimal("125.00"),
            currency="USD",
            payment_mode="upfront",
            status="active",
        )
        order = CommerceOrder.objects.create(
            reference="M9C-LEGACY-001",
            journey_id=journey.pk,
            buyer_id=user.pk,
            status="confirmed",
            currency="USD",
            payment_mode="upfront",
            subtotal=Decimal("250.00"),
            discount_total=Decimal("25.00"),
            total=Decimal("225.00"),
        )
        item = CommerceOrderItem.objects.create(
            order_id=order.pk,
            offer_id=offer.pk,
            beneficiary_id=user.pk,
            quantity=2,
            label_snapshot="Historical offer",
            unit_price=Decimal("125.00"),
            line_subtotal=Decimal("250.00"),
            discount_total=Decimal("25.00"),
            line_total=Decimal("225.00"),
        )

        executor = MigrationExecutor(connection)
        migrated_apps = executor.migrate(self.migrate_to).apps
        self.assertEqual(set(Role.objects.values_list("pk", "scope_type", "code")), role_catalog)
        MigratedOrder = migrated_apps.get_model("commerce", "CommerceOrder")
        MigratedItem = migrated_apps.get_model("commerce", "CommerceOrderItem")

        migrated_order = MigratedOrder.objects.get(pk=order.pk)
        migrated_item = MigratedItem.objects.get(pk=item.pk)
        self.assertEqual(migrated_order.pricing_policy, "seller_net_guaranteed")
        self.assertEqual(migrated_order.expected_payee_amount, Decimal("225.00"))
        self.assertEqual(migrated_order.makolo_amount, Decimal("0.00"))
        self.assertEqual(migrated_order.financial_snapshot["version"], 1)
        self.assertEqual(migrated_order.financial_snapshot["currency"], "USD")
        self.assertEqual(migrated_order.financial_snapshot["subtotal"], "250.00")
        self.assertEqual(migrated_order.financial_snapshot["discount_total"], "25.00")
        self.assertEqual(migrated_order.financial_snapshot["net_base"], "225.00")
        self.assertEqual(migrated_order.financial_snapshot["payer_total"], "225.00")
        self.assertEqual(migrated_order.financial_snapshot["expected_payee_amount"], "225.00")
        self.assertEqual(migrated_order.financial_snapshot["makolo_amount"], "0.00")
        self.assertEqual(migrated_order.financial_snapshot["source"], "legacy_backfill")
        self.assertNotIn("provider", migrated_order.financial_snapshot)
        self.assertNotIn("destination", migrated_order.financial_snapshot)
        self.assertEqual(migrated_item.line_total, Decimal("225.00"))
