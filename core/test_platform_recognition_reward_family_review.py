"""F16: reviewed family selection, not a declaration of a holder's entitlement."""
from datetime import timedelta
from threading import Barrier, Lock, Thread
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from operations.models import OperationsAuditLog
from recognition.governance_services import change_recognition_definition_availability, reward_family_availability_review
from recognition.models import RewardDefinition, RecognitionLedgerEntry, RecognitionRedemption
from recognition.selectors import active_rewards
from recognition.services import get_or_create_account


class RewardFamilyReviewTests(TestCase):
    def setUp(self):
        User=get_user_model()
        self.actor=User.objects.create_user(username="reward-family-review")
        self.mandate=grant_platform_role(profile=self.actor,role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.actor)
        self.now=timezone.now()
        self.first=self.reward(1)
        self.second=self.reward(2)
        self.future=self.reward(3,active=False,start=self.now+timedelta(days=1))

    def reward(self,version,active=True,start=None):
        return RewardDefinition.objects.create(code="fixture-family-review",version=version,name=f"Récompense v{version}",
            points_cost=version*2,is_active=active,valid_from=start,fulfillment={"owner_domain":"external"})

    def path(self,reward):
        return reverse("platform_web:recognition-availability",args=["reward",reward.pk])

    def current(self):
        return next((row.pk for row in active_rewards() if row.code==self.first.code),None)

    def payload(self,reward):
        page=self.client.get(self.path(reward))
        self.assertEqual(page.status_code,200)
        review=page.context["reward_family_review"]
        return page,{"confirm":"1","activate":"1" if not reward.is_active else "0",
            "expected_version":page.context["expected_version"],"family_confirmation":review["confirmation"],
            "reason":"Revue de disponibilité synthétique"}

    def test_pause_selects_previous_version_now_without_reward_or_ledger_mutation(self):
        page,payload=self.payload(self.second)
        self.assertContains(page,"Sélection actuelle du catalogue")
        self.assertContains(page,"Sélection prévue après cette décision")
        review=page.context["reward_family_review"]
        self.assertEqual(review["current"].pk,self.second.pk)
        self.assertEqual(review["projected"].pk,self.first.pk)
        self.assertEqual(self.current(),self.second.pk)
        holder=get_user_model().objects.create_user(username="reward-family-holder")
        account=get_or_create_account(profile=holder)
        account.points_balance=40
        account.lifetime_earned=40
        account.save(update_fields=["points_balance","lifetime_earned","updated_at"])
        web=Client()
        web.force_login(holder)
        dashboard=reverse("recognition:dashboard")
        self.assertIn(self.second,web.get(dashboard).context["rewards"])
        self.assertNotIn(self.first,web.get(dashboard).context["rewards"])
        self.assertEqual(self.client.post(self.path(self.second),payload).status_code,302)
        self.second.refresh_from_db()
        self.assertFalse(self.second.is_active)
        self.assertEqual(self.current(),self.first.pk)
        self.assertIn(self.first,web.get(dashboard).context["rewards"])
        self.assertNotIn(self.second,web.get(dashboard).context["rewards"])
        account.refresh_from_db()
        self.assertEqual(account.points_balance,40)
        self.assertFalse(RecognitionRedemption.objects.exists())
        self.assertFalse(RecognitionLedgerEntry.objects.exists())
        self.assertEqual(OperationsAuditLog.objects.filter(action="recognition.reward.pause").count(),1)
        self.assertEqual(self.client.post(self.path(self.second),payload).status_code,409)

    def test_future_activation_not_current_and_stale_family_or_boundary_refused(self):
        page,payload=self.payload(self.future)
        self.assertFalse(page.context["reward_family_review"]["target_in_period"])
        self.assertEqual(page.context["reward_family_review"]["projected"].pk,self.second.pk)
        # Another currently selected version changed since the future reward was reviewed.
        _,pause=self.payload(self.second)
        self.assertEqual(self.client.post(self.path(self.second),pause).status_code,302)
        self.assertEqual(self.client.post(self.path(self.future),payload).status_code,409)
        _,fresh=self.payload(self.future)
        with patch("recognition.governance_services.timezone.now",return_value=self.now+timedelta(days=2)):
            self.assertEqual(self.client.post(self.path(self.future),fresh).status_code,409)
        self.future.refresh_from_db()
        self.assertFalse(self.future.is_active)
        _,reviewed=self.payload(self.future)
        self.assertEqual(self.client.post(self.path(self.future),reviewed).status_code,302)
        self.future.refresh_from_db()
        self.assertTrue(self.future.is_active)
        self.assertEqual(self.current(),self.first.pk)

    def test_missing_family_review_and_specialized_authority(self):
        _,payload=self.payload(self.second)
        missing={k:v for k,v in payload.items() if k!="family_confirmation"}
        self.assertEqual(self.client.post(self.path(self.second),missing).status_code,400)
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_RECOGNITION_ACHIEVEMENTS_MANAGE).delete()
        self.assertEqual(self.client.get(self.path(self.second)).status_code,403)
        self.assertEqual(self.client.post(self.path(self.second),payload).status_code,403)
        self.second.refresh_from_db()
        self.assertTrue(self.second.is_active)
        self.assertFalse(OperationsAuditLog.objects.filter(action="recognition.reward.pause").exists())


@skipUnless(connection.vendor=="postgresql","Reviewed Reward family availability requires PostgreSQL locks")
class RewardFamilyReviewConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def test_two_sibling_reviews_have_one_winner(self):
        actor=get_user_model().objects.create_user(username="reward-family-concurrent")
        from authorization.constants import PermissionCode
        from test_support.platform_authority import grant_test_platform_permissions

        grant_test_platform_permissions(actor, PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE)
        first=RewardDefinition.objects.create(code="fixture-family-lock",version=1,name="First",
            points_cost=2,is_active=True,fulfillment={"owner_domain":"external"})
        second=RewardDefinition.objects.create(code=first.code,version=2,name="Second",
            points_cost=3,is_active=False,fulfillment={"owner_domain":"external"})
        review1=reward_family_availability_review(actor=actor,reward=first,activate=False)
        review2=reward_family_availability_review(actor=actor,reward=second,activate=True)
        barrier,lock=Barrier(2),Lock()
        results=[]

        def change(reward,activate,review):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                change_recognition_definition_availability(actor=actor,kind="reward",definition_id=reward.pk,
                    expected_version=reward.updated_at.isoformat(),activate=activate,reason="Synthetic family review",
                    expected_family_review=review["confirmation"])
                result="ok"
            except ValidationError:
                result="stale"
            except Exception as exc:
                result=repr(exc)
            finally:
                connections.close_all()
            with lock: results.append(result)

        threads=[Thread(target=change,args=(first,False,review1)),Thread(target=change,args=(second,True,review2))]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=20)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertCountEqual(results,["ok","stale"])
        self.assertEqual(OperationsAuditLog.objects.filter(action__in=("recognition.reward.pause","recognition.reward.activate")).count(),1)
