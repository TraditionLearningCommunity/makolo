from datetime import timedelta
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from activities.models import (
    Activity, ActivityStatus, ActivityVisibility,
    Occurrence, OccurrenceStatus,
)
from sharing.models import ShareEnvelope, ShareStatus

User = get_user_model()


@override_settings(MAKOLO_PUBLIC_BASE_URL="https://makolo.example")
class DiscoveryShareAPITests(TestCase):
    def setUp(self):
        self.sender = User.objects.create_user(
            username="share-app-sender", password="test-password",
        )
        self.receiver = User.objects.create_user(
            username="share-app-receiver", password="test-password",
        )
        self.other = User.objects.create_user(
            username="share-app-other", password="test-password",
        )
        for user in (self.sender, self.receiver, self.other):
            UserProfile.objects.create(user=user, searchable=True)
        self.activity = Activity.objects.create(
            owner_profile=self.sender,
            created_by=self.sender,
            title="Atelier partagé",
            status=ActivityStatus.PUBLISHED,
            visibility=ActivityVisibility.PUBLIC,
        )
        start = timezone.now() + timedelta(days=3)
        self.occurrence = Occurrence.objects.create(
            activity=self.activity,
            start_at=start,
            end_at=start + timedelta(hours=1),
            timezone="Africa/Lubumbashi",
            status=OccurrenceStatus.SCHEDULED,
        )
        self.share_url = reverse(
            "sharing_api:possibility",
            kwargs={"family": "activity", "item_id": self.activity.pk},
        )

    def restrict_activity(self):
        from groups.models import Group, GroupMembership, ActivityGroupEligibility, ActivityGroupEligibilityStatus
        group = Group.objects.create(owner_profile=self.sender, created_by=self.sender, name="Cohorte réservée")
        ActivityGroupEligibility.objects.create(group=group, activity=self.activity,
            status=ActivityGroupEligibilityStatus.APPROVED, requested_by=self.sender,
            decided_by=self.sender, decided_at=timezone.now())
        GroupMembership.objects.create(group=group, profile=self.sender)
        return GroupMembership.objects.create(group=group, profile=self.receiver)

    def test_public_link_and_qr_recheck_group_gate_without_login_or_leak(self):
        from sharing.services import create_activity_share
        from sharing.models import ShareIntent, ShareLink
        created = create_activity_share(created_by=self.sender, activity=self.activity,
            occurrence=self.occurrence, intent=ShareIntent.PARTICIPATE)
        paths = [reverse(f"sharing:{name}", kwargs={"token": created.raw_token})
                 for name in ("landing", "action", "qr")]
        paths.append(reverse("sharing_api:resolve", kwargs={"token": created.raw_token}))
        page = self.client.get(paths[0])
        self.assertEqual(page.status_code, 200)
        self.assertIn("no-store", page["Cache-Control"])
        self.restrict_activity()
        before = list(ShareEnvelope.objects.values())
        links = list(ShareLink.objects.values())
        for viewer in (None, self.receiver):
            self.client.logout()
            if viewer:
                self.client.force_login(viewer)
            for path in paths:
                response = self.client.get(path)
                self.assertEqual(response.status_code, 404)
                self.assertNotContains(response, self.activity.title, status_code=404)
        self.assertEqual(list(ShareEnvelope.objects.values()), before)
        self.assertEqual(list(ShareLink.objects.values()), links)
        self.client.force_login(self.sender)
        self.assertEqual(self.client.post(self.share_url, {"intent":"view"}).status_code, 400)
        self.assertEqual(list(ShareEnvelope.objects.values()), before)

    def test_direct_share_checks_current_recipient_group_without_revoking_acquired_access(self):
        from groups.models import GroupMembershipStatus
        from sharing.models import ShareDelivery, ShareLink
        from journeys.models import Journey, JourneyStatus, WorkflowKind
        from access.models import Access, AccessStatus
        membership = self.restrict_activity()
        self.client.force_login(self.sender)
        rejected = self.client.post(self.share_url, {"recipient_id":str(self.other.profile.pk), "intent":"view"})
        self.assertEqual(rejected.status_code, 400)
        self.assertFalse(ShareDelivery.objects.exists())
        response = self.client.post(self.share_url, {"recipient_id":str(self.receiver.profile.pk), "intent":"view"})
        self.assertEqual(response.status_code, 201)
        delivery = ShareDelivery.objects.get(pk=response.json()["delivery_id"])
        self.assertFalse(ShareLink.objects.filter(envelope_id=delivery.envelope_id).exists())
        kw = {"delivery_id": delivery.pk}
        api = reverse("sharing_api:delivery", kwargs=kw)
        landing = reverse("sharing:delivery", kwargs=kw)
        go = reverse("sharing:delivery-go", kwargs=kw)
        accept = reverse("sharing:delivery-accept", kwargs=kw)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(api).status_code, 403)
        self.client.force_login(self.receiver)
        # Loss of eligibility before first opening cannot mark delivery opened.
        membership.status = GroupMembershipStatus.REMOVED
        membership.save(update_fields=["status"])
        self.assertEqual(self.client.get(api).status_code, 404)
        delivery.refresh_from_db()
        self.assertIsNone(delivery.opened_at)
        membership.status = GroupMembershipStatus.ACTIVE
        membership.save(update_fields=["status"])
        self.assertEqual(self.client.get(api).json()["id"], str(self.activity.pk))
        page = self.client.get(landing)
        self.assertContains(page, self.activity.title)
        self.assertIn("no-store", page["Cache-Control"])
        self.assertEqual(self.client.get(go).status_code, 302)
        journey = Journey.objects.create(initiated_by=self.receiver, beneficiary=self.receiver,
            activity=self.activity, occurrence=self.occurrence,
            workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED)
        Access.objects.create(beneficiary=self.receiver, activity=self.activity,
            occurrence=self.occurrence, journey=journey, status=AccessStatus.VALID, source_key="share-retained")
        acquired = (list(Journey.objects.values()), list(Access.objects.values()))
        membership.status = GroupMembershipStatus.REMOVED
        membership.save(update_fields=["status"])
        before = list(ShareDelivery.objects.values())
        envelopes = list(ShareEnvelope.objects.values())
        for path in (api, landing, go):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.post(accept).status_code, 404)
        self.assertEqual(list(ShareDelivery.objects.values()), before)
        self.assertEqual(list(ShareEnvelope.objects.values()), envelopes)
        self.assertEqual((list(Journey.objects.values()), list(Access.objects.values())), acquired)
        membership.status = GroupMembershipStatus.ACTIVE
        membership.save(update_fields=["status"])
        self.assertEqual(self.client.get(api).status_code, 200)

    def test_guest_cannot_create_share_or_search_recipients(self):
        self.assertIn(
            self.client.post(self.share_url, {}).status_code, (401, 403),
        )
        self.assertIn(
            self.client.get(reverse("sharing_api:recipients"),
                            {"q": "receiver"}).status_code, (401, 403),
        )
        self.assertEqual(ShareEnvelope.objects.count(), 0)

    def test_external_link_is_revocable_and_resolves_public_n2(self):
        self.client.force_login(self.sender)
        response = self.client.post(self.share_url, {"intent": "view"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["state"], "link")
        link = response.json()["url"]
        self.assertTrue(link.startswith("https://makolo.example/s/"))
        token = urlsplit(link).path.split("/")[2]
        resolver = reverse("sharing_api:resolve", kwargs={"token": token})
        self.client.logout()
        target = self.client.get(resolver)
        self.assertEqual(target.status_code, 200)
        self.assertEqual(target.json()["family"], "activity")
        self.assertEqual(target.json()["id"], str(self.activity.pk))
        envelope = ShareEnvelope.objects.get()
        envelope.status = ShareStatus.REVOKED
        envelope.revoked_at = timezone.now()
        envelope.save()
        self.assertEqual(self.client.get(resolver).status_code, 404)

    def test_direct_delivery_only_resolves_for_its_recipient(self):
        self.client.force_login(self.sender)
        recipient = self.receiver.profile
        response = self.client.post(
            self.share_url,
            {"recipient_id": str(recipient.pk), "intent": "view"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["state"], "delivered")
        endpoint = reverse(
            "sharing_api:delivery",
            kwargs={"delivery_id": response.json()["delivery_id"]},
        )
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(endpoint).status_code, 403)
        self.client.force_login(self.receiver)
        self.assertEqual(self.client.get(endpoint).status_code, 200)
        self.assertEqual(self.client.get(endpoint).json()["family"], "activity")

    def test_recipient_search_discloses_only_searchable_profiles(self):
        self.client.force_login(self.sender)
        response = self.client.get(
            reverse("sharing_api:recipients"), {"q": "receiver"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 1)
        self.assertNotIn("email", str(response.json()).lower())
