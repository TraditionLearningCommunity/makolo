from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from accounts.models import User
from activities.models import Activity, ActivityStatus, ActivityVisibility, OccurrenceStatus
from activities.services import create_occurrence
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, grant_space_role, revoke_mandate
from commerce.models import Offer, OfferStatus
from domain_events.models import DomainEventOutbox
from organizations.models import Organization, SpaceArchetype


class SpaceActivityDraftTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="draftowner", password="x")
        self.operator = User.objects.create_user(username="draftoperator", password="x")
        self.space = Organization.objects.create(name="Atelier", slug="draft-space",created_by=self.owner,
            archetype=SpaceArchetype.GENERIC)
        grant_space_role(profile=self.owner,space=self.space,role=SystemRoleCode.SPACE_OWNER,granted_by=self.owner)
        self.activity = Activity.objects.create(title="Atelier durable",space=self.space,created_by=self.owner,
            status=ActivityStatus.DRAFT,visibility=ActivityVisibility.PRIVATE)
        self.api=APIClient()
        self.api.force_authenticate(self.owner)
        self.kwargs={"slug":self.space.slug,"activity_id":self.activity.pk}
        self.draft=reverse("organizations_api:workspace-work-activity-draft",kwargs=self.kwargs)
        self.publish=reverse("organizations_api:workspace-work-activity-publish",kwargs=self.kwargs)

    def revision(self):
        self.activity.refresh_from_db()
        return self.activity.updated_at.isoformat()

    def edit_payload(self, revision=None, **changes):
        return dict(title="Atelier modifié",short_description="Programme",description="Description",
            visibility="public", revision=revision or self.revision(),**{}) | changes

    def test_edit_stale_publish_and_replay_public_date_less(self):
        old=self.revision()
        anonymous=APIClient()
        public_detail=reverse("activities_api:detail",kwargs={"pk":self.activity.pk})
        self.assertEqual(anonymous.get(public_detail).status_code,404)
        r=self.api.patch(self.draft,self.edit_payload(old),format="json")
        self.assertEqual(r.status_code,200,r.data)
        new=r.data["activity"]["revision"]
        self.assertNotEqual(old,new)
        self.assertEqual(self.api.patch(self.draft,self.edit_payload(old,title="wrong"),format="json").status_code,409)
        self.assertEqual(self.api.post(self.publish,{"revision":old,"confirm":True},format="json").status_code,409)
        self.assertEqual(self.api.post(self.publish,{"revision":new,"confirm":False},format="json").status_code,400)
        r=self.api.post(self.publish,{"revision":new,"confirm":True},format="json")
        self.assertEqual(r.status_code,200,r.data)
        self.assertEqual(r.data["activity"]["status"],"published")
        self.assertFalse(r.data["activity"]["editable"])
        self.activity.refresh_from_db()
        self.assertEqual(self.activity.title,"Atelier modifié")
        self.assertEqual(self.activity.visibility, ActivityVisibility.PUBLIC)
        self.assertEqual(self.activity.occurrences.count(),0)
        self.assertEqual(anonymous.get(public_detail).status_code,200)
        self.assertEqual(self.api.post(self.publish,{"revision":new,"confirm":True},format="json").status_code,409)
        self.assertEqual(self.api.get(self.draft).data["activity"]["status"],"published")
        self.assertEqual(DomainEventOutbox.objects.filter(idempotency_key=f"activity:{self.activity.pk}:published").count(),1)

    def test_real_creation_then_prepare_publish_same_owner(self):
        for archetype in (SpaceArchetype.GENERIC,SpaceArchetype.COMMUNITY,SpaceArchetype.CREATIVE,SpaceArchetype.MEDIA):
            with self.subTest(archetype=archetype):
                self.space.archetype=archetype
                self.space.save(update_fields=["archetype","updated_at"])
                root=reverse("organizations_api:workspace-work-activity-create",kwargs={"slug":self.space.slug})
                created=self.api.post(root,{"title":"Nouvelle réalité","short_description":"","description":"",
                    "visibility":"public"},format="json")
                self.assertEqual(created.status_code,201,created.data)
                aid=created.data["activity"]["id"]
                kwargs={"slug":self.space.slug,"activity_id":aid}
                draft=reverse("organizations_api:workspace-work-activity-draft",kwargs=kwargs)
                publish=reverse("organizations_api:workspace-work-activity-publish",kwargs=kwargs)
                read=self.api.get(draft)
                self.assertEqual(read.status_code,200,read.data)
                edited=self.api.patch(draft,self.edit_payload(read.data["activity"]["revision"],title="Réalité saisie"),format="json")
                self.assertEqual(edited.status_code,200,edited.data)
                confirmed=self.api.post(publish,{"revision":edited.data["activity"]["revision"],"confirm":True},format="json")
                self.assertEqual(confirmed.status_code,200,confirmed.data)
                self.assertEqual(confirmed.data["activity"]["id"],aid)
                self.assertEqual(Activity.objects.get(pk=aid).status,ActivityStatus.PUBLISHED)
        self.assertEqual(Activity.objects.filter(space=self.space,status=ActivityStatus.PUBLISHED).count(),4)
        self.assertEqual(Activity.objects.filter(space=self.space).count(),5)

    def test_education_programme_and_session_draft_continue_from_owner(self):
        from uuid import uuid4
        from journeys.models import Journey
        from access.models import Access

        self.space.archetype = SpaceArchetype.EDUCATION
        self.space.save(update_fields=["archetype","updated_at"])
        create = reverse("organizations_api:workspace-work-g2-create", kwargs={"slug":self.space.slug})
        response = self.api.post(create, {
            "title":"Programme de comptabilité", "short_description":"", "description":"",
            "visibility":"public",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        aid = response.data["activity"]["id"]
        self.assertIsNone(response.data["service"])
        activity = Activity.objects.get(pk=aid)
        self.assertEqual(activity.status, ActivityStatus.DRAFT)
        kwargs = {"slug":self.space.slug, "activity_id":aid}
        work = reverse("organizations_api:workspace-work", kwargs={"slug":self.space.slug})
        selection = self.api.get(work, {"kind":"activity","id":aid})
        handoffs = {h["intent"]:h for h in selection.data["selection"]["owner_handoffs"]}
        self.assertIn("edit_activity_draft", handoffs)
        self.assertEqual(handoffs["prepare_occurrences"]["label"], "Préparer les sessions")
        self.client.force_login(self.owner)
        depth = reverse("organizations:space-work-depth-g2",
                        kwargs={"slug":self.space.slug,"kind":"activity","owner_id":aid})
        page = self.client.get(depth)
        self.assertContains(page, "Modifier le brouillon")
        self.assertContains(page, "Préparer les sessions")
        web_sessions = reverse("organizations:space-work-occurrences", kwargs=kwargs)
        self.assertContains(page, web_sessions)
        session_page = self.client.get(web_sessions)
        self.assertContains(session_page, "Sessions en préparation")
        self.assertContains(session_page, depth)
        self.assertContains(session_page, "Préparer une session")

        collection = reverse("organizations_api:workspace-work-occurrences", kwargs=kwargs)
        timing = {"creation_ref":str(uuid4()),"timing_kind":"date_only",
                  "timezone":"Africa/Lubumbashi","start_date":"2027-04-10"}
        prepared = self.api.post(collection, timing, format="json")
        self.assertEqual(prepared.status_code, 201, prepared.data)
        ident = prepared.data["id"]
        self.assertEqual(self.api.post(collection, timing, format="json").data["id"], ident)
        active_session = activity.occurrences.get(pk=ident)
        self.assertEqual(active_session.status, OccurrenceStatus.DRAFT)
        self.assertIsNone(active_session.start_at)
        self.assertFalse(active_session.live_enabled)
        self.assertEqual(self.api.get(collection).data["archetype"], SpaceArchetype.EDUCATION)
        self.assertContains(self.client.get(web_sessions), "Reprendre cette session")

        draft = reverse("organizations_api:workspace-work-activity-draft", kwargs=kwargs)
        read = self.api.get(draft)
        self.assertEqual(read.status_code, 200, read.data)
        updated = self.api.patch(draft, self.edit_payload(read.data["activity"]["revision"],
                                     title="Comptabilité 2027"), format="json")
        self.assertEqual(updated.status_code, 200, updated.data)
        publish_web = reverse("organizations:space-work-activity-draft", kwargs=kwargs)
        published = self.client.post(publish_web, {
            "action":"publish","revision":updated.data["activity"]["revision"],"confirm":"yes",
        })
        self.assertRedirects(published, depth+"?responsibility=all")
        activity.refresh_from_db(); active_session.refresh_from_db()
        self.assertEqual(activity.status, ActivityStatus.PUBLISHED)
        self.assertEqual(active_session.status, OccurrenceStatus.DRAFT)
        self.assertEqual(activity.occurrences.count(), 1)
        self.assertEqual(self.api.post(collection, timing, format="json").status_code, 404)
        self.assertEqual(Journey.objects.count(), 0)
        self.assertEqual(Access.objects.count(), 0)

    def test_commerce_parent_real_owner_publication_then_separate_offer_activation(self):
        from commerce.models import CommerceOrder, PaymentMode
        from journeys.models import Journey
        from payments.models import Payment

        self.space.archetype = SpaceArchetype.COMMERCE
        self.space.save(update_fields=["archetype", "updated_at"])
        create = reverse("organizations_api:workspace-work-activity-create", kwargs={"slug":self.space.slug})
        response = self.api.post(create, {
            "title": "Kits à préparer", "short_description": "", "description": "",
            "visibility": "public",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        aid = response.data["activity"]["id"]
        activity = Activity.objects.get(pk=aid)
        self.assertEqual(activity.status, ActivityStatus.DRAFT)
        kwargs = {"slug": self.space.slug, "activity_id": aid}
        draft = reverse("organizations_api:workspace-work-activity-draft", kwargs=kwargs)
        publish = reverse("organizations_api:workspace-work-activity-publish", kwargs=kwargs)
        work = reverse("organizations_api:workspace-work", kwargs={"slug": self.space.slug})
        selection = self.api.get(work, {"kind": "activity", "id": aid})
        intents = [h["intent"] for h in selection.data["selection"]["owner_handoffs"]]
        self.assertIn("edit_activity_draft", intents)
        self.assertNotIn("prepare_occurrences", intents)
        dates = reverse("organizations_api:workspace-work-occurrences", kwargs=kwargs)
        self.assertEqual(self.api.get(dates).status_code, 404)
        checkout = reverse("commerce_api:activity-checkout", kwargs={"activity_id": aid})
        guest = APIClient()
        self.assertEqual(guest.get(checkout).status_code, 404)

        self.client.force_login(self.owner)
        depth = reverse("organizations:space-work-depth-g3",
                        kwargs={"slug": self.space.slug,"kind": "activity","owner_id": aid})
        page = self.client.get(depth, {"responsibility": "all"})
        self.assertContains(page, "Modifier le brouillon")
        self.assertNotContains(page, "Créer une offre")
        offer_url = reverse("organizations_api:workspace-work-g3-offer-create", kwargs=kwargs)
        self.assertEqual(self.api.get(offer_url).status_code, 404)
        grant_activity_role(profile=self.owner, activity=activity,
                            role_code=SystemRoleCode.ACTIVITY_LOCAL_MANAGER,
                            granted_by=self.owner)
        offer_fields = {"name":"Kit", "description":"", "unit_price":"0.00",
                        "currency":"USD", "payment_mode":PaymentMode.NONE, "min_quantity":1}
        drafted_offer = self.api.post(offer_url, offer_fields, format="json")
        self.assertEqual(drafted_offer.status_code, 201, drafted_offer.data)
        oid = drafted_offer.data["offer"]["id"]
        offer = Offer.objects.get(pk=oid)
        self.assertEqual(offer.status, OfferStatus.DRAFT)

        read = self.api.get(draft)
        self.assertEqual(read.status_code, 200, read.data)
        self.assertEqual(read.data["archetype"], SpaceArchetype.COMMERCE)
        revision = read.data["activity"]["revision"]
        edited = self.api.patch(draft, self.edit_payload(revision, title="Kits scolaires"), format="json")
        self.assertEqual(edited.status_code, 200, edited.data)
        latest = edited.data["activity"]["revision"]
        self.assertEqual(self.api.post(publish, {"revision":revision,"confirm":True}, format="json").status_code, 409)
        web = reverse("organizations:space-work-activity-draft", kwargs=kwargs)
        self.assertContains(self.client.get(web), "Confirmer la publication")
        response = self.client.post(web, {"action":"publish","revision":latest,"confirm":"yes"})
        self.assertRedirects(response, depth + "?responsibility=all")
        activity.refresh_from_db(); offer.refresh_from_db()
        self.assertEqual(activity.status, ActivityStatus.PUBLISHED)
        self.assertEqual(activity.visibility, ActivityVisibility.PUBLIC)
        self.assertEqual(offer.status, OfferStatus.DRAFT)
        self.assertEqual(activity.occurrences.count(), 0)
        available = guest.get(checkout)
        self.assertEqual(available.status_code, 200, available.data)
        self.assertFalse(available.data["can_order"])
        self.assertEqual(available.data["offers"], [])
        self.assertEqual(DomainEventOutbox.objects.filter(idempotency_key=f"activity:{aid}:published").count(), 1)

        edit_offer_url = reverse("organizations_api:workspace-work-g3-offer-edit",
                                 kwargs={"slug":self.space.slug,"offer_id":oid})
        active = self.api.post(edit_offer_url, {**offer_fields, "status":OfferStatus.ACTIVE}, format="json")
        self.assertEqual(active.status_code, 200, active.data)
        available = guest.get(checkout)
        self.assertEqual(available.status_code, 200, available.data)
        self.assertTrue(available.data["can_order"])
        self.assertEqual([item["id"] for item in available.data["offers"]], [oid])
        self.assertEqual(CommerceOrder.objects.count(), 0)
        self.assertEqual(Journey.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)

    def test_commerce_parent_draft_does_not_grant_specialty_or_authority(self):
        self.space.archetype = SpaceArchetype.COMMERCE
        self.space.save(update_fields=["archetype", "updated_at"])
        self.api.force_authenticate(self.operator)
        self.assertEqual(self.api.get(self.draft).status_code, 404)
        mandate = grant_activity_role(profile=self.operator, activity=self.activity,
                                      role_code=SystemRoleCode.ACTIVITY_LOCAL_MANAGER,
                                      granted_by=self.owner)
        self.assertEqual(self.api.get(self.draft).status_code, 200)
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.api.post(self.publish, {"revision":self.revision(),"confirm":True}, format="json").status_code, 404)
        self.api.force_authenticate(self.owner)
        from services.models import ServiceDetails
        ServiceDetails.objects.create(activity=self.activity, service_kind="other")
        self.assertEqual(self.api.get(self.draft).status_code, 404)
        self.assertEqual(self.api.post(self.publish, {"revision":self.revision(),"confirm":True}, format="json").status_code, 404)
        self.activity.refresh_from_db()
        self.assertEqual(self.activity.status, ActivityStatus.DRAFT)

    def test_private_publication_does_not_promote_occurrence_offer_or_visibility(self):
        from datetime import date
        occurrence=create_occurrence(activity=self.activity, timezone="Africa/Lubumbashi",start_date=date(2027,3,9),timing_kind="date_only")
        offer=Offer.objects.create(activity=self.activity,occurrence=occurrence,name="Tarif en brouillon",status=OfferStatus.DRAFT)
        r=self.api.post(self.publish,{"revision":self.revision(),"confirm":True},format="json")
        self.assertEqual(r.status_code,200,r.data)
        occurrence.refresh_from_db(); offer.refresh_from_db(); self.activity.refresh_from_db()
        self.assertEqual(occurrence.status,OccurrenceStatus.DRAFT)
        self.assertFalse(occurrence.live_enabled)
        self.assertEqual(offer.status,OfferStatus.DRAFT)
        self.assertEqual(self.activity.visibility, ActivityVisibility.PRIVATE)
        self.assertEqual(APIClient().get(reverse("activities_api:detail",kwargs={"pk":self.activity.pk})).status_code,404)

    def test_other_space_mandate_and_revocation(self):
        other=Organization.objects.create(name="Autre",slug="draft-other",created_by=self.owner,archetype=SpaceArchetype.GENERIC)
        grant_space_role(profile=self.owner,space=other,role=SystemRoleCode.SPACE_OWNER,granted_by=self.owner)
        foreign=reverse("organizations_api:workspace-work-activity-draft",kwargs={"slug":other.slug,"activity_id":self.activity.pk})
        self.assertEqual(self.api.patch(foreign,self.edit_payload(),format="json").status_code,404)
        self.api.force_authenticate(self.operator)
        self.assertEqual(self.api.get(self.draft).status_code,404)
        mandate=grant_activity_role(profile=self.operator,activity=self.activity,role_code=SystemRoleCode.ACTIVITY_MANAGER,granted_by=self.owner)
        seen=self.api.get(self.draft)
        self.assertEqual(seen.status_code,200,seen.data)
        revoke_mandate(mandate=mandate,actor=self.owner)
        self.assertEqual(self.api.post(self.publish,{"revision":seen.data["activity"]["revision"],"confirm":True},format="json").status_code,404)
        self.activity.refresh_from_db()
        self.assertEqual(self.activity.status,ActivityStatus.DRAFT)

    def test_scope_specialty_and_fields(self):
        self.assertEqual(self.api.patch(self.draft,self.edit_payload(status="published"),format="json").status_code,400)
        self.assertEqual(self.api.post(self.publish,{"revision":self.revision(),"confirm":True,"visibility":"public"},format="json").status_code,400)
        self.space.archetype=SpaceArchetype.SERVICE_PROVIDER
        self.space.save(update_fields=["archetype","updated_at"])
        self.assertEqual(self.api.post(self.publish,{"revision":self.revision(),"confirm":True},format="json").status_code,404)
        # Education is now eligible only for a generic Programme. An existing
        # Service owner remains excluded even inside Education or Generic.
        from services.models import ServiceDetails
        ServiceDetails.objects.create(activity=self.activity,service_kind="other")
        for archetype in (SpaceArchetype.EDUCATION, SpaceArchetype.GENERIC):
            self.space.archetype=archetype
            self.space.save(update_fields=["archetype","updated_at"])
            self.assertEqual(self.api.post(self.publish,{"revision":self.revision(),"confirm":True},format="json").status_code,404)

    def test_all_four_eligible_grammars_and_web(self):
        for archetype in (SpaceArchetype.COMMUNITY,SpaceArchetype.CREATIVE,SpaceArchetype.MEDIA):
            self.space.archetype=archetype
            self.space.save(update_fields=["archetype","updated_at"])
            self.assertEqual(self.api.get(self.draft).status_code,200)
        self.space.archetype=SpaceArchetype.GENERIC
        self.space.save(update_fields=["archetype","updated_at"])
        root=reverse("organizations_api:workspace-work",kwargs={"slug":self.space.slug})
        r=self.api.get(root,{"kind":"activity","id":self.activity.pk})
        self.assertIn("edit_activity_draft",[h["intent"] for h in r.data["selection"]["owner_handoffs"]])
        self.client.force_login(self.owner)
        depth=reverse("organizations:space-work-depth",kwargs={"slug":self.space.slug,"kind":"activity","owner_id":self.activity.pk})
        self.assertContains(self.client.get(depth),"Modifier le brouillon")
        web=reverse("organizations:space-work-activity-draft",kwargs=self.kwargs)
        self.assertContains(self.client.get(web),"Confirmer la publication")
        self.assertEqual(self.client.post(web,self.edit_payload()).status_code,302)
        self.assertEqual(self.client.post(web,{"action":"publish","revision":self.revision(),"confirm":"yes"}).status_code,302)
        self.activity.refresh_from_db()
        self.assertEqual(self.activity.status,ActivityStatus.PUBLISHED)
