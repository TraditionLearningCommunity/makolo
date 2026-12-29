"""Historical identities/replies survive the additive stream migration."""
from django.core.management import call_command
from django.db import connection, connections
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from .test_exchange_stream import ExchangeFixture


class ExchangeMigrationTests(ExchangeFixture, TransactionTestCase):
    serialized_rollback = True

    @classmethod
    def _fixture_setup(cls):
        # Ordinary TransactionTestCases can recreate content types/permissions
        # through post_migrate after flushing. The serialized baseline contains
        # those same rows plus the migration-seeded authorization catalog. Reset
        # the test database before loading that snapshot, with no intervening
        # post_migrate, rather than colliding on natural keys.
        for alias in cls._databases_names(include_mirrors=False):
            if hasattr(connections[alias], "_test_serialized_contents"):
                call_command(
                    "flush", database=alias, verbosity=0, interactive=False,
                    reset_sequences=False, inhibit_post_migrate=True,
                )
        super()._fixture_setup()

    def test_old_rows_backfill_in_deterministic_order_without_recreating_them(self):
        first = self.send(reference="historical-first")
        second = self.send(reference="historical-second", reply_to=first)
        ids = (first.pk, second.pk)
        created = (first.created_at, second.created_at)
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        try:
            executor.migrate([("conversations", "0008_collective_access")])
            executor = MigrationExecutor(connection)
            executor.migrate(latest)
            from .point_models import ConversationPoint, PointExchangeEntry
            rows = list(PointExchangeEntry.objects.filter(point=self.point).order_by("sequence"))
            self.assertEqual(tuple(row.pk for row in rows), ids)
            self.assertEqual(tuple(row.created_at for row in rows), created)
            self.assertEqual([row.sequence for row in rows], [1, 2])
            self.assertEqual(rows[1].reply_to_id, first.pk)
            self.assertEqual(rows[0].body, "Message initial")
            self.assertEqual(ConversationPoint.objects.get(pk=self.point.pk).exchange_stream_version, 2)
            self.assertEqual(len(rows[0].origin_payload_hash), 64)
        finally:
            MigrationExecutor(connection).migrate(latest)
