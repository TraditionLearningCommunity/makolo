from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.services import can, grant_activity_role, revoke_mandate
from journeys.models import Journey, JourneyStatus, WorkflowKind
from organizations.models import Organization
from subscriptions.runtime_models import Subscription

from .models import Activity, ActivityStatus
from .services import create_activity, update_activity_common


class PersonalActivityContinuityTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="pp-owner", email="pp-owner@example.test", password="Synthetic-Only!")
        self.other = User.objects.create_user(username="pp-other", email="pp-other@example.test", password="Synthetic-Only!")
        self.third = User.objects.create_user(username="pp-third", email="pp-third@example.test", password="Synthetic-Only!")
        self.api = APIClient()
        self.url = reverse("activities_api:personal")

    def test_api_creation_resume_and_entitlement(self):
        self.api.force_authenticate(self.owner)
        for wrong in ({"owner_profile_id": str(self.other.pk)}, {"space": "foreign"}, {"status": "published"}):
            self.assertEqual(self.api.post(self.url, {"title": "Forbidden", **wrong}, format="json").status_code, 400)
        created = self.api.post(self.url, {"title": "Préparation personnelle"}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        activity = Activity.objects.get(pk=created.json()["id"])
        self.assertEqual(activity.owner_profile_id, self.owner.pk)
        self.assertIsNone(activity.space_id)
        self.assertEqual(activity.status, ActivityStatus.DRAFT)
        self.assertTrue(can(self.owner, PermissionCode.ACTIVITY_MANAGE, activity=activity))
        self.assertEqual(created.json()["capabilities"], ["edit_draft"])
        self.assertEqual(self.api.get(created.json()["links"]["draft"]).json()["title"], activity.title)
        self.assertEqual(self.api.patch(created.json()["links"]["draft"], {"title": "Préparation ajustée"}, format="json").status_code, 200)
        activity.refresh_from_db()
        self.assertEqual(activity.title, "Préparation ajustée")
        self.assertEqual(activity.status, ActivityStatus.DRAFT)
        self.assertEqual(self.api.get(self.url, {"q": "ajustée", "state": "draft"}).json()["data"]["items"][0]["id"], str(activity.pk))
        self.assertEqual(self.api.get(self.url, {"q": "absent"}).json()["data"]["page"]["count"], 0)
        update_activity_common(activity=activity, status=ActivityStatus.PUBLISHED)
        self.assertEqual(self.api.patch(created.json()["links"]["draft"], {"title": "No silent edit"}, format="json").status_code, 400)
        subscription = Subscription.objects.get(profile=self.owner)
        subscription.status = "suspended"
        subscription.save(update_fields=["status"])
        self.assertEqual(self.api.post(self.url, {"title": "Denied"}, format="json").status_code, 400)
        self.assertFalse(Activity.objects.filter(title="Denied").exists())

    def test_operating_collection_does_not_infer_authority_and_revocation(self):
        activity = create_activity(created_by=self.owner, owner_profile=self.owner, title="Portée réelle")
        other = create_activity(created_by=self.third, owner_profile=self.third, title="Occulte")
        delegated = create_activity(created_by=self.owner, owner_profile=self.owner, title="Confiée")
        mandate = grant_activity_role(profile=self.other, activity=delegated, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        Journey.objects.create(initiated_by=self.other, beneficiary=self.other, activity=activity, workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.APPROVED)
        Journey.objects.create(initiated_by=self.other, beneficiary=self.other, activity=delegated, workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.APPROVED)
        # A scanner mandate has its own operational scope, not Activity-view
        # or draft-management authority. It is not promoted in this catalogue.
        grant_activity_role(profile=self.other, activity=other, role=SystemRoleCode.ACTIVITY_SCANNER, granted_by=self.third)
        self.api.force_authenticate(self.other)
        data = self.api.get(self.url).json()["data"]
        self.assertEqual([row["id"] for row in data["items"]], [str(delegated.pk)])
        self.assertEqual(data["items"][0]["relationship"], "activity_mandate")
        self.assertEqual(data["items"][0]["capabilities"], ["edit_draft"])
        self.assertEqual(self.api.patch(data["items"][0]["links"]["draft"], {"title": "Ajustement confié"}, format="json").status_code, 200)
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.api.get(self.url).json()["data"]["items"], [])
        self.assertEqual(self.api.patch(data["items"][0]["links"]["draft"], {"title": "Interdit"}, format="json").status_code, 403)
        self.assertEqual(self.api.get(data["items"][0]["links"]["draft"]).status_code, 404)
        self.assertEqual(self.api.get(reverse("activities_api:personal-draft", kwargs={"pk": other.pk})).status_code, 404)

    def test_web_create_reopen_edit_and_no_space_substitution(self):
        self.client.force_login(self.owner)
        collection = reverse("activities:personal")
        self.assertContains(self.client.get(collection), "Créer une activité")
        self.assertContains(self.client.get(reverse("core:participant-me")), collection)
        url = reverse("activities:create") + "?personal=1"
        space = Organization.objects.create(name="Space sans transfert", created_by=self.owner)
        self.assertEqual(self.client.post(url, {"title": "Invalid", "visibility": "private", "organization": str(space.pk)}).status_code, 403)
        created = self.client.post(url, {"title": "Brouillon Web", "visibility": "private"})
        activity = Activity.objects.get(title="Brouillon Web")
        draft = reverse("activities:personal-draft", kwargs={"pk": activity.pk})
        self.assertRedirects(created, draft)
        self.assertContains(self.client.get(collection), draft)
        self.assertRedirects(self.client.post(draft, {"title": "Brouillon repris", "visibility": "private"}), draft)
        self.assertContains(self.client.get(draft), "Brouillon repris")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(draft).status_code, 404)
        self.assertNotContains(self.client.get(collection), "Brouillon repris")
