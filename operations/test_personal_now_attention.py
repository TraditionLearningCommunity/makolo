from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from access.models import Access, AccessStatus
from access.services import cancel_access, issue_access
from activities.models import ActivityStatus, OccurrenceStatus
from activities.services import create_activity, create_occurrence
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role
from journeys.models import Journey, JourneyStatus, WorkflowKind

from .checkpoint_models import CheckpointStatus, OccurrenceCheckpoint
from .checkpoint_services import observe_checkpoint
from .participant_occurrence_live import resolve_participant_occurrence_live
from .personal_now_attention import (
    personal_occurrence_attention_queryset, personal_occurrence_attention_situations,
)
from .queue_models import OccurrenceQueue, QueueEligibilityPolicy
from .queue_services import call_next, enter_queue, serve_entry


class PersonalOperationsNowTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="now-operations-owner")
        self.participant = User.objects.create_user(username="now-operations-participant")
        self.other = User.objects.create_user(username="now-operations-other")
        self.now = timezone.now()
        self.activity = create_activity(
            created_by=self.owner, owner_profile=self.owner,
            title="Service sur place", status=ActivityStatus.PUBLISHED,
        )
        grant_activity_role(
            profile=self.owner, activity=self.activity,
            role_code=SystemRoleCode.ACTIVITY_OPERATIONS_MANAGER,
        )
        self.occurrence = self._occurrence()
        self.journey = self._journey(self.occurrence, self.participant)
        self.api = APIClient()

    def _occurrence(self, *, start=None, end=None, status=OccurrenceStatus.SCHEDULED):
        return create_occurrence(
            activity=self.activity, timezone="Africa/Lubumbashi",
            start_at=start or self.now - timedelta(minutes=5),
            end_at=end or self.now + timedelta(hours=2), status=status,
        )

    def _journey(self, occurrence, beneficiary):
        return Journey.objects.create(
            initiated_by=beneficiary, beneficiary=beneficiary,
            activity=self.activity, occurrence=occurrence,
            workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED,
        )

    def _checkpoint(self, occurrence=None):
        return OccurrenceCheckpoint.objects.create(
            occurrence=occurrence or self.occurrence,
            key="accueil", label="Accueil", required=True, status=CheckpointStatus.OPEN,
        )

    def _rows(self, actor=None):
        actor = actor or self.participant
        return personal_occurrence_attention_situations(
            personal_occurrence_attention_queryset(actor, self.now),
            actor, self.now,
        )

    def test_actual_queue_wait_call_and_resolution_follow_owner(self):
        cp = self._checkpoint()
        queue = OccurrenceQueue.objects.create(
            occurrence=self.occurrence, checkpoint=cp,
            key="accueil", label="File accueil",
            eligibility_policy=QueueEligibilityPolicy.JOURNEY_REQUIRED,
        )
        entry = enter_queue(actor=self.owner, queue=queue, profile=self.participant)
        waiting = self._rows()[0]
        self.assertEqual(waiting["dimension"], "waiting")
        self.assertEqual(waiting["why_now"]["reason"], "queue_entry_waiting")
        self.assertEqual(waiting["business_actions"], [])
        call_next(actor=self.owner, queue=queue)
        called = self._rows()[0]
        self.assertEqual(called["id"], waiting["id"])
        self.assertNotEqual(called["key"], waiting["key"])
        self.assertEqual(called["dimension"], "action")
        self.assertEqual(called["why_now"]["reason"], "queue_entry_called")
        owner = resolve_participant_occurrence_live(
            occurrence=self.occurrence, actor=self.participant, observed_at=self.now,
        )
        self.assertEqual(called["why_now"]["reason"], owner["next_action"]["reason"])
        self.api.force_authenticate(self.participant)
        self.assertEqual(self.api.get(called["links"]["detail"]).status_code, 200)
        self.api.force_authenticate(self.other)
        self.assertEqual(self.api.get(called["links"]["detail"]).status_code, 404)
        entry.refresh_from_db()
        serve_entry(actor=self.owner, entry=entry)
        observe_checkpoint(actor=self.owner, checkpoint=cp, profile=self.participant)
        self.assertEqual(self._rows(), [])

    def test_checkpoint_is_not_implicit_operator_or_other_persons_attention(self):
        self._checkpoint()
        self.assertEqual(self._rows()[0]["why_now"]["reason"], "next_required_checkpoint")
        self.assertEqual(self._rows(self.owner), [])
        self.assertEqual(self._rows(self.other), [])
        self.assertEqual(personal_occurrence_attention_situations(
            [self.occurrence], self.other, self.now,
        ), [])

    def test_quiet_and_future_or_draft_checkpoints_are_not_admitted(self):
        self.assertEqual(self._rows(), [])
        for occurrence in (
            self._occurrence(start=self.now + timedelta(days=3), end=self.now + timedelta(days=3, hours=1)),
            self._occurrence(status=OccurrenceStatus.DRAFT),
        ):
            self._journey(occurrence, self.participant)
            self._checkpoint(occurrence)
        self.assertEqual(self._rows(), [])

    def test_existing_access_priority_is_preserved_no_fake_checkpoint(self):
        self._checkpoint()
        Access.objects.create(
            beneficiary=self.participant, activity=self.activity,
            journey=self.journey, occurrence=self.occurrence,
            status=AccessStatus.PENDING,
        )
        owner = resolve_participant_occurrence_live(
            occurrence=self.occurrence, actor=self.participant, observed_at=self.now,
        )
        self.assertEqual(owner["next_action"]["reason"], "participant_access_pending")
        self.assertEqual(self._rows(), [])

    def test_standalone_pending_access_waits_without_claiming_right_or_duplicate_journey(self):
        occurrence = self._occurrence()
        access = issue_access(
            beneficiary=self.participant, activity=self.activity, occurrence=occurrence,
            status=AccessStatus.PENDING, create_credential=False,
        )
        self.assertIsNone(access.journey_id)
        owner = resolve_participant_occurrence_live(
            occurrence=occurrence, actor=self.participant, observed_at=self.now,
        )
        self.assertEqual(owner["next_action"]["reason"], "participant_access_pending")
        items = self._rows()
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["source"]["id"], str(occurrence.pk))
        self.assertEqual(item["dimension"], "waiting")
        self.assertEqual(item["why_now"]["reason"], "participant_access_pending")
        self.assertEqual(item["business_actions"], [])
        self.assertEqual(item["capabilities"], [])
        self.assertNotIn(str(access.pk), str(item))
        self.assertEqual(self._rows(self.other), [])
        cancel_access(access=access, actor=self.owner)
        self.assertEqual(self._rows(), [])

    def test_future_validity_window_is_current_arrival_wait_not_valid_access(self):
        occurrence = self._occurrence(
            start=self.now + timedelta(minutes=15),
            end=self.now + timedelta(hours=2),
        )
        access = issue_access(
            beneficiary=self.participant, activity=self.activity, occurrence=occurrence,
            status=AccessStatus.VALID, create_credential=False,
        )
        owner = resolve_participant_occurrence_live(
            occurrence=occurrence, actor=self.participant, observed_at=self.now,
        )
        self.assertEqual(owner["next_action"]["reason"], "participant_access_not_yet_valid")
        items = self._rows()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["dimension"], "waiting")
        self.assertEqual(items[0]["why_now"]["reason"], "participant_access_not_yet_valid")
        self.assertEqual(items[0]["turn"]["type"], "none")
        later = self.now + timedelta(minutes=20)
        self.assertEqual(personal_occurrence_attention_situations(
            personal_occurrence_attention_queryset(self.participant, later),
            self.participant, later,
        ), [])
        self._journey(occurrence, self.participant)
        self.assertEqual(self._rows(), [])
