"""Independent ordinary bookmark action after an explicit private source offer."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.device_accounts import DEVICE_COOKIE_NAME, _hash_device_key
from accounts.merge_bookmark_choices import (
    own_bookmark_choices, offered_bookmark_choices, record_bookmark_choice, decide_bookmark_choice,
)
from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_plan import build_merge_dry_run_plan, record_merge_review_checkpoint
from accounts.models import AccountMergeBookmarkDecision, AccountMergeReviewCheckpoint, UserDevice
from activities.models import Activity, ActivityStatus, ActivityVisibility, Occurrence, OccurrenceStatus
from discovery.api.composition import set_saved_state
from discovery.models import ActivityBookmark
from groups.models import ActivityGroupEligibility, ActivityGroupEligibilityStatus, Group, GroupMembership, GroupMembershipSource, GroupMembershipStatus
from opportunities.models import Opportunity, OpportunityKind, OpportunityPublicationStatus, OpportunityRevision, OpportunitySave

PASSWORD = "Synthetic-Q07-Bookmark!"
DEVICE = "q07-bookmark-owner-browser"


def public_activity(owner, title):
    activity = Activity.objects.create(owner_profile=owner, created_by=owner, title=title,
                                       status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC)
    start = timezone.now() + timedelta(days=2)
    Occurrence.objects.create(activity=activity, start_at=start, end_at=start+timedelta(hours=1),
                              timezone="Africa/Lubumbashi", status=OccurrenceStatus.SCHEDULED)
    return activity


def public_opportunity(owner, title):
    now = timezone.now()
    opportunity = Opportunity.objects.create(kind=OpportunityKind.SCHOLARSHIP, created_by=owner)
    revision = OpportunityRevision.objects.create(opportunity=opportunity, version=1, title=title,
        summary="Synthetic public fixture", issuer_name="Synthetic issuer", opens_at=now-timedelta(days=1),
        deadline_at=now+timedelta(days=3), timezone="Africa/Lubumbashi", created_by=owner)
    OpportunityRevision.objects.filter(pk=revision.pk).update(published_at=now)
    Opportunity.objects.filter(pk=opportunity.pk).update(current_revision=revision,
        publication_status=OpportunityPublicationStatus.PUBLISHED, published_at=now)
    opportunity.refresh_from_db()
    return opportunity


class BookmarkDispositionTests(TestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.source, self.target, self.other = [
            User.objects.create_user(username=f"q07-bookmark-{name}", password=PASSWORD)
            for name in ("source", "target", "other")]
        for user in (self.source, self.target):
            UserDevice.objects.create(user=user, device_key_hash=_hash_device_key(DEVICE),
                                      device_name="Synthetic browser", device_type="web")
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)

    def source_choices(self):
        return own_bookmark_choices(actor=self.source, request_id=self.req.pk)

    def target_choices(self):
        return offered_bookmark_choices(actor=self.target, request_id=self.req.pk)

    def offer(self, row, kind="activity", disposition="offer", revision=None):
        entry = next(item for item in self.source_choices() if item["bookmark_id"] == row.pk)
        return record_bookmark_choice(actor=self.source, request_id=self.req.pk, bookmark_id=row.pk,
            kind=kind, disposition=disposition, revision=revision or entry["revision"])

    def decide(self, proposal, disposition="save", revision=None):
        if revision is None:
            revision = next(item["revision"] for item in self.target_choices() if item["proposal_id"] == proposal.pk)
        return decide_bookmark_choice(actor=self.target, request_id=self.req.pk,
            proposal_id=proposal.pk, revision=revision, disposition=disposition)

    def plan(self):
        return build_merge_dry_run_plan(actor=self.target, request_id=self.req.pk)

    def test_actual_canonical_save_preserves_source_and_target_withdrawal_independence(self):
        activity = public_activity(self.other, "Public activity exact")
        set_saved_state("activity", activity.pk, profile=self.source, save=True)
        source = ActivityBookmark.objects.get(user=self.source, activity=activity)
        self.assertEqual(self.target_choices(), [])
        before = self.plan()["bookmark_disposition_observation"]
        proposal = self.offer(source)
        self.assertFalse(ActivityBookmark.objects.filter(user=self.target, activity=activity).exists())
        self.assertNotEqual(self.plan()["bookmark_disposition_observation"], before)
        entry = self.target_choices()[0]
        decision = self.decide(proposal)
        saved = ActivityBookmark.objects.get(user=self.target, activity=activity)
        self.assertEqual((decision.disposition, decision.target_bookmark_id), ("saved", saved.pk))
        self.assertEqual(ActivityBookmark.objects.get(user=self.source, activity=activity).pk, source.pk)
        self.assertEqual(self.decide(proposal).pk, decision.pk)
        with self.assertRaises(ValidationError):
            self.decide(proposal, revision=entry["revision"])
        self.offer(source, disposition="exclude")
        self.assertEqual(self.target_choices(), [])
        with self.assertRaises(PermissionDenied):
            self.decide(proposal, revision=entry["revision"])
        self.assertTrue(ActivityBookmark.objects.filter(pk=saved.pk).exists())
        self.assertEqual(self.plan()["mutations"], [])
        self.assertFalse(self.plan()["execution_available"])

    def test_owner_failure_rolls_back_ordinary_save_and_receipt(self):
        activity = public_activity(self.other, "Synthetic rollback reference")
        row = ActivityBookmark.objects.create(user=self.source, activity=activity)
        proposal = self.offer(row)
        def failed_ack(family, item_id, *, profile, save):
            set_saved_state(family, item_id, profile=profile, save=save)
            return None
        # Real owner save is invoked, then the acknowledgement is lost; the
        # preparation transaction must roll back rather than announce success.
        with patch("accounts.merge_bookmark_choices.set_saved_state", side_effect=failed_ack):
            with self.assertRaises(ValidationError):
                self.decide(proposal)
        self.assertFalse(ActivityBookmark.objects.filter(user=self.target, activity=activity).exists())
        self.assertFalse(AccountMergeBookmarkDecision.objects.filter(proposal=proposal).exists())
        self.assertTrue(ActivityBookmark.objects.filter(pk=row.pk).exists())

    def test_existing_target_reference_kept_decline_does_not_unsave_and_revision_stale(self):
        opportunity = public_opportunity(self.other, "Published opportunity exact")
        set_saved_state("opportunity", opportunity.pk, profile=self.source, save=True)
        source = OpportunitySave.objects.get(profile=self.source, opportunity=opportunity)
        proposal = self.offer(source, "opportunity")
        entry = self.target_choices()[0]
        set_saved_state("opportunity", opportunity.pk, profile=self.target, save=True)
        saved = OpportunitySave.objects.get(profile=self.target, opportunity=opportunity)
        with self.assertRaises(ValidationError):
            self.decide(proposal, revision=entry["revision"])
        kept = self.decide(proposal)
        self.assertEqual((kept.disposition, kept.target_bookmark_id), ("kept", saved.pk))
        decline = self.decide(proposal, "decline")
        self.assertEqual(decline.disposition, "declined")
        self.assertTrue(OpportunitySave.objects.filter(pk=saved.pk).exists())
        self.assertTrue(OpportunitySave.objects.filter(pk=source.pk).exists())

    def test_successful_opportunity_save_and_withdrawn_admission(self):
        opportunity = public_opportunity(self.other, "Opportunity to save")
        source = OpportunitySave.objects.create(profile=self.source, opportunity=opportunity)
        proposal = self.offer(source, "opportunity")
        receipt = self.decide(proposal)
        self.assertEqual(receipt.disposition, "saved")
        token = self.target_choices()[0]["revision"]
        Opportunity.objects.filter(pk=opportunity.pk).update(publication_status=OpportunityPublicationStatus.WITHDRAWN)
        self.assertEqual(self.source_choices(), [])
        self.assertEqual(self.target_choices(), [])
        with self.assertRaises(PermissionDenied):
            self.decide(proposal, revision=token)
        self.assertTrue(OpportunitySave.objects.filter(pk=receipt.target_bookmark_id).exists())

    def test_group_source_visibility_never_discloses_to_unauthorized_target(self):
        activity = public_activity(self.other, "CONFIDENTIAL GROUP TITLE")
        group = Group.objects.create(name="Private group", owner_profile=self.other, created_by=self.other)
        ActivityGroupEligibility.objects.create(group=group, activity=activity,
             status=ActivityGroupEligibilityStatus.APPROVED, requested_by=self.other, decided_by=self.other)
        membership = GroupMembership.objects.create(group=group, profile=self.source,
            status=GroupMembershipStatus.ACTIVE, source=GroupMembershipSource.MANUAL)
        set_saved_state("activity", activity.pk, profile=self.source, save=True)
        source = ActivityBookmark.objects.get(user=self.source, activity=activity)
        proposal = self.offer(source)
        self.assertEqual(self.target_choices(), [])
        with self.assertRaises(PermissionDenied):
            self.decide(proposal, revision="fake")
        target_client = Client()
        target_client.force_login(self.target)
        target_client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        path = reverse("account:merge-preparation")
        self.assertNotContains(target_client.get(path), activity.title)
        self.assertNotContains(target_client.get(path), str(proposal.pk))
        target_member = GroupMembership.objects.create(group=group, profile=self.target,
            status=GroupMembershipStatus.ACTIVE, source=GroupMembershipSource.MANUAL)
        token = self.target_choices()[0]["revision"]
        target_member.status = GroupMembershipStatus.REMOVED
        target_member.save(update_fields=["status", "updated_at"])
        self.assertEqual(self.target_choices(), [])
        with self.assertRaises(PermissionDenied):
            self.decide(proposal, revision=token)
        self.assertFalse(ActivityBookmark.objects.filter(user=self.target, activity=activity).exists())
        target_member.status = GroupMembershipStatus.ACTIVE
        target_member.save(update_fields=["status", "updated_at"])
        self.assertNotEqual(self.target_choices()[0]["revision"], token)
        with self.assertRaises(ValidationError):
            self.decide(proposal, revision=token)
        membership.status = GroupMembershipStatus.REMOVED
        membership.save(update_fields=["status", "updated_at"])
        self.assertEqual(self.source_choices(), [])
        self.assertTrue(ActivityBookmark.objects.filter(pk=source.pk).exists())

    def test_cross_account_denied_reconsent_cap_and_v11_history(self):
        activity = public_activity(self.other, "Public exact reference")
        row = ActivityBookmark.objects.create(user=self.source, activity=activity)
        other_row = ActivityBookmark.objects.create(user=self.other, activity=activity)
        token = self.source_choices()[0]["revision"]
        with self.assertRaises(PermissionDenied):
            record_bookmark_choice(actor=self.source, request_id=self.req.pk, kind="activity",
                                  bookmark_id=other_row.pk, revision=token, disposition="offer")
        with self.assertRaises(PermissionDenied):
            own_bookmark_choices(actor=self.target, request_id=self.req.pk)
        with self.assertRaises(PermissionDenied):
            offered_bookmark_choices(actor=self.other, request_id=self.req.pk)
        old = AccountMergeReviewCheckpoint.objects.create(request=self.req, sequence=1, schema_version=11,
                                                           observation_fingerprint="a"*64)
        first = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual((first.schema_version, first.sequence), (12, 2))
        proposal = self.offer(row)
        next_revision = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertNotEqual(first.observation_fingerprint, next_revision.observation_fingerprint)
        with patch("accounts.merge_bookmark_choices.MAX_BOOKMARKS", 0):
            self.assertFalse(self.plan()["bookmark_disposition_observation"]["scope_complete"])
            self.assertIn("bookmark_disposition_scope_incomplete", self.plan()["unresolved_owner_decisions"])
        revision = self.target_choices()[0]["revision"]
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)
        self.assertEqual(self.target_choices(), [])
        with self.assertRaises(PermissionDenied):
            self.decide(proposal, revision=revision)
        old.refresh_from_db()
        self.assertEqual((old.schema_version, old.observation_fingerprint), (11, "a"*64))

    def test_real_web_explicit_source_and_target_actions_no_api_disclosure(self):
        activity = public_activity(self.other, "Public page to save")
        row = ActivityBookmark.objects.create(user=self.source, activity=activity)
        path = reverse("account:merge-preparation")
        client_source = Client()
        client_source.force_login(self.source)
        client_source.cookies[DEVICE_COOKIE_NAME] = DEVICE
        client_target = Client()
        client_target.force_login(self.target)
        client_target.cookies[DEVICE_COOKIE_NAME] = DEVICE
        self.assertNotContains(client_target.get(path), activity.title)
        self.assertContains(client_source.get(path), activity.title)
        self.assertEqual(client_source.post(path, {"action":"bookmark-choice", "profile":self.source.pk,
            "request_id":self.req.pk, "kind":"activity", "bookmark_id":row.pk,
            "revision":self.source_choices()[0]["revision"], "disposition":"offer"}).status_code, 302)
        self.assertContains(client_target.get(path), activity.title)
        entry = self.target_choices()[0]
        data = {"action":"bookmark-decision", "profile":self.target.pk, "request_id":self.req.pk,
                "proposal_id":entry["proposal_id"], "revision":entry["revision"], "disposition":"save"}
        self.assertEqual(client_source.post(path, data).status_code, 403)
        self.assertEqual(client_target.post(path, data).status_code, 302)
        self.assertTrue(ActivityBookmark.objects.filter(user=self.target, activity=activity).exists())
        api = APIClient()
        api.force_authenticate(user=self.target)
        response = api.get("/api/v1/accounts/account/merge/preparation/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(str(entry["proposal_id"]), str(response.json()))


@skipUnless(connection.vendor == "postgresql", "Verrous PostgreSQL requis.")
class BookmarkDecisionConcurrencyTests(TransactionTestCase):
    serialized_rollback = True

    def test_two_target_saves_same_revision_one_owner_fact(self):
        User = get_user_model()
        source, target, other = [User.objects.create_user(username=f"q07-bookmark-concurrent-{name}", password=PASSWORD)
            for name in ("source", "target", "other")]
        activity = public_activity(other, "Synthetic concurrent ordinary save")
        row = ActivityBookmark.objects.create(user=source, activity=activity)
        req = create_merge_request(actor=target, source_user_ids=[source.pk], password=PASSWORD)
        accept_merge_request(actor=source, request_id=req.pk, password=PASSWORD)
        option = own_bookmark_choices(actor=source, request_id=req.pk)[0]
        proposal = record_bookmark_choice(actor=source, request_id=req.pk, kind="activity",
            bookmark_id=row.pk, revision=option["revision"], disposition="offer")
        revision = offered_bookmark_choices(actor=target, request_id=req.pk)[0]["revision"]
        barrier = Barrier(2)
        def submit(_):
            close_old_connections()
            try:
                actor = User.objects.get(pk=target.pk)
                barrier.wait(timeout=10)
                decide_bookmark_choice(actor=actor, request_id=req.pk, proposal_id=proposal.pk,
                                       revision=revision, disposition="save")
                return "recorded"
            except ValidationError:
                return "stale"
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(submit, (1, 2)))
        self.assertCountEqual(outcomes, ["recorded", "stale"])
        self.assertEqual(ActivityBookmark.objects.filter(user=target, activity=activity).count(), 1)
        self.assertEqual(AccountMergeBookmarkDecision.objects.filter(proposal=proposal).count(), 1)
