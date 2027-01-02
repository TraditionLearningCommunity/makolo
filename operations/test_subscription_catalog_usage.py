"""F05/F06 exact pinned-offer continuation into the authorized support register."""
from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import Permission, RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from organizations.models import Organization
from subscriptions.contracts import PlanVersionStatus, SubscriptionItemStatus, SubscriptionStatus
from subscriptions.models import PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription
from subscriptions.runtime_services import add_subscription_item, end_subscription_item
from subscriptions.services import publish_plan_version
from subscriptions.transition_services import complete_subscription_transition, request_subscription_transition


class CatalogUsageContinuationTests(TestCase):
    def setUp(self):
        self.User = get_user_model()
        self.operator = self.User.objects.create_user(username="catalog-usage-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.plan = SubscriptionPlan.objects.create(code="fixture.catalog.usage", subject_type="profile", plan_type="addon")
        self.old = self.publish(self.plan, 1)
        self.support = reverse("operations:subscription-support")
        self.detail = reverse("operations:subscription-version", args=[self.old.pk])

    def publish(self, plan, number):
        version = PlanVersion.objects.create(plan=plan, version=number, name=f"Offre {plan.code} v{number}")
        return publish_plan_version(version)

    def holder(self, label):
        profile = self.User.objects.create_user(username=label)
        return Subscription.objects.get(profile=profile)

    def acquire(self, subscription, version, key):
        transition = request_subscription_transition(subscription=subscription, kind="addon_add",
            target_plan_version=version, requested_by=subscription.profile or subscription.space.created_by, idempotency_key=key)
        complete_subscription_transition(transition=transition)
        return subscription.items.get(plan_version=version, status=SubscriptionItemStatus.ACTIVE)

    def test_retired_pinned_version_follows_real_holder_items_without_duplicates(self):
        first = self.holder("catalog-usage-holder-00")
        first_item = self.acquire(first, self.old, "catalog-usage-acquisition")
        end_subscription_item(item=first_item, reason="Fin synthétique")
        self.acquire(first, self.old, "catalog-usage-reacquisition")
        subs = [first]
        for i in range(1, 32):
            subject = self.holder(f"catalog-usage-holder-{i:02d}")
            add_subscription_item(subscription=subject, plan_version=self.old)
            subs.append(subject)
        scheduled = self.holder("catalog-usage-scheduled")
        add_subscription_item(subscription=scheduled, plan_version=self.old,
            status=SubscriptionItemStatus.SCHEDULED, starts_at=timezone.now()+timedelta(days=1))
        ended = self.holder("catalog-usage-ended")
        end_subscription_item(item=add_subscription_item(subscription=ended, plan_version=self.old), reason="Fin synthétique")
        # Synthetic owner state: an active item is not necessarily an effective right.
        subs[1].status = SubscriptionStatus.SUSPENDED
        subs[1].save(update_fields=["status", "updated_at"])
        pending = self.holder("catalog-usage-request-only")
        request_subscription_transition(subscription=pending, kind="addon_add", target_plan_version=self.old,
            requested_by=pending.subject, idempotency_key="pending-only")
        self.assertFalse(pending.items.filter(plan_version=self.old).exists())
        self.current = self.publish(self.plan, 2)
        self.old.refresh_from_db()
        self.assertEqual(self.old.status, PlanVersionStatus.RETIRED)
        other = self.holder("catalog-usage-v2-only")
        self.acquire(other, self.current, "v2-only")
        response = self.client.get(self.detail)
        self.assertContains(response, f"{self.support}?plan_version={self.old.pk}")
        ids = []
        for number, length in ((1, 30), (2, 4)):
            page = self.client.get(self.support, {"plan_version": self.old.pk, "page": number})
            self.assertEqual(page.status_code, 200)
            self.assertEqual(page.context["page_obj"].paginator.count, 34)
            self.assertEqual(len(page.context["page_obj"]), length)
            self.assertContains(page, self.old.name)
            self.assertContains(page, "Rattachement")
            self.assertContains(page, "ni un droit effectif")
            self.assertNotContains(page, pending.profile.username)
            self.assertNotContains(page, other.profile.username)
            self.assertIn("no-store", page["Cache-Control"])
            ids.extend(row.pk for row in page.context["page_obj"])
            for row in page.context["page_obj"]:
                self.assertTrue(row.version_matches)
                self.assertTrue(all(item.plan_version_id == self.old.pk for item in row.version_matches))
        self.assertCountEqual(ids, [row.pk for row in subs]+[scheduled.pk, ended.pk])
        active = self.client.get(self.support, {"plan_version": self.old.pk, "item_status": "active"})
        self.assertEqual(active.context["page_obj"].paginator.count, 32)
        historical = self.client.get(self.support, {"plan_version": self.old.pk, "item_status": "ended"})
        self.assertCountEqual([row.pk for row in historical.context["page_obj"]], [first.pk, ended.pk])
        self.assertTrue(all(item.status == "ended" for row in historical.context["page_obj"] for item in row.version_matches))
        suspended = self.client.get(self.support, {"plan_version": self.old.pk, "item_status": "active", "status": "suspended"})
        self.assertEqual([row.pk for row in suspended.context["page_obj"]], [subs[1].pk])
        self.assertContains(self.client.get(self.support, {"plan_version": self.old.pk, "item_status": "active", "page": 2}),
                            f"plan_version={self.old.pk}&amp;item_status=active")
        self.assertEqual(first.items.filter(plan_version=self.old).count(), 2)
        self.assertTrue(first.items.filter(plan_version=self.old, status="active").exists())

    def test_space_and_invalid_filter_are_exact_and_do_not_fall_back(self):
        owner = self.User.objects.create_user(username="catalog-usage-space-owner")
        space = Organization.objects.create(name="Espace titulaire de recette", created_by=owner)
        grant_space_role(profile=owner, space=space, role=SystemRoleCode.SPACE_OWNER)
        sub = Subscription.objects.get(space=space)
        space_plan = SubscriptionPlan.objects.create(code="fixture.catalog.space", subject_type="space", plan_type="addon")
        version = self.publish(space_plan, 1)
        self.acquire(sub, version, "space-acquisition")
        response = self.client.get(self.support, {"plan_version": version.pk})
        self.assertEqual([row.pk for row in response.context["page_obj"]], [sub.pk])
        self.assertContains(response, space.name)
        draft = PlanVersion.objects.create(plan=space_plan, version=2, name="Brouillon invisible")
        self.assertNotContains(self.client.get(reverse("operations:subscription-version", args=[draft.pk])),
                               f"{self.support}?plan_version={draft.pk}")
        for filter_data in (
            {"plan_version": "invalid"}, {"plan_version": str(uuid4())},
            {"plan_version": draft.pk}, {"item_status": "active"},
            {"plan_version": version.pk, "item_status": "wrong"},
        ):
            response = self.client.get(self.support, filter_data)
            self.assertTrue(response.context["invalid_version_filter"])
            self.assertEqual(response.context["page_obj"].paginator.count, 0)
            self.assertNotContains(response, space.name)

    def test_catalog_only_and_support_only_cannot_use_cross_dossier_filter(self):
        role = self.mandate.role
        RolePermission.objects.filter(role=role).exclude(permission__code=
            PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_VIEW).delete()
        self.assertEqual(self.client.get(self.detail).status_code, 200)
        self.assertNotContains(self.client.get(self.detail), f"{self.support}?plan_version={self.old.pk}")
        self.assertEqual(self.client.get(self.support, {"plan_version": self.old.pk}).status_code, 403)
        RolePermission.objects.filter(role=role).delete()
        RolePermission.objects.create(role=role, permission=Permission.objects.get(
            code=PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW))
        self.assertEqual(self.client.get(self.support).status_code, 200)
        self.assertEqual(self.client.get(self.support, {"plan_version": self.old.pk}).status_code, 403)
        self.assertEqual(self.client.get(self.detail).status_code, 403)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(self.support, {"plan_version": self.old.pk}).status_code, 403)
