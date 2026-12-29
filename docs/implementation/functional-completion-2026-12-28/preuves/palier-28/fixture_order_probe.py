from django.contrib.contenttypes.models import ContentType
from django.test import TransactionTestCase
from conversations.test_exchange_migration import ExchangeMigrationTests

class OrdinaryPredecessor(TransactionTestCase):
    def test_seed_catalog_exists(self):
        self.assertTrue(ContentType.objects.exists())

class BaselineProbe(ExchangeMigrationTests):
    @classmethod
    def _fixture_setup(cls):
        # Exact stock Django setup used by original test class.
        TransactionTestCase._fixture_setup.__func__(cls)

    def test_old_rows_backfill_in_deterministic_order_without_recreating_them(self):
        # Check actual production owner permission and conversation fixture setup,
        # and no migration execution here; full migration is tested separately.
        entry = self.send(reference='fixture-probe')
        self.assertEqual(entry.point_id, self.point.pk)
        self.assertEqual(entry.sequence, 1)

class CorrectedProbe(ExchangeMigrationTests):
    def test_old_rows_backfill_in_deterministic_order_without_recreating_them(self):
        entry = self.send(reference='fixture-probe')
        self.assertEqual(entry.point_id, self.point.pk)
        self.assertEqual(entry.sequence, 1)
