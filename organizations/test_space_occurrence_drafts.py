from uuid import uuid4
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from accounts.models import User
from activities.models import Activity, ActivityStatus, OccurrenceStatus
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, grant_space_role, revoke_mandate
from organizations.models import Organization, SpaceArchetype


class SpaceOccurrenceDraftTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="dateowner", password="x")
        self.operator = User.objects.create_user(username="dateoperator", password="x")
        self.space = Organization.objects.create(name="Atelier", slug="date-space", created_by=self.owner, archetype=SpaceArchetype.COMMUNITY)
        grant_space_role(profile=self.owner, space=self.space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        self.activity = Activity.objects.create(title="Projet", space=self.space, created_by=self.owner, status=ActivityStatus.DRAFT)
        self.api = APIClient()
        self.api.force_authenticate(self.owner)
        self.kwargs = dict(slug=self.space.slug, activity_id=self.activity.pk)
        self.collection = reverse("organizations_api:workspace-work-occurrences", kwargs=self.kwargs)
        self.payload = dict(creation_ref=str(uuid4()), timing_kind="date_only", timezone="Africa/Lubumbashi", start_date="2027-03-09")

    def test_create_replay_retime_and_cancel(self):
        r = self.api.post(self.collection, self.payload, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        ident = r.data["id"]
        self.assertEqual(self.api.post(self.collection, self.payload, format="json").data["id"], ident)
        self.assertEqual(self.activity.occurrences.count(), 1)
        occurrence = self.activity.occurrences.get(pk=ident)
        self.assertIsNone(occurrence.start_at)
        detail = reverse("organizations_api:workspace-work-occurrence-draft", kwargs={**self.kwargs, "pk": ident})
        payload = {k:v for k,v in self.payload.items() if k!="creation_ref"}
        payload["start_date"] = "2027-03-10"
        r = self.api.patch(detail, payload, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        occurrence.refresh_from_db()
        self.assertEqual(occurrence.start_date.isoformat(), "2027-03-10")
        self.assertIsNone(occurrence.start_at)
        self.assertEqual(self.api.post(self.collection, self.payload, format="json").status_code, 400)
        cancel = reverse("organizations_api:workspace-work-occurrence-cancel", kwargs={**self.kwargs, "pk":ident})
        for _ in range(2):
            self.assertEqual(self.api.post(cancel, {}, format="json").status_code, 200)
        occurrence.refresh_from_db()
        self.assertEqual(occurrence.status, OccurrenceStatus.CANCELLED)
        self.assertEqual(self.activity.occurrences.count(), 1)

    def test_mandate_and_revocation(self):
        self.api.force_authenticate(self.operator)
        self.assertEqual(self.api.get(self.collection).status_code, 404)
        mandate = grant_activity_role(profile=self.operator, activity=self.activity, role_code=SystemRoleCode.ACTIVITY_MANAGER, granted_by=self.owner)
        r = self.api.post(self.collection, self.payload, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.api.get(self.collection).status_code, 404)
        self.assertEqual(self.api.post(self.collection, self.payload, format="json").status_code, 404)

    def test_vertical_and_current_scope(self):
        self.space.archetype = SpaceArchetype.EDUCATION
        self.space.save(update_fields=["archetype", "updated_at"])
        # Education's generic Programme is eligible now, but a specialty
        # inside that Space remains outside the draft Occurrence adapter.
        from services.models import ServiceDetails
        specialty = Activity.objects.create(title="Prestation spécialisée", space=self.space,
                                            created_by=self.owner, status=ActivityStatus.DRAFT)
        ServiceDetails.objects.create(activity=specialty, service_kind="other")
        specialty_collection = reverse("organizations_api:workspace-work-occurrences",
                                       kwargs={"slug":self.space.slug,"activity_id":specialty.pk})
        self.assertEqual(self.api.post(specialty_collection, self.payload, format="json").status_code, 404)
        self.space.archetype = SpaceArchetype.TRANSPORT_OPERATOR
        self.space.save(update_fields=["archetype", "updated_at"])
        self.assertEqual(self.api.post(self.collection, self.payload, format="json").status_code, 404)
        self.space.archetype = SpaceArchetype.COMMUNITY
        self.space.save(update_fields=["archetype", "updated_at"])
        self.activity.status = ActivityStatus.PUBLISHED
        self.activity.save(update_fields=["status", "updated_at"])
        self.assertEqual(self.api.post(self.collection, self.payload, format="json").status_code, 404)

    def test_same_creation_ref_different_actor_is_not_same_request(self):
        first = self.api.post(self.collection, self.payload, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        grant_activity_role(profile=self.operator, activity=self.activity, role_code=SystemRoleCode.ACTIVITY_MANAGER, granted_by=self.owner)
        self.api.force_authenticate(self.operator)
        second = self.api.post(self.collection, self.payload, format="json")
        self.assertEqual(second.status_code, 201, second.data)
        self.assertNotEqual(first.data["id"], second.data["id"])
        self.assertEqual(self.activity.occurrences.count(), 2)

    def test_other_space_activity_and_occurrence_rejected(self):
        other = Organization.objects.create(name="Autre", slug="date-other", created_by=self.owner, archetype=SpaceArchetype.GENERIC)
        grant_space_role(profile=self.owner, space=other, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        other_activity = Activity.objects.create(title="Autre", space=other, created_by=self.owner, status=ActivityStatus.DRAFT)
        mismatch = reverse("organizations_api:workspace-work-occurrences", kwargs={"slug":self.space.slug,"activity_id":other_activity.pk})
        self.assertEqual(self.api.post(mismatch,self.payload,format="json").status_code,404)
        foreign = reverse("organizations_api:workspace-work-occurrences", kwargs={"slug":other.slug,"activity_id":other_activity.pk})
        r = self.api.post(foreign,self.payload,format="json")
        self.assertEqual(r.status_code,201,r.data)
        cross_cancel = reverse("organizations_api:workspace-work-occurrence-cancel",kwargs={**self.kwargs,"pk":r.data["id"]})
        self.assertIn(self.api.post(cross_cancel,{},format="json").status_code,(403,404))
        self.assertEqual(other_activity.occurrences.get().status,OccurrenceStatus.DRAFT)

    def test_generic_and_creative_media_use_same_owner(self):
        for archetype in (SpaceArchetype.GENERIC,SpaceArchetype.CREATIVE,SpaceArchetype.MEDIA):
            with self.subTest(archetype=archetype):
                self.space.archetype=archetype
                self.space.save(update_fields=["archetype","updated_at"])
                r=self.api.post(self.collection,{**self.payload,"creation_ref":str(uuid4())},format="json")
                self.assertEqual(r.status_code,201,r.data)
        self.assertEqual(self.activity.occurrences.count(),3)

    def test_handoff_and_web_form(self):
        root = reverse("organizations_api:workspace-work", kwargs={"slug":self.space.slug})
        r = self.api.get(root, {"kind":"activity","id":self.activity.pk})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn("prepare_occurrences", [x["intent"] for x in r.data["selection"]["owner_handoffs"]])
        self.client.force_login(self.owner)
        depth=reverse("organizations:space-work-depth", kwargs={"slug":self.space.slug,"kind":"activity","owner_id":self.activity.pk})
        self.assertContains(self.client.get(depth),"Préparer les dates")
        url=reverse("organizations:space-work-occurrence-new", kwargs=self.kwargs)
        self.assertContains(self.client.get(url),"creation_ref")
        r=self.client.post(url,self.payload)
        self.assertEqual(r.status_code,302)
        self.assertEqual(self.activity.occurrences.count(),1)
        r=self.client.get(r.url)
        self.assertContains(r,"Reprendre cette date")
