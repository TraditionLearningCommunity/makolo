"""F05: removing reviewed draft components preserves published versions."""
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
from subscriptions.eligibility_models import EntitlementRequirement, PlanRequirement
from subscriptions.models import FeatureDefinition, PlanBenefit, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.catalog_removal import remove_draft_catalog_content
from subscriptions.services import catalog_revision, publish_plan_version


class DraftContentRemovalTests(TestCase):
    def setUp(self):
        User=get_user_model()
        self.operator=User.objects.create_user(username="draft-content-remover")
        self.mandate=grant_platform_role(profile=self.operator,role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.plan=SubscriptionPlan.objects.create(code="fixture.draft.removal",subject_type="space",plan_type="addon")
        self.source=PlanVersion.objects.create(plan=self.plan,version=1,name="Offre historique")
        self.populate(self.source)
        self.source=publish_plan_version(self.source)
        self.draft=PlanVersion.objects.create(plan=self.plan,version=2,name="Brouillon de recette")
        self.benefit,self.entry,self.condition,self.plan_condition=self.populate(self.draft)
        self.detail=reverse("operations:subscription-version",args=[self.draft.pk])
        self.urls=[
            reverse("operations:subscription-benefit-delete",args=[self.draft.pk,self.benefit.pk]),
            reverse("operations:subscription-entitlement-delete",args=[self.draft.pk,self.entry.pk]),
            reverse("operations:subscription-entitlement-requirement-delete",args=[self.draft.pk,self.entry.pk,self.condition.pk]),
            reverse("operations:subscription-requirement-delete",args=[self.draft.pk,self.plan_condition.pk]),
        ]

    def populate(self, version):
        benefit=PlanBenefit.objects.create(plan_version=version,title="Avantage synthétique",position=0)
        entry=PlanEntitlement.objects.create(plan_version=version,feature=FeatureDefinition.objects.get(code="team.members"),value=12)
        condition=EntitlementRequirement.objects.create(plan_entitlement=entry,key="fixture.minimum",title="Condition de disponibilité",
            mode="automatic",evaluator_key="space.member_count",config={"operator":">=","value":100})
        plan_condition=PlanRequirement.objects.create(plan_version=version,key="fixture.acquisition",title="Condition du plan",
            phase="acquisition",mode="automatic",evaluator_key="space.account_age_days",config={"operator":">=","value":0},failure_policy="deny")
        return benefit,entry,condition,plan_condition

    def payload(self, url):
        page=self.client.get(url)
        self.assertEqual(page.status_code,200)
        self.assertIn("no-store",page["Cache-Control"])
        return {"expected_revision":page.context["expected_revision"],"reason":"Correction synthétique","confirmed":"yes"}

    def test_all_removals_reviewed_and_audited_without_touching_published_source(self):
        self.source.refresh_from_db()
        before=catalog_revision(self.source)
        for i,obj in ((0,self.benefit),(2,self.condition),(3,self.plan_condition),(1,self.entry)):
            url=self.urls[i]
            self.assertContains(self.client.get(self.detail),url)
            payload=self.payload(url)
            self.assertRedirects(self.client.post(url,payload),self.detail)
            self.assertFalse(type(obj).objects.filter(pk=obj.pk).exists())
            self.assertEqual(self.client.post(url,payload).status_code,404)
            self.assertEqual(OperationsAuditLog.objects.filter(target_id=str(obj.pk),action__endswith=".removed").count(),1)
        self.source.refresh_from_db()
        self.draft.refresh_from_db()
        self.assertEqual(catalog_revision(self.source),before)
        self.assertEqual(self.source.entitlements.count(),1)
        self.assertEqual(self.source.entitlements.get().requirements.count(),1)
        self.assertEqual(self.draft.status,"draft")
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.current_version_id,self.source.pk)

    def test_entitlement_review_discloses_cascade_and_stale_never_removes(self):
        page=self.client.get(self.urls[1])
        self.assertContains(page,"1 condition")
        old=self.payload(self.urls[1])
        self.condition.title="Condition modifiée après revue"
        self.condition.save()
        conflict=self.client.post(self.urls[1],old)
        self.assertEqual(conflict.status_code,409)
        self.assertTrue(PlanEntitlement.objects.filter(pk=self.entry.pk).exists())
        self.assertTrue(EntitlementRequirement.objects.filter(pk=self.condition.pk).exists())
        fresh=self.payload(self.urls[1])
        self.assertEqual(self.client.post(self.urls[1],{**fresh,"confirmed":""}).status_code,400)
        self.assertFalse(OperationsAuditLog.objects.filter(action__endswith=".removed").exists())
        self.assertRedirects(self.client.post(self.urls[1],fresh),self.detail)
        self.assertFalse(EntitlementRequirement.objects.filter(pk=self.condition.pk).exists())
        audit=OperationsAuditLog.objects.get(target_id=str(self.entry.pk),action="subscription.entitlement.removed")
        self.assertEqual(audit.before["condition_ids"],[str(self.condition.pk)])
        self.assertTrue(PlanRequirement.objects.filter(pk=self.plan_condition.pk).exists())

    def test_no_removal_for_wrong_parent_historical_or_revoked_authority(self):
        historical=reverse("operations:subscription-benefit-delete",args=[self.source.pk,self.source.benefits.get().pk])
        wrong=reverse("operations:subscription-benefit-delete",args=[self.draft.pk,self.source.benefits.get().pk])
        for url in (historical,wrong):
            self.assertEqual(self.client.get(url).status_code,404)
            self.assertEqual(self.client.post(url,{"reason":"Fixture","confirmed":"yes","expected_revision":"stale"}).status_code,404)
        payload=self.payload(self.urls[0])
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.urls[0],payload).status_code,403)
        self.assertTrue(PlanBenefit.objects.filter(pk=self.benefit.pk).exists())
        self.assertFalse(OperationsAuditLog.objects.filter(action__endswith=".removed").exists())


    def test_condition_removal_never_changes_right_until_distinct_publication_and_acquisition(self):
        holder=get_user_model().objects.create_user(username="fixture-removal-space-holder")
        old_space=Organization.objects.create(name="Old synthetic removal Space",created_by=holder)
        new_space=Organization.objects.create(name="New synthetic removal Space",created_by=holder)
        def acquire(space,version,key):
            sub=Subscription.objects.get(space=space)
            transition=request_subscription_transition(subscription=sub,kind="addon_add",target_plan_version=version,
                requested_by=holder,idempotency_key=key)
            complete_subscription_transition(transition=transition)
        acquire(old_space,self.source,"fixture-removal-old")
        self.assertFalse(resolve_entitlement(old_space,"team.members").allowed)
        self.assertRedirects(self.client.post(self.urls[2],self.payload(self.urls[2])),self.detail)
        self.assertFalse(resolve_entitlement(old_space,"team.members").allowed)
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.current_version_id,self.source.pk)
        version_token=self.client.get(self.detail).context["publication_revision"]
        self.client.post(reverse("operations:subscription-version-publish",args=[self.draft.pk]),{
            "confirmed":"yes","reason":"Publication synthétique distincte","expected_revision":version_token})
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status,"published")
        acquire(new_space,self.draft,"fixture-removal-new")
        result=resolve_entitlement(new_space,"team.members")
        self.assertTrue(result.allowed)
        self.assertEqual(result.effective_value,12)
        self.assertFalse(resolve_entitlement(old_space,"team.members").allowed)
        self.assertEqual(self.source.entitlements.get().requirements.get().config["value"],100)

    def test_removal_and_audit_failure_are_atomic(self):
        payload=self.payload(self.urls[1])
        with patch("subscriptions.catalog_removal.audit_action",side_effect=RuntimeError("Synthetic audit failure")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.urls[1],payload)
        self.assertTrue(PlanEntitlement.objects.filter(pk=self.entry.pk).exists())
        self.assertTrue(EntitlementRequirement.objects.filter(pk=self.condition.pk).exists())
        self.assertFalse(OperationsAuditLog.objects.filter(action__endswith=".removed").exists())


