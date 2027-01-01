"""PP27: only exact personal-owner objectives in transverse retrieval."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.models import Role
from authorization.services import grant_space_role
from journeys.models import Journey, JourneyStatus, WorkflowKind
from objectives.models import Dossier, DossierLifecycle, Project, ProjectLifecycle
from objectives.services import create_dossier, create_project, grant_dossier_authority, grant_project_authority
from organizations.models import Organization


class PersonalObjectiveSearchTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_user(username="objective-search-owner")
        self.other = users.create_user(username="objective-search-other")
        self.api = APIClient()
        self.api.force_authenticate(self.owner)
        self.search = "/api/v1/me/search/"
        self.space = Organization.objects.create(
            name="Fixture Space", slug="objective-search-space", created_by=self.owner,
        )
        grant_space_role(
            profile=self.owner, space=self.space, role=SystemRoleCode.SPACE_OWNER,
            granted_by=self.owner,
        )

    def test_owner_results_open_real_details_without_space_or_shared_expansion(self):
        dossier = create_dossier(actor=self.owner, owner_profile=self.owner, title="Alpha dossier")
        project = create_project(actor=self.owner, owner_profile=self.owner, title="Alpha projet")
        foreign_dossier = create_dossier(actor=self.other, owner_profile=self.other, title="Alpha externe dossier")
        foreign_project = create_project(actor=self.other, owner_profile=self.other, title="Alpha externe projet")
        shared_dossier = create_dossier(actor=self.other, owner_profile=self.other, title="Alpha partage dossier")
        shared_project = create_project(actor=self.other, owner_profile=self.other, title="Alpha partage projet")
        grant_dossier_authority(
            actor=self.other, dossier=shared_dossier, profile=self.owner, role=SystemRoleCode.DOSSIER_VIEWER,
        )
        grant_project_authority(
            actor=self.other, project=shared_project, profile=self.owner, role=Role.objects.get(code=SystemRoleCode.PROJECT_VIEWER, scope_type="project", is_system=True),
        )
        create_dossier(actor=self.owner, owning_space=self.space, title="Alpha collectif dossier")
        create_project(actor=self.owner, owning_space=self.space, title="Alpha collectif projet")
        data = self.api.get(self.search, {"q": "Alpha"}).data["data"]
        self.assertEqual(data["page"]["count"], 2)
        self.assertEqual(data["coverage"]["state"], "partial")
        self.assertEqual(set(data["coverage"]["owners"]) & {"project", "dossier"}, {"project", "dossier"})
        rows = {row["source"]["kind"]: row for row in data["items"]}
        self.client.force_login(self.owner)
        page = self.client.get(reverse("core:participant-search"), {"q": "Alpha"})
        for kind, obj in (("dossier", dossier), ("project", project)):
            row = rows[kind]
            self.assertEqual(row["source"]["id"], str(obj.pk))
            self.assertEqual(row["title"], obj.title)
            self.assertFalse(row["historical"])
            self.assertEqual(row["owner_api"], reverse(f"objectives_api:{kind}-detail", kwargs={"pk": obj.pk}))
            self.assertEqual(row["destination"], reverse(f"objectives:{kind}-detail", kwargs={f"{kind}_id": obj.pk}))
            owner_detail = self.api.get(row["owner_api"])
            self.assertEqual(owner_detail.status_code, 200)
            self.assertEqual(owner_detail.data["data"]["identity"], {"kind": kind, "id": str(obj.pk)})
            self.assertEqual(owner_detail.data["data"]["owner"]["id"], str(self.owner.pk))
            self.assertEqual(self.client.get(row["destination"]).status_code, 200)
            self.assertContains(page, obj.title)
            self.assertContains(page, row["destination"])
        # Shared items remain usable through their owner detail, even though
        # this intentionally narrower personal search does not claim them.
        self.assertEqual(self.api.get(reverse("objectives_api:dossier-detail", args=[shared_dossier.pk])).status_code, 200)
        self.assertEqual(self.api.get(reverse("objectives_api:project-detail", args=[shared_project.pk])).status_code, 200)
        for denied in (foreign_dossier, foreign_project, shared_dossier, shared_project):
            self.assertNotContains(page, denied.title)
        self.assertNotContains(page, "Alpha collectif")
        self.api.force_authenticate(self.other)
        for row in rows.values():
            self.assertEqual(self.api.get(row["owner_api"]).status_code, 404)
        self.api.force_authenticate(self.owner)
        self.assertEqual(self.api.get(self.search, {"q": "Alpha", "profile_id": str(self.other.pk)}).status_code, 400)

    def test_equal_instant_pages_keep_existing_order_no_duplicates_and_terminal_state(self):
        dossiers = [create_dossier(actor=self.owner, owner_profile=self.owner, title=f"Tie {i}") for i in range(2)]
        projects = [create_project(actor=self.owner, owner_profile=self.owner, title=f"Tie {i}") for i in range(2)]
        activity = Activity.objects.create(title="Tie journey", created_by=self.owner, owner_profile=self.owner)
        journey = Journey.objects.create(
            initiated_by=self.owner, beneficiary=self.owner, activity=activity,
            status=JourneyStatus.FULFILLED, workflow=WorkflowKind.REGISTRATION,
        )
        moment = timezone.now()
        Dossier.objects.filter(pk__in=[obj.pk for obj in dossiers]).update(created_at=moment, lifecycle=DossierLifecycle.CANCELLED)
        Project.objects.filter(pk__in=[obj.pk for obj in projects]).update(created_at=moment, lifecycle=ProjectLifecycle.ARCHIVED)
        Journey.objects.filter(pk=journey.pk).update(created_at=moment)
        self.assertEqual(self.api.get(self.search).data["data"]["items"], [])
        rows = []
        for offset in (0, 2, 4):
            data = self.api.get(self.search, {"q": "Tie", "offset": offset, "limit": 2}).data["data"]
            self.assertEqual(data["page"]["count"], 5)
            self.assertEqual(data["page"]["has_more"], offset < 4)
            self.assertTrue(all(row["historical"] for row in data["items"]))
            rows.extend((row["source"]["kind"], row["source"]["id"]) for row in data["items"])
        expected = [("project", pk) for pk in sorted(str(obj.pk) for obj in projects)]
        expected += [("journey", str(journey.pk))]
        expected += [("dossier", pk) for pk in sorted(str(obj.pk) for obj in dossiers)]
        self.assertEqual(rows, expected)
        self.assertEqual(len(set(rows)), 5)
