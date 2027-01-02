"""F06 review inputs and owner decision refer to the exact reviewed condition."""
from datetime import timedelta
from threading import Event, Thread
from unittest import skipUnless
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from requirements.contracts import RequirementAssessmentState
from subscriptions.eligibility_models import PlanRequirement
from subscriptions.models import PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import Subscription
from subscriptions.services import publish_plan_version
from subscriptions.review_services import platform_review_revision, review_subscription_requirement
from subscriptions.transition_models import SubscriptionTransition
from subscriptions.transition_services import request_subscription_transition, record_transition_requirement_decision


class ReviewContinuityTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="review-continuity-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.holder = User.objects.create_user(username="review-continuity-holder")
        self.subscription = Subscription.objects.get(profile=self.holder)
        plan = SubscriptionPlan.objects.create(code="fixture.review.continuity", subject_type="profile", plan_type="addon")
        version = PlanVersion.objects.create(plan=plan, version=1, name="Review synthetic offer")
        for i in range(2):
            PlanRequirement.objects.create(plan_version=version, key=f"fixture.review.{i}", title=f"Required review {i}",
                mode="review", phase="acquisition", failure_policy="block", position=i)
        publish_plan_version(version)
        self.transition = request_subscription_transition(subscription=self.subscription, kind="addon_add",
            target_plan_version=version, requested_by=self.holder, idempotency_key="review-continuity")
        self.first, self.second = list(self.transition.assessments.order_by("plan_requirement__position"))
        self.client.force_login(self.operator)
        self.queue = reverse("operations:subscription-reviews")
        self.detail = reverse("operations:subscription-detail", args=[self.subscription.pk])
        self.hub = reverse("platform_web:subscriptions")

    def action(self, assessment):
        return reverse("operations:subscription-review-decide", args=[assessment.pk])

    def focus(self, assessment):
        return f"{self.queue}?assessment={assessment.pk}"

    def reviewed_payload(self, assessment):
        page = self.client.get(self.focus(assessment))
        self.assertEqual(page.status_code,200)
        self.assertEqual([a.pk for a in page.context["page_obj"]], [assessment.pk])
        return {"state": "satisfied", "reason_code": "synthetic.review", "note": "Synthetic decision",
                "confirmed": "yes", "expected_revision": page.context["page_obj"][0].review_revision}

    def test_exact_queue_focus_and_unique_form_label_targets(self):
        for url in (self.queue, self.detail):
            response = self.client.get(url)
            for assessment in (self.first, self.second):
                token = f"review_{assessment.pk}_state"
                self.assertContains(response, f'id="{token}"', count=1)
                self.assertContains(response, f'for="{token}"', count=1)
                self.assertContains(response, self.action(assessment))
        hub = self.client.get(self.hub)
        self.assertContains(hub,self.focus(self.second))
        focused = self.client.get(self.focus(self.second))
        self.assertNotContains(focused, self.first.plan_requirement.title)
        self.assertContains(focused,self.second.plan_requirement.title)
        self.assertEqual(self.client.get(self.queue, {"assessment":"invalid"}).status_code,404)
        data = self.reviewed_payload(self.second)
        self.assertRedirects(self.client.post(self.action(self.first),data), self.focus(self.first))
        self.first.refresh_from_db()
        self.assertEqual(self.first.state, RequirementAssessmentState.PENDING)
        self.client.post(self.action(self.second),{**data,"confirmed":""})
        self.second.refresh_from_db()
        self.assertEqual(self.second.state, RequirementAssessmentState.PENDING)
        self.assertRedirects(self.client.post(self.action(self.second),data),self.detail)
        self.second.refresh_from_db()
        self.transition.refresh_from_db()
        self.assertEqual(self.second.state, RequirementAssessmentState.SATISFIED)
        self.assertEqual(self.second.events.filter(state="satisfied").count(),1)
        self.assertEqual(self.transition.status,"in_progress")
        self.assertEqual(self.client.get(self.focus(self.second)).status_code,404)

    def test_revision_preserves_full_timestamp_precision(self):
        token = platform_review_revision(actor=self.operator,assessment=self.first)
        self.first.updated_at += timedelta(microseconds=1)
        self.assertNotEqual(platform_review_revision(actor=self.operator,assessment=self.first), token)

    def test_pending_owner_change_rejects_old_revision_and_review_only_stays_in_queue(self):
        data = self.reviewed_payload(self.first)
        record_transition_requirement_decision(assessment=self.first, state="pending", actor=self.operator,
            reason_code="synthetic.updated", note="changed pending information")
        self.assertRedirects(self.client.post(self.action(self.first),data), self.focus(self.first))
        self.first.refresh_from_db()
        self.assertEqual(self.first.state, RequirementAssessmentState.PENDING)
        self.assertFalse(self.first.events.filter(state="satisfied").exists())
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE).delete()
        page = self.client.get(self.focus(self.first))
        self.assertNotContains(page,self.detail)
        self.assertEqual(self.client.get(self.detail).status_code,403)
        fresh = self.reviewed_payload(self.first)
        self.assertRedirects(self.client.post(self.action(self.first),fresh),self.queue)
        self.assertRedirects(self.client.post(self.action(self.first),fresh),self.queue)
        self.first.refresh_from_db()
        self.assertEqual(self.first.events.filter(state="satisfied").count(),1)
        pending = self.reviewed_payload(self.second)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.action(self.second),pending).status_code,403)
        self.second.refresh_from_db()
        self.assertEqual(self.second.state,RequirementAssessmentState.PENDING)