@skipUnless(connection.vendor=="postgresql","Reviewed draft removal locks require PostgreSQL")
class DraftContentRemovalConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def test_two_removals_on_same_revision_have_one_winner(self):
        actor=get_user_model().objects.create_user(username="draft-removal-concurrent")
        from authorization.constants import PermissionCode
        from test_support.platform_authority import grant_test_platform_permissions

        grant_test_platform_permissions(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE)
        plan=SubscriptionPlan.objects.create(code="fixture.concurrent.removal",subject_type="profile",plan_type="addon")
        version=PlanVersion.objects.create(plan=plan,version=1,name="Synthetic concurrent draft")
        first=PlanBenefit.objects.create(plan_version=version,title="First",position=0)
        second=PlanBenefit.objects.create(plan_version=version,title="Second",position=1)
        token=catalog_revision(version)
        barrier,lock=Barrier(2),Lock()
        results=[]

        def remove(target):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                remove_draft_catalog_content(actor=actor,version_id=version.pk,kind="benefit",object_id=target,
                    expected_revision=token,reason="Synthetic reviewed removal",confirmed=True)
                result="ok"
            except ValidationError:
                result="stale"
            except Exception as exc:
                result=repr(exc)
            finally:
                connections.close_all()
            with lock:
                results.append(result)

        threads=[Thread(target=remove,args=(target,)) for target in (first.pk,second.pk)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=20)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertCountEqual(results,["ok","stale"])
        self.assertEqual(version.benefits.count(),1)
        self.assertEqual(OperationsAuditLog.objects.filter(action="subscription.benefit.removed").count(),1)
