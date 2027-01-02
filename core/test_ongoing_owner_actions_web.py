from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from activities.models import Activity, ActivityStatus, ActivityVisibility, Occurrence, OccurrenceStatus
from discovery.models import ActivityBookmark
from journeys.models import Journey, JourneyStatus, WorkflowKind
from journeys.collaboration_models import JourneyStep
from sharing.models import ShareEnvelope

PRIVATE_STEP = "Préparation strictement personnelle"


class OngoingOwnerActionsWebTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="ongoing-member", email="ongoing-member@example.test",
                                             password="Local-Ongoing-Test-Only")
        self.owner = User.objects.create_user(username="ongoing-owner", email="ongoing-owner@example.test",
                                              password="Local-Ongoing-Test-Only")
        UserProfile.objects.get_or_create(user=self.owner, defaults={"public_profile": True, "searchable": True})
        self.public, self.public_journey = self.make_activity("Atelier public", ActivityVisibility.PUBLIC)
        self.private, self.private_journey = self.make_activity("Atelier privé", ActivityVisibility.PRIVATE)

    def make_activity(self, title, visibility):
        activity = Activity.objects.create(owner_profile=self.owner, created_by=self.owner, title=title,
            status=ActivityStatus.PUBLISHED, visibility=visibility)
        start = timezone.now() + timedelta(days=3)
        occurrence = Occurrence.objects.create(activity=activity, start_at=start, end_at=start+timedelta(hours=1),
            status=OccurrenceStatus.SCHEDULED)
        journey = Journey.objects.create(initiated_by=self.user, beneficiary=self.user, activity=activity,
            occurrence=occurrence, workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.APPROVED)
        JourneyStep.objects.create(journey=journey, title=PRIVATE_STEP, position=1, is_required=True,
            created_by=self.user, due_at=timezone.now()+timedelta(hours=2))
        return activity, journey

    def save_url(self, activity):
        return reverse("discovery_api:item-saved", kwargs={"family": "activity", "item_id": activity.pk})

    def share_url(self, activity):
        return reverse("sharing_api:possibility", kwargs={"family": "activity", "item_id": activity.pk})

    def test_ongoing_real_projection_save_and_public_only_share(self):
        self.client.force_login(self.user)
        page = self.client.get(reverse("core:participant-ongoing"))
        self.assertContains(page, self.save_url(self.public))
        self.assertContains(page, self.share_url(self.public))
        self.assertContains(page, "Atelier privé")
        self.assertNotContains(page, self.save_url(self.private))
        self.assertNotContains(page, self.share_url(self.private))
        self.assertNotContains(page, "data-share-text=")
        self.assertContains(page, PRIVATE_STEP)
        saved = self.client.put(self.save_url(self.public))
        self.assertEqual(saved.status_code, 200, saved.content)
        wire = saved.json()
        self.assertEqual(wire["meta"]["projection"], "discovery.saved")
        self.assertEqual(wire["data"]["item"]["identity"]["resource"]["id"], str(self.public.pk))
        self.assertEqual(wire["data"]["item"]["saved"]["state"], "saved")
        self.assertTrue(ActivityBookmark.objects.filter(user=self.user, activity=self.public).exists())
        unsaved = self.client.delete(self.save_url(self.public))
        self.assertEqual(unsaved.json()["data"]["item"]["saved"]["state"], "not_saved")
        self.assertFalse(ActivityBookmark.objects.filter(user=self.user, activity=self.public).exists())

        share = self.client.post(self.share_url(self.public), {})
        self.assertEqual(share.status_code, 201, share.content)
        self.assertEqual(share.json()["title"], "Atelier public")
        self.assertNotIn(PRIVATE_STEP, str(share.json()))
        self.assertEqual(ShareEnvelope.objects.count(), 1)
        self.assertEqual(self.client.put(self.save_url(self.private)).status_code, 404)
        self.assertEqual(self.client.post(self.share_url(self.private), {}).status_code, 404)
        self.assertEqual(ShareEnvelope.objects.count(), 1)
        self.assertFalse(ActivityBookmark.objects.filter(user=self.user, activity=self.private).exists())
        # A stale owner capability is not a mandate after visibility changes.
        self.public.visibility = ActivityVisibility.PRIVATE
        self.public.save(update_fields=["visibility"])
        self.assertEqual(self.client.post(self.share_url(self.public), {}).status_code, 404)
        self.assertEqual(self.client.put(self.save_url(self.public)).status_code, 404)
