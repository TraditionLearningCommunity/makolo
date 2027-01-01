from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, revoke_mandate
from commerce.models import Offer, OfferStatus
from domain_events.models import DomainEventOutbox
from organizations.models import Organization
from services.models import ServiceDetails

from .models import ActivityStatus, ActivityVisibility, OccurrenceStatus
from .services import create_activity, create_occurrence, update_activity_common


class PersonalActivityPublicationTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_user(username="personal-publish-owner")
        self.delegate = users.create_user(username="personal-publish-delegate")
        self.api = APIClient()
        self.api.force_authenticate(self.owner)

    def _draft(self, title, visibility=ActivityVisibility.PRIVATE):
        return create_activity(
            created_by=self.owner, owner_profile=self.owner,
            title=title, visibility=visibility, status=ActivityStatus.DRAFT,
        )

    def _links(self, activity):
        draft = reverse("activities_api:personal-draft", kwargs={"pk": activity.pk})
        return draft, f"/api/v1/activities/personal/{activity.pk}/publish/"

    def _command(self, activity, confirm=True):
        activity.refresh_from_db()
        return {"revision": activity.updated_at.isoformat(), "confirm": confirm}

    def test_publication_is_explicit_revision_guarded_and_exact(self):
        activity = self._draft("Public saved activity", ActivityVisibility.PUBLIC)
        draft, publish = self._links(activity)
        detail = reverse("activities_api:detail", kwargs={"pk": activity.pk})
        anonymous = APIClient()
        self.assertEqual(anonymous.get(detail).status_code, 404)
        read = self.api.get(draft)
        self.assertEqual(read.status_code, 200)
        self.assertEqual(read.data.get("links", {}).get("publish"), publish)
        old = read.data["revision"]
        self.assertEqual(self.api.patch(draft, {"title": "Saved revision"}, format="json").status_code, 200)
        self.assertEqual(self.api.post(publish, {"revision": old, "confirm": True}, format="json").status_code, 409)
        self.assertEqual(self.api.post(publish, self._command(activity, confirm=False), format="json").status_code, 400)
        command = self._command(activity)
        self.assertEqual(self.api.post(publish, dict(command, visibility="private"), format="json").status_code, 400)
        published = self.api.post(publish, command, format="json")
        self.assertEqual(published.status_code, 200, published.data)
        self.assertEqual(published.data["id"], str(activity.pk))
        self.assertEqual(published.data["state"], "published")
        self.assertEqual(published["Cache-Control"], "private, no-store")
        self.assertIsNone(published.data["links"]["draft"])
        activity.refresh_from_db()
        self.assertEqual(activity.title, "Saved revision")
        self.assertEqual(activity.status, ActivityStatus.PUBLISHED)
        self.assertEqual(activity.visibility, ActivityVisibility.PUBLIC)
        self.assertEqual(activity.owner_profile_id, self.owner.pk)
        self.assertEqual(activity.occurrences.count(), 0)
        self.assertEqual(anonymous.get(detail).status_code, 200)
        replay = self.api.post(publish, command, format="json")
        self.assertEqual(replay.status_code, 409)
        self.assertIn("Retrouvez son état actuel", str(replay.data))
        refreshed = self.api.get(reverse("activities_api:personal"), {"state": "published"})
        self.assertEqual(refreshed.status_code, 200)
        self.assertEqual(
            [(row["id"], row["state"]) for row in refreshed.data["data"]["items"]],
            [(str(activity.pk), "published")],
        )
        self.assertEqual(DomainEventOutbox.objects.filter(idempotency_key=f"activity:{activity.pk}:published").count(), 1)

    def test_private_publication_keeps_dates_and_offers_unactivated(self):
        activity = self._draft("Private saved activity")
        occurrence = create_occurrence(
            activity=activity, timezone="Africa/Lubumbashi",
            start_date=date(2027, 3, 9), timing_kind="date_only",
        )
        offer = Offer.objects.create(
            activity=activity, occurrence=occurrence, name="Draft offer", status=OfferStatus.DRAFT,
        )
        _, publish = self._links(activity)
        response = self.api.post(publish, self._command(activity), format="json")
        self.assertEqual(response.status_code, 200)
        activity.refresh_from_db()
        occurrence.refresh_from_db()
        offer.refresh_from_db()
        self.assertEqual(activity.status, ActivityStatus.PUBLISHED)
        self.assertEqual(activity.visibility, ActivityVisibility.PRIVATE)
        self.assertEqual(occurrence.status, OccurrenceStatus.DRAFT)
        self.assertFalse(occurrence.live_enabled)
        self.assertEqual(offer.status, OfferStatus.DRAFT)
        self.assertEqual(APIClient().get(reverse("activities_api:detail", kwargs={"pk": activity.pk})).status_code, 404)

    def test_real_mandate_generic_scope_and_revocation(self):
        activity = self._draft("Delegated")
        draft, publish = self._links(activity)
        self.api.force_authenticate(self.delegate)
        self.assertIn(self.api.post(publish, self._command(activity), format="json").status_code, (403,404))
        mandate = grant_activity_role(
            profile=self.delegate, activity=activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner,
        )
        seen = self.api.get(draft)
        self.assertEqual(seen.status_code, 200)
        self.assertEqual(seen.data["links"].get("publish"), publish)
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertIn(self.api.post(publish, {"revision": seen.data["revision"], "confirm": True}, format="json").status_code, (403,404))
        activity.refresh_from_db()
        self.assertEqual(activity.status, ActivityStatus.DRAFT)
        grant_activity_role(
            profile=self.delegate, activity=activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner,
        )
        self.assertEqual(self.api.post(publish, self._command(activity), format="json").status_code, 200)
        activity.refresh_from_db()
        self.assertEqual(activity.owner_profile_id, self.owner.pk)

        self.api.force_authenticate(self.owner)
        specialized = self._draft("Specialized")
        ServiceDetails.objects.create(activity=specialized, service_kind="other")
        draft, publish = self._links(specialized)
        self.assertIsNone(self.api.get(draft).data["links"].get("publish"))
        self.assertIn(self.api.post(publish, self._command(specialized), format="json").status_code, (403,404))
        space = Organization.objects.create(name="Foreign scope", created_by=self.owner)
        collective = create_activity(
            created_by=self.owner, space=space, title="Collective draft", status=ActivityStatus.DRAFT,
        )
        _, publish = self._links(collective)
        self.assertIn(self.api.post(publish, self._command(collective), format="json").status_code, (403,404))
        for candidate in (specialized, collective):
            candidate.refresh_from_db()
            self.assertEqual(candidate.status, ActivityStatus.DRAFT)

    def test_web_confirmation_is_separate_and_requires_saved_revision(self):
        activity = self._draft("Web publication", ActivityVisibility.PUBLIC)
        self.client.force_login(self.owner)
        draft = reverse("activities:personal-draft", kwargs={"pk": activity.pk})
        publish = f"/activities/personal/{activity.pk}/publish/"
        self.assertContains(self.client.get(draft), "Publier")
        review = self.client.get(publish)
        self.assertEqual(review.status_code, 200)
        self.assertContains(review, "Web publication")
        self.assertContains(review, "Public")
        activity.refresh_from_db()
        self.assertEqual(activity.status, ActivityStatus.DRAFT)
        revision = activity.updated_at.isoformat()
        update_activity_common(activity=activity, title="Changed meanwhile")
        stale = self.client.post(publish, {"revision": revision, "confirm": "1"})
        self.assertEqual(stale.status_code, 409)
        self.assertContains(stale, "Changed meanwhile", status_code=409)
        self.assertContains(stale, "Retrouvez son état actuel", status_code=409)
        activity.refresh_from_db()
        self.assertEqual(activity.status, ActivityStatus.DRAFT)
        self.assertEqual(self.client.post(publish, {"revision": activity.updated_at.isoformat()}).status_code, 400)
        response = self.client.post(publish, {"revision": activity.updated_at.isoformat(), "confirm": "1"})
        self.assertEqual(response.status_code, 302)
        activity.refresh_from_db()
        self.assertEqual(activity.status, ActivityStatus.PUBLISHED)
        self.assertEqual(activity.title, "Changed meanwhile")
        self.assertEqual(self.client.post(publish, {"revision": revision, "confirm": "1"}).status_code, 409)