@skipUnless(connection.vendor == "postgresql", "Pending review revalidation requires PostgreSQL locks")
class ReviewContinuityConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def test_pending_change_committed_under_owner_lock_invalidates_review(self):
        User = get_user_model()
        operator = User.objects.create_user(username="review-continuity-race")
        holder = User.objects.create_user(username="review-continuity-race-holder")
        from authorization.constants import PermissionCode
        from test_support.platform_authority import grant_test_platform_permissions

        grant_test_platform_permissions(operator, PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE)
        subscription = Subscription.objects.get(profile=holder)
        plan = SubscriptionPlan.objects.create(code="fixture.review.continuity.race", subject_type="profile", plan_type="addon")
        version = PlanVersion.objects.create(plan=plan,version=1,name="Synthetic review race")
        PlanRequirement.objects.create(plan_version=version,key="fixture.pending",title="Pending review",
            mode="review",phase="acquisition",failure_policy="block")
        publish_plan_version(version)
        tr = request_subscription_transition(subscription=subscription,kind="addon_add",target_plan_version=version,
            requested_by=holder,idempotency_key="review-continuity-race")
        assessment = tr.assessments.get()
        token = platform_review_revision(actor=operator,assessment=assessment)
        started = Event()
        results = []

        def review():
            close_old_connections()
            try:
                started.set()
                review_subscription_requirement(actor=operator,assessment_id=assessment.pk,state="satisfied",
                    reason_code="synthetic.review",expected_revision=token)
                results.append("accepted")
            except ValidationError:
                results.append("stale")
            except Exception as exc:
                results.append(repr(exc))
            finally:
                connections.close_all()

        with transaction.atomic():
            SubscriptionTransition.objects.select_for_update().get(pk=tr.pk)
            worker = Thread(target=review)
            worker.start()
            self.assertTrue(started.wait(10))
            record_transition_requirement_decision(assessment=assessment,state="pending",actor=operator,
                reason_code="synthetic.changed",note="owner update")
        worker.join(20)
        self.assertFalse(worker.is_alive())
        self.assertEqual(results,["stale"])
        assessment.refresh_from_db()
        self.assertEqual(assessment.state,RequirementAssessmentState.PENDING)
        self.assertFalse(assessment.events.filter(state="satisfied").exists())
