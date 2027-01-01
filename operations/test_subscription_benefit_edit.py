"""F05: presentation benefits remain editable only in an offer draft."""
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
from subscriptions.models import FeatureDefinition, PlanBenefit, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.product_read import build_subscription_product_view
from subscriptions.runtime_models import Subscription
from subscriptions.services import catalog_revision, edit_draft_plan_benefit, publish_plan_version
from subscriptions.transition_services import complete_subscription_transition, request_subscription_transition


class BenefitEditTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="fixture-benefit-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.holder = User.objects.create_user(username="fixture-benefit-holder")
        self.next_holder = User.objects.create_user(username="fixture-benefit-next-holder")
        self.client.force_login(self.operator)
        self.plan = SubscriptionPlan.objects.create(code="fixture.benefit.edit", subject_type="profile", plan_type="addon")
        self.source = PlanVersion.objects.create(plan=self.plan, version=1, name="Offre de recette")
        PlanBenefit.objects.create(plan_version=self.source, title="Avantage premier", position=0)
        PlanBenefit.objects.create(plan_version=self.source, title="Avantage second", position=1)
        PlanEntitlement.objects.create(plan_version=self.source, feature=FeatureDefinition.objects.get(code="activities.create"), value=True)
        self.source = publish_plan_version(self.source)
        self.acquire(self.holder, self.source, "fixture-benefit-old")
        prepare = reverse("operations:subscription-version-prepare", args=[self.source.pk])
        token = self.client.get(prepare).context["expected_revision"]
        self.client.post(prepare, {"confirmed": "yes", "reason": "Recette de remplacement", "expected_revision": token})
        self.draft = self.plan.versions.get(version=2)
        self.first, self.second = list(self.draft.benefits.all())
        self.detail = reverse("operations:subscription-version", args=[self.draft.pk])
        self.action = self.detail + f"benefits/{self.first.pk}/edit/"

    @staticmethod
    def acquire(holder, version, key):
        sub = Subscription.objects.get(profile=holder)
        transition = request_subscription_transition(subscription=sub, kind="addon_add",
            target_plan_version=version, requested_by=holder, idempotency_key=key)
        complete_subscription_transition(transition=transition)

    @staticmethod
    def product(holder):
        return build_subscription_product_view(Subscription.objects.get(profile=holder), can_manage=True)

    def payload(self, **overrides):
        page = self.client.get(self.action)
        self.assertEqual(page.status_code, 200)
        return {"title": "Avantage révisé", "description": "Présentation de recette",
            "icon": "", "position": "1", "is_highlighted": "on", "reason": "Correction de présentation",
            "expected_revision": page.context["expected_revision"], **overrides}

    def test_edit_swap_preserves_ids_and_historical_catalogue_then_publishes(self):
        self.assertContains(self.client.get(self.detail), self.action)
        before = self.payload()
        self.assertRedirects(self.client.post(self.action, before), self.detail)
        self.first.refresh_from_db()
        self.second.refresh_from_db()
        self.assertEqual((self.first.position, self.second.position), (1, 0))
        self.assertEqual([row.pk for row in self.draft.benefits.all()], [self.second.pk,self.first.pk])
        self.assertEqual(self.first.title, "Avantage révisé")
        self.assertEqual(list(self.source.benefits.values_list("title",flat=True)), ["Avantage premier","Avantage second"])
        old_catalog = next(row for row in self.product(self.next_holder).catalog if row["name"]==self.source.name)
        self.assertEqual(old_catalog["plan_version_id"],str(self.source.pk))
        self.assertEqual([x["title"] for x in old_catalog["benefits"]], ["Avantage premier","Avantage second"])
        self.assertEqual(self.draft.entitlements.get().value, True)
        self.assertEqual(self.client.post(self.action, before).status_code,409)
        audit = OperationsAuditLog.objects.get(action="subscription.benefit.edited", target_id=str(self.first.pk))
        self.assertEqual(audit.after["benefit"]["position"], 1)
        self.assertEqual(audit.after["swapped"]["id"], str(self.second.pk))
        page = self.client.get(self.detail)
        preview = page.context["offer_preview"]
        self.assertEqual([x["title"] for x in preview["benefits"]], ["Avantage second","Avantage révisé"])
        self.client.post(reverse("operations:subscription-version-publish", args=[self.draft.pk]), {
            "confirmed":"yes","reason":"Publication de recette","expected_revision":page.context["publication_revision"]})
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, "published")
        actual=next(row for row in self.product(self.next_holder).catalog if row["plan_version_id"]==str(self.draft.pk))
        self.assertEqual(actual["benefits"],preview["benefits"])
        old=next(row for row in self.product(self.holder).active_addons if row["plan_version_id"]==str(self.source.pk))
        self.assertEqual([x["title"] for x in old["benefits"]],["Avantage premier","Avantage second"])
        self.assertEqual(self.client.get(self.action).status_code,404)

    def test_invalid_stale_and_noop_and_revocation(self):
        no_change=self.payload(title=self.first.title,description="",position=0,is_highlighted="")
        stamp=self.first.updated_at
        self.assertRedirects(self.client.post(self.action,no_change),self.detail)
        self.first.refresh_from_db()
        self.assertEqual(self.first.updated_at,stamp)
        self.assertEqual(self.client.post(self.action,{**no_change,"position":"-1"}).status_code,400)
        self.assertEqual(self.client.post(self.action,{**no_change,"title":""}).status_code,400)
        stale=self.payload()
        self.second.title="Autre correction de recette"
        self.second.save()
        self.assertEqual(self.client.post(self.action,stale).status_code,409)
        fresh=self.payload()
        revoke_mandate(mandate=self.mandate,actor=self.operator)
        self.assertEqual(self.client.post(self.action,fresh).status_code,403)
        self.first.refresh_from_db()
        self.assertEqual(self.first.position,0)
        self.assertFalse(OperationsAuditLog.objects.filter(action="subscription.benefit.edited").exists())

    def test_free_position_move_and_untouched_third_benefit(self):
        third=PlanBenefit.objects.create(plan_version=self.draft,title="Avantage tiers",position=4)
        stamp=third.updated_at
        self.assertRedirects(self.client.post(self.action,self.payload(position=3)),self.detail)
        self.assertEqual(list(self.draft.benefits.values_list("pk","position")),[
            (self.second.pk,1),(self.first.pk,3),(third.pk,4),
        ])
        third.refresh_from_db()
        self.assertEqual(third.updated_at,stamp)
        audit=OperationsAuditLog.objects.get(action="subscription.benefit.edited",target_id=str(self.first.pk))
        self.assertNotIn("swapped",audit.after)

    def test_swap_and_audit_are_atomic(self):
        payload=self.payload()
        with patch("operations.subscription_views.audit_action",side_effect=RuntimeError("fixture audit failure")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.action,payload)
        self.first.refresh_from_db()
        self.second.refresh_from_db()
        self.assertEqual((self.first.position,self.second.position),(0,1))
        self.assertEqual(self.first.title,"Avantage premier")




