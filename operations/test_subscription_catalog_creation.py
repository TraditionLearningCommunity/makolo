"""F05 exact owner creation review and append-only intervention history."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, close_old_connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from subscriptions.contracts import PlanVersionStatus
from subscriptions.models import PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription


class SubscriptionCatalogCreationTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="catalog-creation-test")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.holder = get_user_model().objects.create_user(username="catalog-creation-holder")
        self.client.force_login(self.operator)

    @staticmethod
    def plan_data():
        return {"code": "f05.catalog.creation", "subject_type": "profile", "plan_type": "addon",
                "is_active": "on", "reason": "Préparation de recette"}

    @staticmethod
    def version_data(expected_revision):
        return {"name": "Offre inédite de recette", "short_description": "Préparation",
                "description": "", "catalog_visibility": "public", "acquisition_mode": "self_service",
                "display_order": 0, "change_summary": "", "reason": "Préparation de première version",
                "expected_revision": expected_revision}

    def plan_url(self):
        return reverse("operations:subscription-plan-create")

    def version_url(self, plan):
        return reverse("operations:subscription-version-create", args=[plan.pk])

    def review(self, plan):
        response = self.client.get(reverse("operations:subscription-plan", args=[plan.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Motif de préparation")
        return response.context["version_creation_revision"]

    def create_plan(self):
        response = self.client.post(self.plan_url(), self.plan_data())
        plan = SubscriptionPlan.objects.get(code=self.plan_data()["code"])
        self.assertRedirects(response, reverse("operations:subscription-plan", args=[plan.pk]))
        return plan

    def audit(self, action):
        return OperationsAuditLog.objects.filter(action=action, actor=self.operator)

    def test_creation_records_exact_owner_audit_and_remains_unpublished(self):
        subscriptions_before = Subscription.objects.count()
        catalog = self.client.get(reverse("operations:subscription-catalog"))
        self.assertContains(catalog, "Motif de préparation")
        plan = self.create_plan()
        self.assertIsNone(plan.current_version_id)
        log = self.audit("subscription.plan.create").get(target_id=str(plan.pk))
        self.assertEqual(log.after["code"], plan.code)
        self.assertIsNone(log.after["current_version_id"])
        self.assertEqual(log.metadata["reason"], self.plan_data()["reason"])
        data = self.version_data(self.review(plan))
        response = self.client.post(self.version_url(plan), data)
        version = plan.versions.get()
        self.assertRedirects(response, reverse("operations:subscription-version", args=[version.pk]))
        log = self.audit("subscription.plan_version.create").get(target_id=str(version.pk))
        self.assertEqual(log.after["status"], PlanVersionStatus.DRAFT)
        self.assertEqual(log.after["version"], 1)
        self.assertEqual(log.metadata["plan_id"], str(plan.pk))
        self.assertIsNone(log.after["current_version_id"])
        plan.refresh_from_db()
        self.assertIsNone(plan.current_version_id)
        self.assertEqual(Subscription.objects.count(), subscriptions_before)
        self.client.force_login(self.holder)
        self.assertNotContains(self.client.get(reverse("subscriptions:home")), version.name)

    def test_private_staff_offer_web_contract_matches_browser_scenario(self):
        catalog = self.client.get(reverse("operations:subscription-catalog"))
        self.assertContains(catalog, "Créer une offre")
        self.assertTrue(catalog.context["plan_form"].fields["reason"].required)
        payload = {**self.plan_data(), "plan_type": "base"}
        response = self.client.post(self.plan_url(), {k: v for k, v in payload.items() if k != "reason"})
        self.assertRedirects(response, reverse("operations:subscription-catalog"))
        self.assertFalse(SubscriptionPlan.objects.filter(code=payload["code"]).exists())
        self.client.post(self.plan_url(), payload)
        plan = SubscriptionPlan.objects.get(code=payload["code"])
        page = self.client.get(reverse("operations:subscription-plan", args=[plan.pk]))
        self.assertContains(page, "Nouvelle version v1")
        self.assertContains(page, "Créer le brouillon")
        self.assertTrue(page.context["version_form"].fields["reason"].required)
        data = {**self.version_data(page.context["version_creation_revision"]),
                "catalog_visibility": "internal", "acquisition_mode": "staff_only", "display_order": 90}
        response = self.client.post(self.version_url(plan), {k: v for k, v in data.items() if k != "reason"})
        self.assertRedirects(response, reverse("operations:subscription-plan", args=[plan.pk]))
        self.assertFalse(plan.versions.exists())
        self.client.post(self.version_url(plan), data)
        version = plan.versions.get()
        detail = self.client.get(reverse("operations:subscription-version", args=[version.pk]))
        self.assertContains(detail, "Cette version n’est pas proposée au catalogue public actuellement.")
        private = "Les réglages actuels ne permettent pas une présence dans le catalogue public en libre-service."
        self.assertContains(detail, private)
        self.client.post(reverse("operations:subscription-version-publish", args=[version.pk]), {
            "confirmed": "yes", "reason": "Publication synthétique", "expected_revision": detail.context["publication_revision"],
        })
        version.refresh_from_db()
        self.assertEqual(version.status, "published")
        self.assertEqual(version.catalog_visibility, "internal")
        self.assertEqual(version.acquisition_mode, "staff_only")
        self.assertContains(self.client.get(reverse("operations:subscription-version", args=[version.pk])), private)
        self.client.force_login(self.holder)
        self.assertNotContains(self.client.get(reverse("subscriptions:home")), version.name)

    def test_replay_rejected_and_new_review_allows_next_empty_draft(self):
        plan = self.create_plan()
        data = self.version_data(self.review(plan))
        self.client.post(self.version_url(plan), data)
        self.client.post(self.version_url(plan), data)
        self.assertEqual(plan.versions.count(), 1)
        self.assertEqual(self.audit("subscription.plan_version.create").count(), 1)
        self.client.post(self.version_url(plan), self.version_data(self.review(plan)))
        self.assertEqual(list(plan.versions.values_list("version", flat=True)), [1, 2])
        self.assertEqual(self.audit("subscription.plan_version.create").count(), 2)
        self.client.post(self.plan_url(), self.plan_data())
        self.assertEqual(self.audit("subscription.plan.create").count(), 1)

    def test_missing_reason_wrong_plan_and_revoked_authority_have_no_audit(self):
        self.client.post(self.plan_url(), {**self.plan_data(), "reason": ""})
        self.assertFalse(SubscriptionPlan.objects.filter(code=self.plan_data()["code"]).exists())
        plan = self.create_plan()
        other = SubscriptionPlan.objects.create(code="f05.catalog.other", plan_type="addon", subject_type="profile")
        data = self.version_data(self.review(plan))
        self.client.post(self.version_url(other), data)
        self.client.post(self.version_url(plan), {**data, "reason": ""})
        self.client.post(self.version_url(plan), {**data, "status": "published"})
        self.assertEqual(PlanVersion.objects.filter(plan__in=[plan,other]).count(), 0)
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.post(self.version_url(plan), data).status_code, 403)
        self.assertFalse(self.audit("subscription.plan_version.create").exists())

    def test_review_binds_actor_and_plan_state_without_changing_offer_policy(self):
        plan = self.create_plan()
        data = self.version_data(self.review(plan))
        other = get_user_model().objects.create_user(username="catalog-other-authorized")
        grant_platform_role(profile=other, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(other)
        self.client.post(self.version_url(plan), data)
        self.assertEqual(plan.versions.count(), 0)
        self.client.force_login(self.operator)
        # Existing owner-admin state change, not performed by the creation action.
        SubscriptionPlan.objects.filter(pk=plan.pk).update(is_active=False)
        self.client.post(self.version_url(plan), data)
        self.assertEqual(plan.versions.count(), 0)
        self.assertFalse(self.audit("subscription.plan_version.create").exists())
        self.client.post(self.version_url(plan), self.version_data(self.review(plan)))
        self.assertEqual(plan.versions.count(), 1)
        plan.refresh_from_db()
        self.assertFalse(plan.is_active)
        self.assertIsNone(plan.current_version_id)

    def test_audit_failure_rolls_back_both_creations(self):
        with patch("operations.services.audit_action", side_effect=RuntimeError("fixture rollback")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.plan_url(), self.plan_data())
        self.assertFalse(SubscriptionPlan.objects.filter(code=self.plan_data()["code"]).exists())
        plan = self.create_plan()
        data = self.version_data(self.review(plan))
        with patch("operations.services.audit_action", side_effect=RuntimeError("fixture rollback")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.version_url(plan), data)
        self.assertFalse(plan.versions.exists())
        self.assertFalse(self.audit("subscription.plan_version.create").exists())


@skipUnless(connection.vendor == "postgresql", "Ce test exerce le verrou PostgreSQL de l’offre.")
class CatalogCreationConcurrencyTests(TransactionTestCase):
    def setUp(self):
        from authorization.constants import PermissionCode
        from authorization.models import AuthorityScope, Permission, Role, RolePermission

        role, _ = Role.objects.get_or_create(code=SystemRoleCode.PLATFORM_ADMIN, is_system=True,
            defaults={"name": "Plateforme", "scope_type": AuthorityScope.PLATFORM})
        permission, _ = Permission.objects.get_or_create(code=PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE,
            defaults={"name": "Gérer le catalogue", "domain": "subscriptions",
                      "scope_type": AuthorityScope.PLATFORM})
        RolePermission.objects.get_or_create(role=role, permission=permission)
        self.operator = get_user_model().objects.create_user(username="catalog-creation-race")
        grant_platform_role(profile=self.operator, role=role)
        self.plan = SubscriptionPlan.objects.create(code="f05.catalog.race", plan_type="addon", subject_type="profile")

    def test_same_version_review_allocates_only_one_draft_and_audit(self):
        from subscriptions.catalog_creation import catalog_version_creation_review, create_catalog_draft
        revision = catalog_version_creation_review(actor=self.operator, plan=self.plan)["revision"]
        barrier = Barrier(2)

        def create():
            close_old_connections()
            try:
                actor = get_user_model().objects.get(pk=self.operator.pk)
                barrier.wait(timeout=10)
                try:
                    values = SubscriptionCatalogCreationTests.version_data(revision)
                    reason = values.pop("reason")
                    expected = values.pop("expected_revision")
                    create_catalog_draft(actor=actor, plan_id=self.plan.pk, values=values,
                        reason=reason, expected_revision=expected)
                    return "prepared"
                except ValidationError as exc:
                    if "Le dossier de l’offre a changé" not in str(exc):
                        raise
                    return "stale"
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [f.result(timeout=20) for f in [pool.submit(create), pool.submit(create)]]
        self.assertCountEqual(results, ["prepared", "stale"])
        self.assertEqual(self.plan.versions.count(), 1)
        version = self.plan.versions.get()
        self.assertEqual(version.status, PlanVersionStatus.DRAFT)
        self.assertEqual(OperationsAuditLog.objects.filter(action="subscription.plan_version.create",
            target_id=str(version.pk)).count(), 1)
        self.plan.refresh_from_db()
        self.assertIsNone(self.plan.current_version_id)
