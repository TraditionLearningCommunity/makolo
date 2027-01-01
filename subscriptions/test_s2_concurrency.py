from __future__ import annotations

import threading
import unittest

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection, connections
from django.test import TransactionTestCase

from organizations.models import Organization

from .models import Subscription, SubscriptionItem
from .runtime_services import ensure_subscription_for_profile, ensure_subscription_for_space


User = get_user_model()


@unittest.skipUnless(connection.vendor == "postgresql", "S2 concurrency invariants require PostgreSQL")
class SubscriptionConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def _run_concurrently(self, func, subject_pk):
        barrier = threading.Barrier(2)
        errors = []

        def worker():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                func(subject_pk)
            except Exception as exc:  # assertions inspect exact absence below
                errors.append(exc)
            finally:
                # Worker threads own separate Django/PostgreSQL connections.
                # Close them explicitly so the test database can be dropped.
                connections.close_all()

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])

    def test_profile_bootstrap_concurrency_keeps_one_subscription_and_base(self):
        profile = User.objects.create_user(username="s2-concurrent-profile", email="s2-concurrent-profile@example.test", password="x")
        Subscription.objects.get(profile=profile).delete()

        def ensure(pk):
            ensure_subscription_for_profile(User.objects.get(pk=pk))

        self._run_concurrently(ensure, profile.pk)
        subscription = Subscription.objects.get(profile=profile)
        self.assertEqual(Subscription.objects.filter(profile=profile).count(), 1)
        self.assertEqual(SubscriptionItem.objects.filter(subscription=subscription, status="active", item_type="base").count(), 1)

    def test_space_bootstrap_concurrency_keeps_one_subscription_and_base(self):
        creator = User.objects.create_user(username="s2-concurrent-owner", email="s2-concurrent-owner@example.test", password="x")
        space = Organization.objects.create(name="S2 Concurrent Space", created_by=creator)
        Subscription.objects.get(space=space).delete()

        def ensure(pk):
            ensure_subscription_for_space(Organization.objects.get(pk=pk))

        self._run_concurrently(ensure, space.pk)
        subscription = Subscription.objects.get(space=space)
        self.assertEqual(Subscription.objects.filter(space=space).count(), 1)
        self.assertEqual(SubscriptionItem.objects.filter(subscription=subscription, status="active", item_type="base").count(), 1)


    def test_replacement_preparation_concurrency_keeps_unique_next_draft(self):
        from authorization.constants import PermissionCode, SystemRoleCode
        from authorization.models import AuthorityScope, Permission, Role, RolePermission
        from authorization.platform_services import grant_platform_role
        from .models import PlanVersion, SubscriptionPlan
        from .services import CatalogTransitionError, catalog_revision, prepare_plan_replacement, publish_plan_version

        role, _ = Role.objects.get_or_create(code=SystemRoleCode.PLATFORM_ADMIN, is_system=True,
            defaults={"name":"Plateforme","scope_type":AuthorityScope.PLATFORM})
        permission, _ = Permission.objects.get_or_create(code=PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE,
            defaults={"name":"Gérer catalogue","domain":"subscriptions","scope_type":AuthorityScope.PLATFORM})
        RolePermission.objects.get_or_create(role=role,permission=permission)
        actor = User.objects.create_user(username="s2-replacement-concurrency")
        grant_platform_role(profile=actor,role=role)
        plan = SubscriptionPlan.objects.create(code="s2.replacement.concurrent",subject_type="profile",plan_type="addon")
        source = publish_plan_version(PlanVersion.objects.create(plan=plan,version=1,name="Version courante"))
        # The reviewed GET reloads the published version and its plan. The return
        # object of publish_plan_version carries the pre-publication related plan,
        # whose current_version and timestamp are intentionally stale fingerprints.
        source = PlanVersion.objects.select_related("plan").get(pk=source.pk)
        revision = catalog_revision(source)
        results = []

        def prepare(pk):
            try:
                draft = prepare_plan_replacement(pk, actor=User.objects.get(pk=actor.pk), expected_revision=revision)
                results.append(draft.pk)
            except CatalogTransitionError as exc:
                if "prochaine version existe" not in str(exc):
                    raise
                results.append("already_exists")

        self._run_concurrently(prepare,source.pk)
        self.assertEqual(results.count("already_exists"),1)
        self.assertEqual(plan.versions.filter(version=2,status="draft").count(),1)
        plan.refresh_from_db()
        self.assertEqual(plan.current_version_id,source.pk)

    def test_billing_removal_and_publication_cannot_both_use_the_same_revision(self):
        from decimal import Decimal
        from authorization.constants import PermissionCode, SystemRoleCode
        from authorization.models import AuthorityScope, Permission, Role, RolePermission
        from authorization.platform_services import grant_platform_role
        from .billing_models import PlanVersionBillingTerms
        from .models import PlanVersion, SubscriptionPlan
        from .services import (
            CatalogTransitionError, catalog_revision, publish_plan_version,
            remove_draft_plan_version_billing_terms, save_plan_version_billing_terms,
        )

        role, _ = Role.objects.get_or_create(code=SystemRoleCode.PLATFORM_ADMIN, is_system=True,
            defaults={"name":"Plateforme","scope_type":AuthorityScope.PLATFORM})
        permission, _ = Permission.objects.get_or_create(code=PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE,
            defaults={"name":"Gérer catalogue","domain":"subscriptions","scope_type":AuthorityScope.PLATFORM})
        RolePermission.objects.get_or_create(role=role, permission=permission)
        actor = User.objects.create_user(username="s2-billing-removal-concurrency")
        grant_platform_role(profile=actor, role=role)
        plan = SubscriptionPlan.objects.create(
            code="s2.billing.remove.concurrent", subject_type="profile", plan_type="addon",
        )
        draft = PlanVersion.objects.create(plan=plan, version=1, name="Fixture concurrent draft")
        save_plan_version_billing_terms(
            draft, amount=Decimal("11.00"), currency="USD", billing_period_unit="month",
            billing_period_count=1, payment_due_days=0, grace_period_days=3,
        )
        revision = catalog_revision(PlanVersion.objects.get(pk=draft.pk))
        actions = ["publish", "remove"]
        action_lock = threading.Lock()
        results = []

        def run(pk):
            with action_lock:
                action = actions.pop()
            try:
                if action == "publish":
                    publish_plan_version(pk, expected_revision=revision)
                else:
                    remove_draft_plan_version_billing_terms(pk, actor=User.objects.get(pk=actor.pk), expected_revision=revision)
            except CatalogTransitionError:
                results.append((action, "refused"))
            else:
                results.append((action, "done"))

        self._run_concurrently(run, draft.pk)
        draft.refresh_from_db()
        plan.refresh_from_db()
        outcome = dict(results)
        self.assertEqual(sorted(outcome.values()), ["done", "refused"])
        if outcome["publish"] == "done":
            self.assertEqual(draft.status, "published")
            self.assertEqual(plan.current_version_id, draft.pk)
            self.assertEqual(PlanVersionBillingTerms.objects.get(plan_version=draft).amount, Decimal("11.00"))
        else:
            self.assertEqual(draft.status, "draft")
            self.assertIsNone(plan.current_version_id)
            self.assertFalse(PlanVersionBillingTerms.objects.filter(plan_version=draft).exists())
