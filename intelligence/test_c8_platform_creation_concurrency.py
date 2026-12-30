"""C8 PostgreSQL evidence: distinct operators share Platform connection ownership."""
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, connections
from django.test import TransactionTestCase

from accounts.models import User, UserProfile
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from intelligence.connection_management import create_connection
from intelligence.models import ProviderConnection, ProviderScope
from subscriptions.catalog_defaults import ensure_default_catalog


@skipUnless(connection.vendor == "postgresql", "Real transaction lock behavior requires PostgreSQL.")
@patch.dict(
    "os.environ",
    {"INTELLIGENCE_CREDENTIAL_MASTER_KEY": "unit-c8-platform-lock-key"},
)
class PlatformConcurrentConnectionTests(TransactionTestCase):
    def setUp(self):
        # TransactionTestCase flushes migration-seeded authority catalogs.
        # Reuse the canonical seeding logic, as the subscription/loyalty race
        # fixtures do; neither grant checks nor the duplicate race are mocked.
        import_module(
            "authorization.migrations.0002_seed_roles_and_backfill"
        ).seed_and_backfill(apps, None)
        # A previous serialized transaction fixture can inhibit post_migrate.
        # Bootstrap the canonical technical BASE before creating Profiles;
        # never create a paid tier or alter runtime subscription policy.
        ensure_default_catalog()
        self.operators = []
        for index in range(2):
            actor = User.objects.create_user(
                username=f"c8-platform-operator-{index}",
                password="test",
            )
            UserProfile.objects.create(user=actor)
            grant_platform_role(
                profile=actor, role=SystemRoleCode.PLATFORM_ADMIN,
                granted_by=actor,
            )
            self.operators.append(actor.pk)

    def test_distinct_platform_operators_cannot_create_duplicate_provider(self):
        barrier = Barrier(2, timeout=10)

        def create(actor_id):
            close_old_connections()
            try:
                barrier.wait()
                actor = User.objects.get(pk=actor_id)
                try:
                    create_connection(
                        actor=actor, scope=ProviderScope.PLATFORM,
                        payload={
                            "provider": "tavily",
                            "name": "C8 shared provider",
                            "api_key": "C8-NOT-LOGGED-KEY",
                            "consent": True,
                        },
                    )
                except ValidationError:
                    return "duplicate"
                return "created"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(create, self.operators))
        self.assertCountEqual(outcomes, ["created", "duplicate"])
        self.assertEqual(
            ProviderConnection.objects.filter(
                scope=ProviderScope.PLATFORM,
                name="C8 shared provider",
            ).count(),
            1,
        )
