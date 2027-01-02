"""F05 operator edits must be reviewed, auditable, and confined to drafts."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from payments.models import PaymentObligation
from subscriptions.billing_models import PlanVersionBillingTerms
from subscriptions.contracts import PlanVersionStatus
from subscriptions.models import PlanVersion, SubscriptionPlan
from subscriptions.services import publish_plan_version, save_plan_version_billing_terms


class SubscriptionDraftEditTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="draft-edit-fixture")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.plan = SubscriptionPlan.objects.create(code="f05.draft.edit", plan_type="addon", subject_type="profile")
        self.source = PlanVersion.objects.create(plan=self.plan, version=1, name="Offre historique")
        save_plan_version_billing_terms(self.source, amount=Decimal("17.00"), currency="USD",
            billing_period_unit="month", billing_period_count=1, payment_due_days=0, grace_period_days=1)
        publish_plan_version(self.source)
        self.draft = PlanVersion.objects.create(plan=self.plan, version=2, name="Offre en préparation")
        self.url = reverse("operations:subscription-version-edit", args=[self.draft.pk])
        self.client.force_login(self.operator)

    def revision(self):
        return self.client.get(reverse("operations:subscription-version", args=[self.draft.pk])).context["publication_revision"]

    def billing(self, revision=None, amount="3.00", currency="usd"):
        return {"section": "billing", "amount": amount, "currency": currency,
                "billing_period_unit": "month", "billing_period_count": 1,
                "payment_due_days": 0, "grace_period_days": 3,
                "coverage_enabled": "no", "coverage_pricing_mode": "flat", "coverage_max_quantity": 1,
                "reason": "Préparation tarifaire", "expected_revision": revision or self.revision()}

    def metadata(self, revision=None, name="Offre revue"):
        return {"name": name, "short_description": "Présentation affinée", "description": "",
                "catalog_visibility": "public", "acquisition_mode": "self_service",
                "display_order": 2, "change_summary": "", "reason": "Préparation présentation",
                "expected_revision": revision or self.revision()}

    def audit(self, action):
        return OperationsAuditLog.objects.filter(action=action, target_id=str(self.draft.pk), actor=self.operator)

    def test_billing_review_and_no_op_are_audited_only_when_changed(self):
        before = PaymentObligation.objects.count()
        revision = self.revision()
        data = self.billing(revision)
        self.client.post(self.url, {**data, "expected_revision": ""})
        self.assertFalse(PlanVersionBillingTerms.objects.filter(plan_version=self.draft).exists())
        self.client.post(self.url, {**data, "amount": "NaN"})
        self.assertFalse(PlanVersionBillingTerms.objects.filter(plan_version=self.draft).exists())
        self.client.post(self.url, data)
        terms = PlanVersionBillingTerms.objects.get(plan_version=self.draft)
        self.assertEqual(terms.amount, Decimal("3.00"))
        self.assertEqual(terms.currency, "USD")
        log = self.audit("subscription.plan_version.billing_terms_edited").get()
        self.assertIsNone(log.before["billing_terms"])
        self.assertEqual(log.after["billing_terms"]["amount"], "3.00")
        self.client.post(self.url, self.billing(revision, amount="20"))
        terms.refresh_from_db()
        self.assertEqual(terms.amount, Decimal("3.00"))
        updated = terms.updated_at
        self.client.post(self.url, self.billing())
        terms.refresh_from_db()
        self.assertEqual(terms.updated_at, updated)
        self.assertEqual(self.audit("subscription.plan_version.billing_terms_edited").count(), 1)
        self.client.post(self.url, self.billing(amount="4.00"))
        log = self.audit("subscription.plan_version.billing_terms_edited").latest("created_at")
        self.assertEqual(log.before["billing_terms"]["id"], str(terms.pk))
        self.assertEqual(log.after["billing_terms"]["id"], str(terms.pk))
        self.assertEqual(log.before["billing_terms"]["amount"], "3.00")
        self.assertEqual(log.after["billing_terms"]["amount"], "4.00")
        self.source.refresh_from_db()
        self.assertEqual(self.source.billing_terms.amount, Decimal("17.00"))
        self.assertEqual(PaymentObligation.objects.count(), before)
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.current_version_id, self.source.pk)

    def test_funded_terms_use_reviewed_owner_on_legacy_route_and_preserve_revision(self):
        legacy = reverse("operations:subscription-version-billing", args=[self.draft.pk])
        before = PaymentObligation.objects.count()
        revision = self.revision()
        payload = {**self.billing(revision), "coverage_enabled": "yes",
                   "coverage_pricing_mode": "per_seat", "coverage_max_quantity": 4}
        payload.pop("section")
        self.client.post(legacy, {**payload, "expected_revision": ""})
        self.assertFalse(PlanVersionBillingTerms.objects.filter(plan_version=self.draft).exists())
        self.client.post(legacy, payload)
        terms = PlanVersionBillingTerms.objects.get(plan_version=self.draft)
        self.assertEqual((terms.coverage_enabled, terms.coverage_pricing_mode,
                          terms.coverage_max_quantity), (True, "per_seat", 4))
        entry = self.audit("subscription.plan_version.billing_terms_edited").get()
        self.assertEqual(entry.after["billing_terms"]["coverage_max_quantity"], 4)
        self.client.post(legacy, {**payload, "coverage_max_quantity": 8})
        terms.refresh_from_db()
        self.assertEqual(terms.coverage_max_quantity, 4)
        self.assertEqual(PaymentObligation.objects.count(), before)
        self.source.refresh_from_db()
        self.assertFalse(self.source.billing_terms.coverage_enabled)
        self.assertEqual(self.source.billing_terms.coverage_max_quantity, 1)

    def test_replacement_copies_all_funded_terms_without_new_obligation(self):
        from subscriptions.services import catalog_revision, prepare_plan_replacement
        plan = SubscriptionPlan.objects.create(
            code="f05.funded.copy", plan_type="addon", subject_type="profile",
        )
        source = PlanVersion.objects.create(plan=plan, version=1, name="Offre financée")
        save_plan_version_billing_terms(source, amount=Decimal("5.00"), currency="USD",
            billing_period_unit="month", billing_period_count=1, payment_due_days=2,
            grace_period_days=3, coverage_enabled=True, coverage_pricing_mode="per_seat",
            coverage_max_quantity=6)
        publish_plan_version(source)
        source.refresh_from_db()
        before = PaymentObligation.objects.count()
        draft = prepare_plan_replacement(source, actor=self.operator,
                                         expected_revision=catalog_revision(source))
        for field in ("coverage_enabled", "coverage_pricing_mode", "coverage_max_quantity",
                      "amount", "currency", "billing_period_unit", "billing_period_count",
                      "payment_due_days", "grace_period_days"):
            self.assertEqual(getattr(draft.billing_terms, field), getattr(source.billing_terms, field))
        self.assertEqual(draft.status, PlanVersionStatus.DRAFT)
        plan.refresh_from_db()
        self.assertEqual(plan.current_version_id, source.pk)
        self.assertEqual(PaymentObligation.objects.count(), before)

    def test_metadata_stale_and_extra_fields_do_not_change_draft(self):
        revision = self.revision()
        data = self.metadata(revision)
        self.client.post(self.url, {**data, "reason": ""})
        self.client.post(self.url, {**data, "status": "published"})
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.name, "Offre en préparation")
        self.client.post(self.url, data)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.name, "Offre revue")
        self.assertEqual(self.draft.status, PlanVersionStatus.DRAFT)
        log = self.audit("subscription.plan_version.metadata_edited").get()
        self.assertEqual(log.before["name"], "Offre en préparation")
        self.assertEqual(log.after["name"], "Offre revue")
        updated = self.draft.updated_at
        self.client.post(self.url, self.metadata())
        self.client.post(self.url, self.metadata(revision, name="Ancienne vue écrasante"))
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.name, "Offre revue")
        self.assertEqual(self.draft.updated_at, updated)
        self.assertEqual(self.audit("subscription.plan_version.metadata_edited").count(), 1)

    def test_cross_section_review_and_owner_permissions(self):
        revision = self.revision()
        self.client.post(self.url, self.billing(revision))
        self.client.post(self.url, self.metadata(revision))
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.name, "Offre en préparation")
        data = self.metadata()
        bad = self.client.post(reverse("operations:subscription-version-edit", args=[self.source.pk]), data)
        self.assertEqual(bad.status_code, 404)
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.post(self.url, data).status_code, 403)
        self.assertFalse(self.audit("subscription.plan_version.metadata_edited").exists())

    def test_audit_failure_rolls_back_metadata_and_billing(self):
        data = self.metadata()
        billing = self.billing()
        with patch("operations.services.audit_action", side_effect=RuntimeError("fixture rollback")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.url, data)
            with self.assertRaises(RuntimeError):
                self.client.post(self.url, billing)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.name, "Offre en préparation")
        self.assertFalse(PlanVersionBillingTerms.objects.filter(plan_version=self.draft).exists())


@skipUnless(connection.vendor == "postgresql", "Ce test exerce le verrou PostgreSQL de la version.")
class SubscriptionDraftEditConcurrencyTests(TransactionTestCase):
    def test_metadata_and_billing_cannot_commit_against_the_same_review(self):
        from authorization.constants import PermissionCode
        from authorization.models import AuthorityScope, Permission, Role, RolePermission
        from subscriptions.catalog_draft_edit import edit_catalog_draft_metadata, edit_catalog_draft_billing
        from subscriptions.services import catalog_revision

        role, _ = Role.objects.get_or_create(code=SystemRoleCode.PLATFORM_ADMIN, is_system=True,
            defaults={"name": "Plateforme", "scope_type": AuthorityScope.PLATFORM})
        permission, _ = Permission.objects.get_or_create(code=PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE,
            defaults={"name": "Gérer le catalogue", "domain": "subscriptions",
                      "scope_type": AuthorityScope.PLATFORM})
        RolePermission.objects.get_or_create(role=role, permission=permission)
        actor = get_user_model().objects.create_user(username="draft-edit-concurrency-fixture")
        grant_platform_role(profile=actor, role=role)
        plan = SubscriptionPlan.objects.create(code="f05.draft.race", plan_type="addon", subject_type="profile")
        draft = PlanVersion.objects.create(plan=plan, version=1, name="Offre d'origine")
        revision = catalog_revision(draft)
        barrier = Barrier(2)

        def edit(billing):
            close_old_connections()
            try:
                operator = get_user_model().objects.get(pk=actor.pk)
                barrier.wait(timeout=10)
                try:
                    if billing:
                        edit_catalog_draft_billing(actor=operator, version_id=draft.pk,
                            values={"amount": Decimal("3.00"), "currency": "USD", "billing_period_unit": "month",
                                    "billing_period_count": 1, "payment_due_days": 0, "grace_period_days": 0,
                                    "coverage_enabled": False, "coverage_pricing_mode": "flat", "coverage_max_quantity": 1},
                            expected_revision=revision, reason="Recette concurrence")
                    else:
                        edit_catalog_draft_metadata(actor=operator, version_id=draft.pk,
                            values={"name": "Offre revue", "short_description": "", "description": "",
                                    "catalog_visibility": "public", "acquisition_mode": "self_service",
                                    "display_order": 0, "change_summary": ""},
                            expected_revision=revision, reason="Recette concurrence")
                    return "billing" if billing else "metadata"
                except ValidationError as exc:
                    if "L’offre a changé" not in str(exc):
                        raise
                    return "stale"
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [f.result(timeout=20) for f in [pool.submit(edit, True), pool.submit(edit, False)]]
        self.assertIn("stale", results)
        self.assertTrue("billing" in results or "metadata" in results)
        draft.refresh_from_db()
        self.assertEqual(draft.name, "Offre revue" if "metadata" in results else "Offre d'origine")
        self.assertEqual(PlanVersionBillingTerms.objects.filter(plan_version=draft).exists(), "billing" in results)
        self.assertEqual(OperationsAuditLog.objects.filter(target_id=str(draft.pk),
            action__in=["subscription.plan_version.metadata_edited",
                        "subscription.plan_version.billing_terms_edited"]).count(), 1)
        self.assertEqual(draft.status, PlanVersionStatus.DRAFT)
