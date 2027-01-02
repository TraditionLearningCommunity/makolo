"""F05: add content via the reviewed owner, without publishing it."""
from threading import Barrier, Lock, Thread
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from organizations.models import Organization
from subscriptions.entitlements import resolve_entitlement
from subscriptions.runtime_models import Subscription
from subscriptions.transition_services import complete_subscription_transition, request_subscription_transition
from subscriptions.catalog_addition import add_draft_catalog_content
from subscriptions.models import FeatureDefinition, PlanVersion, SubscriptionPlan
from subscriptions.services import catalog_revision, publish_plan_version


class DraftContentAdditionTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="draft-add-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.plan = SubscriptionPlan.objects.create(code="fixture.draft.add", subject_type="space", plan_type="addon")
        self.source = publish_plan_version(PlanVersion.objects.create(plan=self.plan, version=1, name="Version historique"))
        self.draft = PlanVersion.objects.create(plan=self.plan, version=2, name="Brouillon")
        self.detail = reverse("operations:subscription-version", args=[self.draft.pk])
        self.benefit_url = self.url("benefit")
        self.benefit = {"title": "Avantage synthétique", "position": 0}

    def url(self, kind, *extra, version=None):
        return reverse(f"operations:subscription-{kind}-create", args=[(version or self.draft).pk, *extra])

    def review(self):
        page = self.client.get(self.detail)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'name="expected_revision"')
        self.assertContains(page, "Motif de l’ajout")
        return {"expected_revision": page.context["publication_revision"], "reason": "Ajout de recette"}

    def add(self, url, values):
        self.assertRedirects(self.client.post(url, {**self.review(), **values}), self.detail)

    def test_four_owner_additions_audited_and_unpublished(self):
        previous = catalog_revision(PlanVersion.objects.get(pk=self.source.pk))
        holder = get_user_model().objects.create_user(username="addition-holder")
        space = Organization.objects.create(name="Addition synthetic space", created_by=holder)
        subscription = Subscription.objects.get(space=space)
        transition = request_subscription_transition(subscription=subscription, kind="addon_add",
            target_plan_version=self.source, requested_by=holder, idempotency_key="fixture-addition-old")
        complete_subscription_transition(transition=transition)
        before = resolve_entitlement(space, "team.members")
        self.add(self.benefit_url, self.benefit)
        self.add(self.url("entitlement"), {"feature": FeatureDefinition.objects.get(code="team.members").pk, "value": "12"})
        entry = self.draft.entitlements.get()
        requirement = {"key": "fixture.member.threshold", "title": "Membres nécessaires", "mode": "automatic",
                       "evaluator_key": "space.member_count", "operator": ">=", "threshold": 2,
                       "position": 0, "mandatory": "on", "disclosure": "visible"}
        self.add(self.url("entitlement-requirement", entry.pk), requirement)
        self.add(self.url("requirement"), {**requirement, "phase": "acquisition", "failure_policy": "deny"})
        for kind, obj in (("benefit", self.draft.benefits.get()), ("entitlement", entry),
                          ("entitlement_requirement", entry.requirements.get()), ("plan_requirement", self.draft.requirements.get())):
            audit = OperationsAuditLog.objects.get(action=f"subscription.{kind}.added", target_id=str(obj.pk))
            self.assertEqual(audit.actor, self.operator)
            self.assertEqual(audit.metadata["plan_version_id"], str(self.draft.pk))
        self.plan.refresh_from_db()
        self.draft.refresh_from_db()
        self.assertEqual(self.plan.current_version_id, self.source.pk)
        self.assertEqual(self.draft.status, "draft")
        self.assertEqual(catalog_revision(PlanVersion.objects.get(pk=self.source.pk)), previous)
        self.assertFalse(self.source.entitlements.exists())
        after = resolve_entitlement(space, "team.members")
        self.assertEqual((after.allowed, after.effective_value), (before.allowed, before.effective_value))
        self.assertTrue(subscription.items.filter(plan_version=self.source, status="active").exists())

    def test_stale_missing_review_duplicate_and_revocation(self):
        old = self.review()
        self.client.post(self.benefit_url, self.benefit)
        self.assertFalse(self.draft.benefits.exists())
        self.add(self.benefit_url, self.benefit)
        self.client.post(self.benefit_url, {**old, "title": "Autre", "position": 1})
        self.assertEqual(self.draft.benefits.count(), 1)
        self.client.post(self.benefit_url, {**self.review(), **self.benefit})
        self.assertEqual(self.draft.benefits.count(), 1)
        self.assertEqual(OperationsAuditLog.objects.filter(action="subscription.benefit.added").count(), 1)
        self.assertEqual(self.client.post(self.url("benefit", version=self.source), {**self.review(), **self.benefit}).status_code, 404)
        fresh = self.review()
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.benefit_url, {**fresh, "title": "Autre", "position": 1}).status_code, 403)
        self.assertEqual(self.draft.benefits.count(), 1)

    def test_audit_failure_rolls_back_the_added_content(self):
        values = {"title": "Rollback", "description": "", "icon": "", "position": 0, "is_highlighted": False}
        with patch("operations.services.audit_action", side_effect=RuntimeError("synthetic audit failure")):
            with self.assertRaises(RuntimeError):
                add_draft_catalog_content(actor=self.operator, version_id=self.draft.pk,
                    kind="benefit", values=values, expected_revision=self.review()["expected_revision"], reason="Rollback")
        self.assertFalse(self.draft.benefits.exists())


@skipUnless(connection.vendor == "postgresql", "Reviewed draft creation locks require PostgreSQL")
class DraftContentAdditionConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def test_same_revision_concurrent_additions_have_one_winner(self):
        actor = get_user_model().objects.create_user(username="draft-add-concurrent")
        from authorization.constants import PermissionCode
        from test_support.platform_authority import grant_test_platform_permissions

        grant_test_platform_permissions(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE)
        plan = SubscriptionPlan.objects.create(code="fixture.add.concurrent", subject_type="profile", plan_type="addon")
        version = PlanVersion.objects.create(plan=plan, version=1, name="Synthetic concurrent draft")
        token = catalog_revision(version)
        barrier, lock = Barrier(2), Lock()
        results = []

        def add(position):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                add_draft_catalog_content(actor=actor, version_id=version.pk, kind="benefit",
                    values={"title": f"Synthetic {position}", "description": "", "icon": "",
                            "position": position, "is_highlighted": False},
                    expected_revision=token, reason="Synthetic review")
                result = "ok"
            except ValidationError:
                result = "stale"
            except Exception as exc:
                result = repr(exc)
            finally:
                connections.close_all()
            with lock:
                results.append(result)

        threads = [Thread(target=add, args=(position,)) for position in (0, 1)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertCountEqual(results, ["ok", "stale"])
        self.assertEqual(version.benefits.count(), 1)
        self.assertEqual(OperationsAuditLog.objects.filter(action="subscription.benefit.added").count(), 1)