@skipUnless(connection.vendor == "postgresql", "Benefit position concurrency requires PostgreSQL")
class BenefitEditConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def test_two_reviewed_edits_serialize_and_keep_unique_positions(self):
        actor = get_user_model().objects.create_user(username="fixture-benefit-concurrent")
        from authorization.constants import PermissionCode
        from test_support.platform_authority import grant_test_platform_permissions

        grant_test_platform_permissions(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE)
        plan = SubscriptionPlan.objects.create(code="fixture.concurrent.benefit", subject_type="profile", plan_type="addon")
        version = PlanVersion.objects.create(plan=plan, version=1, name="Recette concurrente")
        first = PlanBenefit.objects.create(plan_version=version, title="Premier", position=0)
        second = PlanBenefit.objects.create(plan_version=version, title="Second", position=1)
        token = catalog_revision(version)
        barrier, lock = Barrier(2), Lock()
        results = []

        def edit(title):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                edit_draft_plan_benefit(version.pk, first.pk, actor=actor, expected_revision=token,
                    changes={"title":title,"description":"","icon":"","position":1,"is_highlighted":False})
                result = "ok"
            except ValidationError:
                result = "stale"
            except Exception as exc:
                result = repr(exc)
            finally:
                connections.close_all()
            with lock:
                results.append(result)

        threads = [Thread(target=edit,args=(title,)) for title in ("Correction A","Correction B")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertCountEqual(results, ["ok","stale"])
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((first.position,second.position),(1,0))
        self.assertIn(first.title, ("Correction A","Correction B"))
        self.assertEqual(version.benefits.count(),2)
