"""Restore canonical migration-seeded authorization references in empty test databases."""
from importlib import import_module

from django.apps import apps
from django.conf import settings
from django.db import transaction


AUTHORITY_SEEDS = (
    ("0002_seed_roles_and_backfill", "seed_and_backfill"),
    ("0003_group_scope", "seed_group_authority"),
    ("0004_space_places_permissions", "seed_space_place_permissions"),
    ("0006_activity_permissions", "migrate_activity_permissions"),
    ("0007_activity_roles", "migrate_activity_roles"),
    ("0008_journey_access_permissions", "seed_journey_access_permissions"),
    ("0009_commerce_capacity_permissions", "seed_commerce_capacity_permissions"),
    ("0010_scanner_operations_permissions", "seed_permissions"),
    ("0011_activity_finance_permissions", "seed_activity_finance"),
    ("0012_services_opportunity_permissions", "seed_t34b_authorization"),
    ("0013_subscription_permissions", "seed_subscription_permissions"),
    ("0014_trust_permissions", "seed_trust_permissions"),
    ("0015_dossier_scope", "seed_dossier_authority"),
    ("0016_action_network_permissions", "seed_action_network_permissions"),
    ("0017_conversation_permissions", "seed_conversation_permissions"),
    ("0018_project_scope", "seed_project_authority"),
    ("0018_recognition_permissions", "seed"),
    ("0020_account_relation_review_capability", "define_relation_review"),
)


@transaction.atomic
def restore_test_authority_catalog():
    """Replay the same catalogue as prepare_e2e, not application policy.

    TransactionTestCase flush preserves migration history, not the rows
    installed by data migrations. Never run the legacy backfill against
    users or Spaces, and never run this helper outside test/E2E settings.
    """
    if not (getattr(settings, "IS_TEST", False) or getattr(settings, "IS_E2E", False)):
        raise RuntimeError("Test authority catalogue requires test or E2E settings.")
    if apps.get_model("accounts", "User").objects.exists() or apps.get_model("organizations", "Organization").objects.exists():
        raise RuntimeError("Test authority catalogue requires an empty fixture database.")
    for migration, seed in AUTHORITY_SEEDS:
        module = import_module(f"authorization.migrations.{migration}")
        getattr(module, seed)(apps, None)
