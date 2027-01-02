from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from access.models import Access, AccessCredential, AccessUse
from activities.models import Activity, Occurrence, OccurrenceStatus
from authorization.constants import PermissionCode, SystemRoleCode
from authorization.services import can, grant_activity_role, revoke_mandate
from organizations.models import Organization

from .models import ScannerAssignment


class PersonalScannerContextTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="pp09-owner", email="pp09-owner@example.test")
        self.agent = User.objects.create_user(username="pp09-agent", email="pp09-agent@example.test")
        self.other = User.objects.create_user(username="pp09-other", email="pp09-other@example.test")
        self.activity = Activity.objects.create(owner_profile=self.owner, created_by=self.owner, title="Date privée à contrôler", visibility="private")
        now = timezone.now()
        def occurrence(activity, state=OccurrenceStatus.SCHEDULED):
            return Occurrence.objects.create(activity=activity, status=state, start_at=now+timedelta(days=1), end_at=now+timedelta(days=1,hours=1))
        self.occurrence = occurrence(self.activity)
        self.cancelled = occurrence(self.activity, OccurrenceStatus.CANCELLED)
        self.draft = occurrence(self.activity, OccurrenceStatus.DRAFT)
        foreign = Activity.objects.create(owner_profile=self.other, created_by=self.other, title="Activité étrangère")
        self.foreign = occurrence(foreign)
        space = Organization.objects.create(created_by=self.owner, name="Space distinct")
        space_activity = Activity.objects.create(space=space, created_by=self.owner, title="Activité Space")
        self.space_occurrence = occurrence(space_activity)
        grant_activity_role(profile=self.agent, activity=space_activity, role=SystemRoleCode.ACTIVITY_SCANNER, granted_by=self.owner)
        self.mandate = grant_activity_role(profile=self.agent, activity=self.activity, role=SystemRoleCode.ACTIVITY_SCANNER, granted_by=self.owner)
        ScannerAssignment.objects.create(activity=self.activity, occurrence=self.occurrence, agent=self.other, label="Responsabilité sans mandat")
        self.url = reverse("personal-scanner-occurrences")

    def test_scanner_mandate_has_separate_owner_route_no_activity_view(self):
        self.client.force_login(self.agent)
        self.assertFalse(can(self.agent, PermissionCode.ACTIVITY_VIEW, activity=self.activity))
        response = self.client.get(reverse("activities_api:personal"))
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["items"], [])
        self.assertEqual(data["links"]["scanner_occurrences"], self.url)
        result = self.client.get(self.url)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result["Cache-Control"], "private, no-store")
        rows = result.json()["data"]["items"]
        self.assertEqual([row["identity"]["id"] for row in rows], [str(self.occurrence.pk)])
        self.assertIsNone(rows[0]["assignment"])  # Mandate alone is sufficient.
        self.assertNotContains(result, "Responsabilité sans mandat")
        self.assertNotContains(result, str(self.foreign.pk))
        self.assertNotContains(result, str(self.cancelled.pk))
        self.assertNotContains(result, str(self.draft.pk))
        self.assertNotContains(result, str(self.space_occurrence.pk))
        self.assertEqual(self.client.get(reverse("activities_api:detail", kwargs={"pk": self.activity.pk})).status_code, 404)
        context_url = rows[0]["links"]["context"]
        self.assertEqual(self.client.get(context_url).status_code, 200)
        web_collection = reverse("scanner:personal-occurrences")
        self.assertContains(self.client.get(reverse("activities:personal")), web_collection)
        self.assertContains(self.client.get(web_collection), rows[0]["links"]["web_scanner"])
        self.assertEqual(self.client.get(rows[0]["links"]["web_scanner"]).status_code, 200)
        # Assignment enriches context only when there is already scan authority.
        own_assignment = ScannerAssignment.objects.create(activity=self.activity, occurrence=self.occurrence, agent=self.agent, label="Porte A")
        self.assertEqual(self.client.get(self.url).json()["data"]["items"][0]["assignment"]["id"], str(own_assignment.pk))
        revoke_mandate(mandate=self.mandate, actor=self.owner)
        self.assertNotIn("scanner_occurrences", self.client.get(reverse("activities_api:personal")).json()["data"]["links"])
        self.assertEqual(self.client.get(self.url).json()["data"]["items"], [])
        self.assertEqual(self.client.get(context_url).status_code, 404)
        self.assertEqual(self.client.get(rows[0]["links"]["web_scanner"]).status_code, 404)
        self.assertEqual(Access.objects.count(), 0)
        self.assertEqual(AccessUse.objects.count(), 0)
        self.assertEqual(AccessCredential.objects.count(), 0)

    def test_assignment_without_authority_and_ownership_without_mandate_do_not_admit(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).json()["data"]["items"], [])
        self.assertNotIn("scanner_occurrences", self.client.get(reverse("activities_api:personal")).json()["data"]["links"])
        self.assertEqual(self.client.get(f"/api/v1/scanner/occurrences/{self.occurrence.pk}/context/").status_code, 404)
        self.assertNotContains(self.client.get(reverse("scanner:personal-occurrences")), self.activity.title)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.url).json()["data"]["items"], [])
