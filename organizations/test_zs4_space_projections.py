from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from activities.models import Activity, ActivityStatus
from journeys.models import Journey, JourneyStatus, WorkflowKind
from services.models import ServiceDetails, ServiceKind
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_activity_role, grant_space_role, revoke_mandate
from crm.canonical_models import Audience
from crm.models import CRMContact
from groups.models import Group, GroupMembership, GroupMembershipStatus
from organizations.models import (
    Organization,
    SpaceArchetype,
    Team,
    TeamMembership,
    TeamMembershipStatus,
)
from partners.models import Partner


class ZS4SpaceProjectionTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="zs4-owner", email="zs4-owner@test.local", password="x"
        )
        self.outsider = User.objects.create_user(
            username="zs4-outsider", email="zs4-outsider@test.local", password="x"
        )
        self.member = User.objects.create_user(
            username="zs4-member", email="zs4-member@test.local", password="x"
        )
        self.space = Organization.objects.create(
            name="ZS4 Space",
            slug="zs4-space",
            archetype=SpaceArchetype.COMMERCE,
            created_by=self.owner,
        )
        self.owner_mandate = grant_space_role(
            profile=self.owner,
            space=self.space,
            role=SystemRoleCode.SPACE_OWNER,
            granted_by=self.owner,
        )
        self.team = Team.objects.create(
            organization=self.space,
            name="Équipe principale",
            is_default=True,
            is_active=True,
        )
        self.owner_membership = TeamMembership.objects.create(
            team=self.team,
            user=self.owner,
            status=TeamMembershipStatus.ACTIVE,
        )
        self.member_membership = TeamMembership.objects.create(
            team=self.team,
            user=self.member,
            status=TeamMembershipStatus.ACTIVE,
        )
        self.client = APIClient()

    def test_authentication_and_outsider_minimal_disclosure(self):
        for suffix in ("us", "relationships", "pilot"):
            anonymous = self.client.get(
                f"/api/v1/organizations/workspaces/{self.space.slug}/{suffix}/"
            )
            self.assertIn(anonymous.status_code, {401, 403})

        self.client.force_authenticate(self.outsider)
        for suffix in ("us", "relationships", "pilot"):
            response = self.client.get(
                f"/api/v1/organizations/workspaces/{self.space.slug}/{suffix}/"
            )
            self.assertEqual(response.status_code, 404)

    def test_us_is_human_collective_projection_not_settings_dump(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/us/"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["identity"]["id"], str(self.space.pk))
        self.assertEqual(response.data["identity"]["name"], self.space.name)
        self.assertEqual(response.data["authority"]["scope"], "space")
        self.assertEqual(
            response.data["primary_role"]["code"], SystemRoleCode.SPACE_OWNER
        )
        self.assertEqual(response.data["team"]["active_members"], 2)
        self.assertEqual(response.data["team"]["visibility"], "visible")
        self.assertIn(
            SystemRoleCode.SPACE_OWNER,
            {item["code"] for item in response.data["team"]["role_options"]},
        )
        self.assertEqual(response.data["ownership"]["visibility"], "visible")
        self.assertIn("team", response.data["relationships"]["sections"])
        self.assertTrue(response.data["handoffs"].get("relationships"))
        self.assertTrue(response.data["capabilities"]["manage_team"])
        self.assertTrue(response.data["capabilities"]["manage_ownership"])
        self.assertEqual(
            response.data["handoffs"]["passport"],
            f"/space/{self.space.slug}/us/passport",
        )
        # The Space owner sees only actual institutional resources;
        # an empty library never becomes a fabricated document.
        self.assertEqual(response.data["resources"]["visibility"], "visible")
        self.assertEqual(response.data["resources"]["count"], 0)
        self.assertEqual(
            response.data["handoffs"]["resources"],
            f"/space/{self.space.slug}/us/resources",
        )
        self.assertEqual(len(response.data["ownership"]["items"]), 1)
        self.assertNotIn("permissions", response.data)
        self.assertNotIn("subscription_id", response.data)

    def test_n3_authority_is_current_private_and_root_remains_minimal(self):
        url = f"/api/v1/organizations/workspaces/{self.space.slug}/us/authority/"
        self.client.force_authenticate(self.owner)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(response.data["space_id"], str(self.space.pk))
        rows = response.data["mandates"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["key"], f"mandate:{self.owner_mandate.pk}")
        self.assertEqual(rows[0]["role"]["code"], SystemRoleCode.SPACE_OWNER)
        self.assertEqual(rows[0]["scope"]["kind"], "space")
        self.assertEqual(rows[0]["scope"]["target"], self.space.name)
        self.assertTrue(rows[0]["permissions"])
        self.assertTrue(all(item["label"] for item in rows[0]["permissions"]))
        self.assertNotIn("team", response.data)
        self.assertNotIn("profile", response.data)

        root = self.client.get(f"/api/v1/organizations/workspaces/{self.space.slug}/us/")
        self.assertNotIn("mandates", root.data)
        self.assertNotIn("permissions", root.data)
        self.assertEqual(
            root.data["handoffs"]["authority"],
            f"/space/{self.space.slug}/us/authority",
        )

    def test_n3_authority_rejects_membership_only_platform_and_outsider(self):
        url = f"/api/v1/organizations/workspaces/{self.space.slug}/us/authority/"
        self.assertIn(self.client.get(url).status_code, {401, 403})
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get(url).status_code, 404)
        grant_platform_role(
            profile=self.outsider,
            role=SystemRoleCode.PLATFORM_ADMIN,
            granted_by=self.owner,
        )
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_n3_authority_activity_limited_scope_and_revocation(self):
        activity = Activity.objects.create(
            title="Départ local",
            slug="n3-authority-local",
            created_by=self.owner,
            space=self.space,
        )
        scoped = User.objects.create_user(
            username="zs4-authority-local", email="zs4-authority@test.local", password="x"
        )
        mandate = grant_activity_role(
            profile=scoped,
            activity=activity,
            role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER,
            granted_by=self.owner,
        )
        url = f"/api/v1/organizations/workspaces/{self.space.slug}/us/authority/"
        self.client.force_authenticate(scoped)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data["mandates"]), 1)
        self.assertEqual(response.data["mandates"][0]["scope"]["kind"], "activity")
        self.assertEqual(response.data["mandates"][0]["scope"]["target"], activity.title)
        self.assertNotIn("contact_email", str(response.data))
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_n3_authority_respects_mandate_effective_dates(self):
        url = f"/api/v1/organizations/workspaces/{self.space.slug}/us/authority/"
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.get(url).status_code, 200)

        self.owner_mandate.valid_from = timezone.now() + timedelta(days=1)
        self.owner_mandate.save(update_fields=["valid_from"])
        self.assertEqual(self.client.get(url).status_code, 404)

        self.owner_mandate.valid_from = None
        self.owner_mandate.valid_until = timezone.now() - timedelta(minutes=1)
        self.owner_mandate.save(update_fields=["valid_from", "valid_until"])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_space_mandate_without_team_management_cannot_read_team_size(self):
        viewer = User.objects.create_user(
            username="zs4-marketing", email="zs4-marketing@test.local", password="x"
        )
        grant_space_role(
            profile=viewer,
            space=self.space,
            role=SystemRoleCode.MARKETING,
            granted_by=self.owner,
        )
        self.client.force_authenticate(viewer)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/us/"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["authority"]["scope"], "space")
        self.assertEqual(
            response.data["primary_role"]["code"], SystemRoleCode.MARKETING
        )
        self.assertEqual(response.data["team"]["visibility"], "restricted")
        self.assertIsNone(response.data["team"]["active_members"])
        self.assertEqual(response.data["team"]["items"], [])
        self.assertNotIn("team", response.data["handoffs"])

    def test_team_membership_alone_never_opens_zs4(self):
        self.client.force_authenticate(self.member)
        for suffix in ("us", "relationships", "pilot"):
            response = self.client.get(
                f"/api/v1/organizations/workspaces/{self.space.slug}/{suffix}/"
            )
            self.assertEqual(response.status_code, 404)

    def test_activity_only_authority_is_strictly_limited(self):
        activity = Activity.objects.create(
            title="Départ ZS4",
            slug="depart-zs4",
            created_by=self.owner,
            space=self.space,
        )
        scoped = User.objects.create_user(
            username="zs4-scoped", email="zs4-scoped@test.local", password="x"
        )
        grant_activity_role(
            profile=scoped,
            activity=activity,
            role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER,
            granted_by=self.owner,
        )
        self.client.force_authenticate(scoped)

        us = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/us/"
        )
        self.assertEqual(us.status_code, 200, us.data)
        self.assertEqual(us.data["authority"]["scope"], "activity_limited")
        self.assertIsNone(us.data["primary_role"])
        self.assertEqual(us.data["team"]["items"], [])
        self.assertEqual(us.data["team"]["visibility"], "restricted")
        self.assertIsNone(us.data["team"]["active_members"])
        self.assertEqual(us.data["team"]["role_options"], [])
        self.assertEqual(us.data["relationships"]["sections"], {})
        self.assertNotIn("relationships", us.data["handoffs"])
        self.assertNotIn("passport", us.data["handoffs"])
        self.assertNotIn("resources", us.data["handoffs"])
        self.assertEqual(us.data["ownership"]["items"], [])
        self.assertNotIn("contact_email", us.data["identity"])

        relations = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/relationships/"
        )
        self.assertEqual(relations.status_code, 200, relations.data)
        self.assertEqual(relations.data["sections"], {})

        pilot = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/pilot/"
        )
        self.assertEqual(pilot.status_code, 200, pilot.data)
        self.assertEqual(pilot.data["sections"], {})
        self.assertFalse(pilot.data["capabilities"]["view_analytics"])

    def test_relationships_keep_owner_types_and_same_profile_provenance(self):
        group = Group.objects.create(
            name="Clients premium",
            slug="clients-premium",
            space=self.space,
            created_by=self.owner,
        )
        GroupMembership.objects.create(
            group=group,
            profile=self.member,
            status=GroupMembershipStatus.ACTIVE,
        )
        contact = CRMContact.objects.create(
            organization=self.space,
            user=self.member,
            email=self.member.email,
            name="Membre CRM",
        )
        Audience.objects.create(
            organization=self.space,
            name="Public actif",
            created_by=self.owner,
        )
        partner = Partner.objects.create(
            organization=self.space,
            user=self.member,
            name="Partenaire ZS4",
            created_by=self.owner,
        )

        self.client.force_authenticate(self.owner)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/relationships/"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["label"], "Clients & relations")
        self.assertEqual(
            {
                "team",
                "groups",
                "crm_contacts",
                "audiences",
                "partners",
            },
            set(response.data["sections"]),
        )
        self.assertEqual(
            response.data["sections"]["crm_contacts"]["items"][0]["id"],
            str(contact.pk),
        )
        self.assertEqual(
            response.data["sections"]["partners"]["items"][0]["id"],
            str(partner.pk),
        )
        self.assertEqual(
            response.data["sections"]["crm_contacts"]["items"][0]["profile"]["id"],
            str(self.member.pk),
        )
        self.assertEqual(
            response.data["sections"]["partners"]["items"][0]["profile"]["id"],
            str(self.member.pk),
        )
        crm_row = response.data["sections"]["crm_contacts"]["items"][0]
        self.assertNotIn("email", crm_row)
        self.assertNotIn("phone", crm_row)
        self.assertNotIn("marketing_consent", crm_row)

        # Owner handoff remains an explicit collective read, even when the
        # same viewer also has a separate personal partner identity.
        partner_section = response.data["sections"]["partners"]
        deep_link = partner_section["links"]["deep"]
        self.assertEqual(
            deep_link,
            f"/api/v1/partners/partners/?organization={self.space.pk}&scope=space",
        )
        self.assertEqual(partner_section["items"][0]["links"]["owner_api"], deep_link)
        owner_rows = self.client.get(deep_link)
        self.assertEqual(owner_rows.status_code, 200)
        self.assertEqual([row["id"] for row in owner_rows.data], [str(partner.pk)])

        # Being Team + Group + CRM + Partner still does not create Space authority.
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.get(deep_link).status_code, 404)
        personal_link = deep_link.replace("&scope=space", "")
        personal_rows = self.client.get(personal_link)
        self.assertEqual(personal_rows.status_code, 200)
        self.assertEqual([row["id"] for row in personal_rows.data], [str(partner.pk)])
        denied = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/relationships/"
        )
        self.assertEqual(denied.status_code, 404)

    def test_creator_provenance_is_not_owner_authority(self):
        provenance_only = Organization.objects.create(
            name="ZS4 provenance",
            slug="zs4-provenance",
            created_by=self.outsider,
        )
        grant_space_role(
            profile=self.owner,
            space=provenance_only,
            role=SystemRoleCode.SPACE_OWNER,
            granted_by=self.owner,
        )
        self.client.force_authenticate(self.outsider)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{provenance_only.slug}/us/"
        )
        self.assertEqual(response.status_code, 404)

    def test_marketing_analytics_never_inherits_financial_visibility(self):
        marketing = User.objects.create_user(
            username="zs4-marketing", email="zs4-marketing@test.local", password="x"
        )
        grant_space_role(
            profile=marketing,
            space=self.space,
            role=SystemRoleCode.MARKETING,
            granted_by=self.owner,
        )
        self.client.force_authenticate(marketing)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/pilot/"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["capabilities"]["view_analytics"])
        self.assertFalse(response.data["capabilities"]["view_financials"])
        self.assertEqual(response.data["sections"]["analytics"]["money"], [])

    def test_relationship_language_consumes_all_eight_archetypes(self):
        expected = {
            SpaceArchetype.GENERIC: "Personnes & relations",
            SpaceArchetype.CREATIVE: "Publics & partenaires",
            SpaceArchetype.MEDIA: "Publics & partenaires",
            SpaceArchetype.EDUCATION: "Groupes, personnes & partenaires",
            SpaceArchetype.COMMERCE: "Clients & relations",
            SpaceArchetype.SERVICE_PROVIDER: "Clients & partenaires",
            SpaceArchetype.TRANSPORT_OPERATOR: "Relations",
            SpaceArchetype.COMMUNITY: "Communauté & partenaires",
        }
        for index, (archetype, label) in enumerate(expected.items()):
            space = Organization.objects.create(
                name=f"ZS4 Archetype {index}",
                slug=f"zs4-archetype-{index}",
                archetype=archetype,
                created_by=self.owner,
            )
            grant_space_role(
                profile=self.owner,
                space=space,
                role=SystemRoleCode.SPACE_OWNER,
                granted_by=self.owner,
            )
            self.client.force_authenticate(self.owner)
            response = self.client.get(
                f"/api/v1/organizations/workspaces/{space.slug}/relationships/"
            )
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["label"], label)

    def test_pilot_preserves_zero_and_insufficient_data_without_fake_signal(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/pilot/"
        )
        self.assertEqual(response.status_code, 200, response.data)
        analytics = response.data["sections"]["analytics"]
        self.assertEqual(analytics["state"], "insufficient_data")
        events = next(
            row for row in analytics["metrics"] if row["key"] == "events_count"
        )
        self.assertEqual(events["state"], "known")
        self.assertEqual(events["value"], 0)
        attendance = next(
            row for row in analytics["metrics"] if row["key"] == "attendance_percent"
        )
        self.assertEqual(attendance["state"], "insufficient_data")
        self.assertIsNone(attendance["value"])
        self.assertEqual(response.data["signals"], [])
        self.assertNotIn("health_score", response.data)
        self.assertNotIn("performance_score", response.data)

    def test_platform_authority_does_not_open_space_pilot(self):
        platform = User.objects.create_user(
            username="zs4-platform", email="zs4-platform@test.local", password="x"
        )
        grant_platform_role(
            profile=platform,
            role=SystemRoleCode.PLATFORM_ADMIN,
            granted_by=platform,
        )
        self.client.force_authenticate(platform)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/pilot/"
        )
        self.assertEqual(response.status_code, 404)

    def test_read_capability_is_not_authorization_token(self):
        admin = User.objects.create_user(
            username="zs4-admin", email="zs4-admin@test.local", password="x"
        )
        mandate = grant_space_role(
            profile=admin,
            space=self.space,
            role=SystemRoleCode.SPACE_ADMIN,
            granted_by=self.owner,
        )
        self.client.force_authenticate(admin)
        projection = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/us/"
        )
        self.assertEqual(projection.status_code, 200, projection.data)
        self.assertTrue(projection.data["capabilities"]["manage_team"])

        revoke_mandate(mandate=mandate, actor=self.owner)
        mutation = self.client.post(
            f"/api/v1/organizations/workspaces/{self.space.slug}/team/",
            {"email": "new-team@test.local", "role": SystemRoleCode.FINANCE},
            format="json",
        )
        self.assertEqual(mutation.status_code, 404)

    def test_search_finds_owner_results_beyond_preview_and_preserves_relations(self):
        for index in range(14):
            CRMContact.objects.create(
                organization=self.space,
                name=f"Contact {index:02d}",
                email=f"search-{index}@test.local",
            )
        self.client.force_authenticate(self.owner)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/relationships/",
            {"q": "Contact 13"},
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["search"]["state"], "results")
        self.assertEqual(len(response.data["search"]["items"]), 1)
        self.assertEqual(response.data["search"]["items"][0]["identity"], "Contact 13")
        self.assertEqual(response.data["search"]["items"][0]["owner"], "crm")
        self.assertEqual(len(response.data["sections"]["crm_contacts"]["items"]), 12)

    def test_search_is_permission_first_and_no_match_is_not_nonexistence(self):
        CRMContact.objects.create(
            organization=self.space,
            name="Contact Secret",
            email="search-secret@test.local",
        )
        activity = Activity.objects.create(
            title="Only Activity",
            slug="search-only-activity",
            created_by=self.owner,
            space=self.space,
        )
        scoped = User.objects.create_user(
            username="scoped-search", email="scoped-search@test.local", password="x"
        )
        grant_activity_role(
            profile=scoped,
            activity=activity,
            role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER,
            granted_by=self.owner,
        )
        self.client.force_authenticate(scoped)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/relationships/",
            {"q": "Secret"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["sections"], {})
        self.assertEqual(response.data["search"]["state"], "no_match")
        self.assertEqual(response.data["search"]["items"], [])
        self.assertIsNone(response.data["selection"])

        self.client.force_authenticate(self.owner)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/relationships/",
            {"q": "nobody"},
        )
        self.assertEqual(response.data["search"]["state"], "no_match")

    def test_relation_selection_revalidates_space_and_owner(self):
        contact = CRMContact.objects.create(
            organization=self.space,
            name="Contact choisi",
            email="chosen@test.local",
        )
        foreign = Organization.objects.create(
            name="Autre Space",
            slug="other-zs4-selection",
            created_by=self.owner,
        )
        CRMContact.objects.create(
            organization=foreign,
            name="Contact ailleurs",
            email="chosen-foreign@test.local",
        )
        self.client.force_authenticate(self.owner)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/relationships/",
            {"kind": "crm_contact", "id": str(contact.pk)},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["selection"]["id"], str(contact.pk))
        self.assertNotIn("email", response.data["selection"])
        self.assertNotIn("phone", response.data["selection"])
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/relationships/",
            {"kind": "crm_contact", "id": "00000000-0000-0000-0000-000000000000"},
        )
        self.assertIsNone(response.data["selection"])

    def test_pilot_covers_service_without_event_and_excludes_other_spaces(self):
        service = Activity.objects.create(
            title="Prestation visible", space=self.space, created_by=self.owner,
            status=ActivityStatus.PUBLISHED,
        )
        ServiceDetails.objects.create(activity=service, service_kind=ServiceKind.OTHER)
        Journey.objects.create(
            activity=service, initiated_by=self.member, beneficiary=self.member,
            workflow=WorkflowKind.SERVICE, status=JourneyStatus.FULFILLED,
        )
        foreign = Organization.objects.create(
            name="Other services", created_by=self.owner,
        )
        foreign_activity = Activity.objects.create(
            title="Prestation étrangère", space=foreign, created_by=self.owner,
        )
        ServiceDetails.objects.create(
            activity=foreign_activity, service_kind=ServiceKind.OTHER,
        )
        grant_space_role(
            profile=self.owner, space=foreign, role=SystemRoleCode.SPACE_OWNER,
            granted_by=self.owner,
        )

        self.client.force_authenticate(self.owner)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/pilot/"
        )
        self.assertEqual(response.status_code, 200, response.data)
        analytics = response.data["sections"]["analytics"]
        self.assertEqual(analytics["state"], "known")
        self.assertEqual(analytics["activity_coverage"], {"kind": "all_space_activities"})
        counts = {metric["key"]: metric["value"] for metric in analytics["activity_metrics"]}
        self.assertEqual(counts["activities_count"], 1)
        self.assertEqual(counts["activities_published"], 1)
        self.assertEqual(counts["services_count"], 1)
        self.assertEqual(counts["service_journeys_count"], 1)
        self.assertEqual(counts["service_journeys_fulfilled"], 1)
        self.assertEqual(analytics["signals"], [])
        self.assertEqual(analytics["metrics"][0]["value"], 0)
        self.assertEqual(analytics["coverage"], {
            "kind": "latest_visible_events", "limit": 40,
            "state": "complete", "observed_count": 0,
        })
        self.assertEqual(analytics["observed_events"], {"state": "known", "items": []})
        self.assertNotIn("Prestation étrangère", str(analytics))
        self.assertNotIn(self.member.email, str(analytics))

        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/pilot/"
        ).status_code, 404)

    def test_pilot_owner_distinguishes_exactly_forty_from_a_partial_cohort(self):
        from events.models import Event, EventStatus, EventVisibility
        from analytics_app.services import build_portfolio_analytics
        now = timezone.now()
        foreign = Organization.objects.create(
            name="Space non inclus dans la mesure", created_by=self.owner,
        )
        grant_space_role(profile=self.owner, space=foreign,
                         role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)

        def event(space, title, days):
            return Event.objects.create(
                organizer=self.owner, organization=space, title=title,
                status=EventStatus.PUBLISHED, visibility=EventVisibility.PUBLIC,
                start_at=now + timedelta(days=days),
                end_at=now + timedelta(days=days, hours=2), capacity=10,
            )

        fixture = [event(self.space, f"Date {n:02}", n + 1) for n in range(40)]
        event(foreign, "Événement externe récent", 60)
        path = f"/api/v1/organizations/workspaces/{self.space.slug}/pilot/"
        self.client.force_authenticate(self.owner)
        covered = self.client.get(path).data["sections"]["analytics"]
        self.assertEqual(covered["coverage"], {
            "kind": "latest_visible_events", "limit": 40,
            "state": "complete", "observed_count": 40,
        })
        rows = covered["observed_events"]
        self.assertEqual(rows["state"], "known")
        self.assertEqual([row["id"] for row in rows["items"]],
                         [str(item.pk) for item in reversed(fixture)])
        older = event(self.space, "Événement hors aperçu", -1)
        partial = self.client.get(path).data["sections"]["analytics"]
        self.assertEqual(partial["coverage"], {
            "kind": "latest_visible_events", "limit": 40,
            "state": "partial", "observed_count": 40,
        })
        self.assertEqual(partial["observed_events"], rows)
        self.assertEqual(partial["metrics"][0]["value"], 40)
        self.assertNotIn(str(older.pk), str(partial["observed_events"]))
        self.assertNotIn("Événement externe récent", str(partial))
        self.assertEqual(build_portfolio_analytics(
            self.owner, organization=self.space,
        )["event_coverage"], partial["coverage"])

    def test_pilot_observed_waitlist_signal_preserves_provenance(self):
        from unittest.mock import patch

        analytics = {
            "events_count": 2,
            "published_count": 2,
            "upcoming_count": 1,
            "active_tickets": 0,
            "used_tickets": 0,
            "confirmed_orders": 0,
            "waitlist_waiting": 3,
            "attendance_percent": None,
            "money_totals": [],
            "generated_at": "2026-10-08T00:00:00Z",
        }
        self.client.force_authenticate(self.owner)
        with patch(
            "organizations.api.space_pilot_projection.build_portfolio_analytics",
            return_value=analytics,
        ):
            response = self.client.get(
                f"/api/v1/organizations/workspaces/{self.space.slug}/pilot/"
            )
        self.assertEqual(response.status_code, 200, response.data)
        signals = response.data["signals"]
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0]["kind"], "observed")
        self.assertEqual(signals[0]["evidence"]["metric_key"], "waitlist_waiting")
        self.assertEqual(signals[0]["evidence"]["value"], 3)
        self.assertEqual(signals[0]["owner"], "Analytics")
        self.assertEqual(signals[0]["coverage"]["limit"], 40)
        self.assertEqual(signals[0]["contributors"], {"state": "unavailable", "items": []})
        self.assertNotIn("forecast", signals[0])
        self.assertNotIn("trend", signals[0])
        self.assertNotIn("score", response.data)

    def test_pilot_waitlist_contributors_reconcile_and_work_handoff_is_separate(self):
        from events.models import Event, EventStatus, EventVisibility
        from tickets.models import TicketType, TicketWaitlistEntry, WaitlistStatus
        from unittest.mock import patch

        now = timezone.now()
        foreign = Organization.objects.create(name="Étranger", slug="pilot-foreign", created_by=self.owner)
        grant_space_role(profile=self.owner, space=foreign, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)

        def create_event(space, title, users):
            event = Event.objects.create(
                organizer=self.owner, organization=space, title=title,
                status=EventStatus.PUBLISHED, visibility=EventVisibility.PUBLIC,
                start_at=now + timedelta(days=10),
                end_at=now + timedelta(days=10, hours=2), capacity=10,
            )
            ticket = TicketType.objects.create(event=event, name="Places", price=0,
                currency="USD", quantity_total=10)
            for user in users:
                TicketWaitlistEntry.objects.create(ticket_type=ticket, user=user,
                    requested_quantity=1, status=WaitlistStatus.WAITING)
            return event

        first = create_event(self.space, "Événement A", [self.owner, self.member])
        second = create_event(self.space, "Événement B", [self.outsider])
        create_event(foreign, "Événement étranger", [self.owner])
        path = f"/api/v1/organizations/workspaces/{self.space.slug}/pilot/"
        work = f"/api/v1/organizations/workspaces/{self.space.slug}/work/"
        self.client.force_authenticate(self.owner)
        payload = self.client.get(path).data
        signal = payload["signals"][0]
        contributors = signal["contributors"]
        observed_rows = payload["sections"]["analytics"]["observed_events"]
        self.assertEqual(observed_rows["state"], "known")
        self.assertEqual(sum(row["waitlist_waiting"] for row in observed_rows["items"]), 3)
        self.assertTrue(all("money_totals" not in row for row in observed_rows["items"]))
        self.assertNotIn(self.member.email, str(observed_rows))
        self.assertNotIn(str(self.member.pk), str(observed_rows))
        self.assertEqual(signal["evidence"]["value"], 3)
        self.assertEqual(contributors["state"], "known")
        self.assertEqual(sum(row["waiting_requests"] for row in contributors["items"]), 3)
        by_id = {row["id"]: row for row in contributors["items"]}
        self.assertEqual(set(by_id), {str(first.pk), str(second.pk)})
        self.assertEqual(by_id[str(first.pk)]["waiting_requests"], 2)
        self.assertEqual(by_id[str(first.pk)]["work_ref"]["id"], str(first.activity_id))
        self.assertNotIn(self.member.email, str(contributors))
        self.assertNotIn(str(self.member.pk), str(contributors))
        self.assertNotIn("Événement étranger", str(contributors))
        selection = self.client.get(work, {"kind": "activity", "id": first.activity_id})
        self.assertEqual(selection.status_code, 200, selection.data)
        self.assertEqual(selection.data["selection"]["source"]["id"], str(first.activity_id))

        from analytics_app.services import build_portfolio_analytics
        observed = build_portfolio_analytics(self.owner, organization=self.space)
        observed["event_cards"] = [card for card in observed["event_cards"] if card["event"].pk == first.pk]
        with patch("organizations.api.space_pilot_projection.build_portfolio_analytics", return_value=observed):
            partial = self.client.get(path).data["signals"][0]["contributors"]
        self.assertEqual(partial["state"], "partial")
        self.assertEqual(sum(row["waiting_requests"] for row in partial["items"]), 2)

        finance = User.objects.create_user(username="pilot-only-finance")
        mandate = grant_space_role(profile=finance, space=self.space,
            role=SystemRoleCode.FINANCE, granted_by=self.owner)
        self.client.force_authenticate(finance)
        visible = self.client.get(path)
        self.assertEqual(visible.status_code, 200)
        self.assertTrue(visible.data["signals"][0]["contributors"]["items"])
        self.assertTrue(all("work_ref" not in row for row in visible.data["signals"][0]["contributors"]["items"]))
        self.assertTrue(all("work_ref" not in row for row in
                            visible.data["sections"]["analytics"]["observed_events"]["items"]))
        self.assertEqual(self.client.get(work, {"kind": "activity", "id": first.activity_id}).status_code, 404)
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.client.get(path).status_code, 404)

    def test_team_search_does_not_return_other_members_from_same_team(self):
        self.owner.first_name = "Alice"
        self.owner.save(update_fields=["first_name"])
        self.member.first_name = "Bob"
        self.member.save(update_fields=["first_name"])
        self.client.force_authenticate(self.owner)
        response = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/relationships/",
            {"q": "Alice"},
        )
        self.assertEqual(response.status_code, 200, response.data)
        members = [
            row for row in response.data["search"]["items"]
            if row["kind"] == "team_member"
        ]
        self.assertEqual(len(members), 1)
        self.assertEqual(members[0]["profile"]["id"], str(self.owner.pk))
        selected = self.client.get(
            f"/api/v1/organizations/workspaces/{self.space.slug}/relationships/",
            {"kind": "team_member", "id": str(self.member_membership.pk)},
        )
        self.assertEqual(selected.status_code, 200, selected.data)
        self.assertEqual(
            selected.data["selection"]["profile"]["id"], str(self.member.pk)
        )
