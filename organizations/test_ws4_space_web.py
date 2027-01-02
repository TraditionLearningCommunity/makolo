import re
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from accounts.models import User, UserProfile
from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_activity_role, grant_space_role
from crm.models import CRMContact
from groups.models import Group
from intelligence.capabilities import IntelligenceCapability
from intelligence.models import (
    IntelligenceRoute,
    ProviderConnection,
    ProviderCredential,
    ProviderHealth,
    ProviderProtocol,
    ProviderScope,
)
from organizations.models import (
    Organization,
    SpaceArchetype,
    Team,
    TeamMembership,
    TeamMembershipStatus,
)
from partners.models import Partner


class WS4SpaceWebTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="ws4-owner", email="ws4-owner@test.local", password="x"
        )
        self.member = User.objects.create_user(
            username="ws4-member", email="ws4-member@test.local", password="x"
        )
        self.space = Organization.objects.create(
            name="WS4 Mulykap",
            slug="ws4-mulykap",
            archetype=SpaceArchetype.COMMERCE,
            description="Transport et services collectifs.",
            created_by=self.owner,
        )
        grant_space_role(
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
        TeamMembership.objects.create(
            team=self.team,
            user=self.owner,
            status=TeamMembershipStatus.ACTIVE,
        )
        TeamMembership.objects.create(
            team=self.team,
            user=self.member,
            status=TeamMembershipStatus.ACTIVE,
        )

    def url(self, name, space=None, **query):
        target = space or self.space
        url = reverse(name, kwargs={"slug": target.slug})
        if query:
            from urllib.parse import urlencode

            return f"{url}?{urlencode(query)}"
        return url

    def test_us_is_collective_first_and_settings_remains_secondary(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.url("organizations:space-us"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Qui sommes-nous, avec qui fonctionnons-nous et comment sommes-nous organisés ?",
        )
        self.assertContains(response, self.space.name)
        self.assertContains(response, "Notre équipe")
        self.assertContains(response, '<strong class="mk-ws4-count">2</strong>', html=True)
        self.assertContains(response, "Ma place dans cet Espace")
        self.assertContains(response, "Comprendre mes autorisations")
        self.assertContains(response, "Notre gouvernance")
        self.assertContains(response, "Notre Passeport")
        self.assertNotContains(response, "Passeport de cet Espace")
        self.assertContains(response, 'class="mk-identity-passport-gateway"')
        self.assertContains(response, 'class="mk-identity-passport-action"')
        self.assertContains(
            response,
            reverse("sharing:passport-space", kwargs={"slug": self.space.slug}),
        )
        self.assertIn("team", response.context["projection"]["relationships"]["sections"])
        self.assertContains(response, "Explorer ces relations")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        mandate = next(
            row for row in response.context["projection"]["responsibilities"]["items"]
            if not row.get("combined")
        )
        from urllib.parse import quote

        self.assertContains(
            response,
            f"?responsibility={quote(mandate['key'], safe='')}",
        )
        self.assertContains(response, "Faits de vérification")
        self.assertContains(response, "Nos relations")
        self.assertNotContains(response, "Au moins 4 relations dans cet aperçu")
        self.assertContains(response, "Paramètres de l’Espace")
        self.assertContains(response, "Connexions")
        self.assertEqual(
            response.context["projection"]["handoffs"]["team"],
            f"/space/{self.space.slug}/us/team",
        )
        html = response.content.decode().lower()
        self.assertNotIn("permissions", html)
        self.assertNotIn("health score", html)
        self.assertNotIn("performance score", html)

    def test_nous_compact_layout_uses_owner_links_without_new_business_route(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.url("organizations:space-us"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-space-us-root')
        self.assertContains(response, 'data-us-territories')
        self.assertContains(response, 'data-us-layout="list"')
        self.assertContains(response, 'data-us-layout-choice="list"')
        self.assertContains(response, 'data-us-layout-choice="grid"')
        self.assertContains(response, 'aria-pressed="false"')
        self.assertContains(response, 'css/space-us-n1.css')
        self.assertContains(response, 'js/space-us-layout.js')
        self.assertContains(response, "Notre espace")
        self.assertContains(response, self.url("organizations:space-us"))
        self.assertNotContains(response, 'data-us-layout-choice="objectives"')
        self.assertEqual(response["Cache-Control"], "private, no-store")

    def test_nous_web_does_not_disclose_stale_institution_rows(self):
        self.client.force_login(self.owner)
        initial = self.client.get(self.url("organizations:space-us"))
        projection = initial.context["projection"]
        projection["team"]["visibility"] = "unavailable"
        projection["team"]["items"] = [
            {"profile": {"name": "NEVER_SHOW_TEAM_MEMBER"}}
        ]
        projection["ownership"]["visibility"] = "restricted"
        projection["ownership"]["items"] = [
            {
                "profile": {"name": "NEVER_SHOW_OWNER"},
                "responsibility": {"label": "Owner"},
            }
        ]
        projection["relationships"]["visibility"] = "restricted"
        projection["relationships"]["sections"] = {
            "partners": {
                "items": [{"name": "NEVER_SHOW_RELATION"}],
                "has_more": False,
            }
        }
        with patch(
            "organizations.space_web_views.build_space_us_projection",
            return_value=projection,
        ):
            response = self.client.get(self.url("organizations:space-us"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "NEVER_SHOW_TEAM_MEMBER")
        self.assertNotContains(response, "NEVER_SHOW_OWNER")
        self.assertNotContains(response, "NEVER_SHOW_RELATION")
        self.assertContains(response, "Les détails de l’équipe ne sont pas accessibles.")

    def test_n3_authority_web_revalidates_selection_without_disclosing_n1(self):
        self.client.force_login(self.owner)
        root = self.client.get(self.url("organizations:space-us"))
        self.assertContains(root, "Comprendre mes autorisations")
        self.assertNotContains(root, "Droits associés à ce rôle")
        depth = self.client.get(self.url("organizations:space-us", detail="authority"))
        self.assertEqual(depth.status_code, 200)
        self.assertEqual(depth["Cache-Control"], "private, no-store")
        self.assertContains(depth, "Mes autorisations")
        self.assertContains(depth, "Droits associés à ce rôle")

        mandate = next(
            row for row in root.context["projection"]["responsibilities"]["items"]
            if not row.get("combined")
        )
        self.assertEqual(
            self.client.get(
                self.url("organizations:space-us", detail="authority", mandate=mandate["key"])
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                self.url("organizations:space-us", detail="authority", mandate="mandate:foreign")
            ).status_code,
            404,
        )
        self.client.force_login(self.member)
        self.assertEqual(
            self.client.get(self.url("organizations:space-us", detail="authority")).status_code,
            404,
        )

    def test_us_hides_restricted_team_aggregate_and_shows_lifecycle(self):
        viewer = User.objects.create_user(
            username="ws4-marketing", email="ws4-marketing@test.local", password="x"
        )
        grant_space_role(
            profile=viewer,
            space=self.space,
            role=SystemRoleCode.MARKETING,
            granted_by=self.owner,
        )
        self.space.lifecycle = "suspended"
        self.space.save(update_fields=["lifecycle"])
        self.client.force_login(viewer)

        response = self.client.get(self.url("organizations:space-us"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["projection"]["team"]["visibility"], "restricted")
        self.assertIsNone(response.context["projection"]["team"]["active_members"])
        # Nous also shows independent, authorized resource counts. Check
        # precisely the protected team section, not unrelated resource facts.
        team_section = re.search(
            r'<section\b[^>]*aria-labelledby="space-us-team"[^>]*>.*?</section>',
            response.content.decode(),
            re.S,
        )
        self.assertIsNotNone(team_section)
        self.assertNotIn("mk-ws4-count", team_section.group(0))
        self.assertIn("Les détails de l’équipe ne sont pas accessibles.", team_section.group(0))
        self.assertNotIn(self.url("organizations:console-team"), team_section.group(0))
        self.assertNotContains(response, self.member.full_name or self.member.username)
        self.assertContains(response, "Cet Espace est suspendu.")
        self.assertEqual(response["Cache-Control"], "private, no-store")

    def test_membership_platform_and_cross_space_access_do_not_open_ws4(self):
        platform = User.objects.create_user(
            username="ws4-platform", email="ws4-platform@test.local", password="x"
        )
        grant_platform_role(
            profile=platform,
            role=SystemRoleCode.PLATFORM_ADMIN,
            granted_by=platform,
        )
        other = Organization.objects.create(
            name="WS4 étranger",
            slug="ws4-etranger",
            created_by=self.owner,
        )

        for actor in (self.member, platform):
            self.client.force_login(actor)
            for route in (
                "organizations:space-us",
                "organizations:space-relationships",
                "organizations:space-pilot",
                "organizations:space-interoperability",
            ):
                self.assertEqual(self.client.get(self.url(route)).status_code, 404)

        self.client.force_login(self.owner)
        self.assertEqual(
            self.client.get(self.url("organizations:space-us", space=other)).status_code,
            404,
        )

    def test_activity_scoped_authority_stays_minimal_on_relations_and_pilot(self):
        scoped = User.objects.create_user(
            username="ws4-scoped", email="ws4-scoped@test.local", password="x"
        )
        activity = Activity.objects.create(
            title="Départ WS4",
            slug="depart-ws4",
            created_by=self.owner,
            space=self.space,
        )
        grant_activity_role(
            profile=scoped,
            activity=activity,
            role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER,
            granted_by=self.owner,
        )
        self.client.force_login(scoped)

        us = self.client.get(self.url("organizations:space-us"))
        self.assertEqual(us.status_code, 200)
        self.assertEqual(us.context["projection"]["authority"]["scope"], "activity_limited")
        self.assertNotIn("relationships", us.context["projection"]["handoffs"])
        self.assertNotIn("team", us.context["projection"]["handoffs"])
        self.assertNotContains(us, self.member.full_name or self.member.username)

        relationships = self.client.get(self.url("organizations:space-relationships"))
        self.assertEqual(relationships.status_code, 200)
        self.assertEqual(relationships.context["projection"]["authority"]["scope"], "activity_limited")
        self.assertEqual(relationships.context["projection"]["sections"], {})
        self.assertEqual(relationships.context["relationship_owner_links"], {})
        self.assertContains(relationships, "Accès limité aux relations de vos activités")
        self.assertNotContains(relationships, self.member.full_name or self.member.username)

        pilot = self.client.get(self.url("organizations:space-pilot"))
        self.assertEqual(pilot.status_code, 200)
        self.assertEqual(pilot.context["projection"]["authority"]["scope"], "activity_limited")
        self.assertNotIn("analytics", pilot.context["projection"]["sections"])
        self.assertEqual(pilot.context["pilot_owner_links"], {})
        self.assertContains(pilot, "Pilotage global non accessible avec ce rôle")
        self.assertNotContains(pilot, self.url("organizations:console-analytics"))

        self.assertEqual(
            self.client.get(
                self.url("organizations:space-interoperability")
            ).status_code,
            404,
        )

    def test_space_interoperability_is_direct_authority_scoped_and_secret_free(self):
        connection = ProviderConnection.objects.create(
            name="Service institutionnel",
            protocol=ProviderProtocol.OPENAI_COMPATIBLE,
            base_url="https://space-provider.example.test/v1",
            default_model="private-model",
            scope=ProviderScope.SPACE,
            space=self.space,
            enabled=True,
            health_status=ProviderHealth.HEALTHY,
        )
        IntelligenceRoute.objects.create(
            connection=connection,
            capability=IntelligenceCapability.TEXT_GENERATE.value,
            enabled=True,
        )
        ProviderCredential.objects.create(
            connection=connection,
            encrypted_secret="space-secret-ciphertext",
            key_hint="space-key-hint",
        )
        owner_profile, _ = UserProfile.objects.get_or_create(user=self.owner)
        self._foreign_profile_connection = ProviderConnection.objects.create(
            name="Connexion Profile privée",
            protocol=ProviderProtocol.OPENAI_COMPATIBLE,
            base_url="https://profile-provider.example.test/v1",
            default_model="profile-model",
            scope=ProviderScope.PROFILE,
            profile=owner_profile,
            enabled=True,
            health_status=ProviderHealth.HEALTHY,
        )
        self._foreign_platform_connection = ProviderConnection.objects.create(
            name="Connexion Platform privée",
            protocol=ProviderProtocol.OPENAI_COMPATIBLE,
            base_url="https://platform-provider.example.test/v1",
            default_model="platform-model",
            scope=ProviderScope.PLATFORM,
            enabled=True,
            health_status=ProviderHealth.HEALTHY,
        )

        self.client.force_login(self.owner)
        url = self.url("organizations:space-interoperability")
        response = self.client.get(f"{url}?tab=mine")
        detail = self.client.get(f"{url}?connection={connection.pk}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(response.context["interoperability"]["context"], "space")
        self.assertContains(response, "Service institutionnel")
        self.assertContains(response, "Connecté et disponible")
        self.assertContains(detail, "Génération de texte")
        self.assertNotContains(response, "Connexion Profile privée")
        self.assertNotContains(response, "Connexion Platform privée")
        self.assertNotContains(response, "Traitement disponible")
        html = response.content.decode("utf-8")
        self.assertNotIn("space-secret-ciphertext", html)
        self.assertNotIn("space-key-hint", html)
        self.assertNotIn("space-provider.example.test", html)
        self.assertNotIn("private-model", html)
        self.assertNotIn("openai_compatible", html)
        self.assertNotIn("text_generate", html)

        self.client.force_login(self.member)
        self.assertEqual(
            self.client.get(
                self.url("organizations:space-interoperability")
            ).status_code,
            404,
        )

        platform = User.objects.create_user(
            username="ws4-interoperability-platform",
            email="ws4-interoperability-platform@test.local",
            password="x",
        )
        grant_platform_role(
            profile=platform,
            role=SystemRoleCode.PLATFORM_ADMIN,
            granted_by=platform,
        )
        self.client.force_login(platform)
        self.assertEqual(
            self.client.get(
                self.url("organizations:space-interoperability")
            ).status_code,
            404,
        )

    def test_space_interoperability_empty_is_not_permission_denied(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            self.url("organizations:space-interoperability")
        )
        self.assertEqual(response.status_code, 200)
        mine = self.client.get(
            f'{self.url("organizations:space-interoperability")}?tab=mine'
        )
        self.assertEqual(mine.status_code, 200)
        self.assertEqual(mine.context["connections_tab"], "mine")
        self.assertEqual(mine.context["interoperability"]["context"], "space")
        self.assertEqual(mine.context["interoperability"]["connections"], [])
        self.assertEqual(mine["Cache-Control"], "private, no-store")
        self.assertContains(mine, "Aucun service connecté.")

    def test_relationships_preserve_kinds_and_same_profile_is_not_merged(self):
        Group.objects.create(
            name="Clients premium",
            slug="clients-premium-ws4",
            space=self.space,
            created_by=self.owner,
        )
        CRMContact.objects.create(
            organization=self.space,
            user=self.member,
            email=self.member.email,
            phone="+243000000000",
            name="Marie CRM",
        )
        Partner.objects.create(
            organization=self.space,
            user=self.member,
            name="Marie partenaire",
            created_by=self.owner,
        )

        self.client.force_login(self.owner)
        response = self.client.get(self.url("organizations:space-relationships"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Collaborateur · Équipe")
        self.assertContains(response, "Contact CRM")
        self.assertContains(response, "Partenaire")
        self.assertContains(response, "Comprendre cette relation")
        self.assertContains(response, f"kind=team_member&amp;id=")
        self.assertContains(response, f"kind=crm_contact&amp;id=")
        self.assertContains(response, f"kind=partner&amp;id=")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertContains(response, self.member.full_name or self.member.username)
        html = response.content.decode()
        self.assertNotIn(self.member.email, html)
        self.assertNotIn("+243000000000", html)

    def test_relationship_preview_keeps_server_bound_and_known_empty_sections(self):
        for index in range(13):
            CRMContact.objects.create(
                organization=self.space,
                name=f"Contact borné {index:02d}",
                email=f"bounded-{index}@test.local",
            )

        self.client.force_login(self.owner)
        response = self.client.get(self.url("organizations:space-relationships"))

        self.assertEqual(response.status_code, 200)
        crm = response.context["projection"]["sections"]["crm_contacts"]
        self.assertEqual(len(crm["items"]), 12)
        self.assertTrue(crm["has_more"])
        self.assertContains(response, "D’autres relations sont disponibles.")
        for index in range(12):
            self.assertContains(response, f"Contact borné {index:02d}")
        self.assertNotContains(response, "Contact borné 12")
        self.assertEqual(response.context["projection"]["sections"]["groups"]["items"], [])
        self.assertContains(response, "Aucun groupe visible dans ce contexte.")
        self.assertContains(response, self.url("organizations:console-crm"))
        # The bounded preview does not make the omitted record inaccessible.
        searched = self.client.get(self.url("organizations:space-relationships", q="Contact borné 12"))
        self.assertEqual(len(searched.context["projection"]["search"]["items"]), 1)
        self.assertContains(searched, "Contact borné 12")

    def test_pilot_preserves_zero_and_insufficient_data_without_score(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.url("organizations:space-pilot"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Pas encore assez d’activité pour dégager une tendance utile.",
        )
        self.assertContains(response, "Événements")
        events = next(
            row
            for row in response.context["projection"]["sections"]["analytics"]["metrics"]
            if row["key"] == "events_count"
        )
        self.assertEqual(events["state"], "known")
        self.assertEqual(events["value"], 0)
        self.assertContains(response, "<strong>0</strong>", html=True)
        self.assertContains(response, "Données insuffisantes")
        self.assertContains(response, "Aucun événement accessible dans ce périmètre.")
        self.assertNotContains(response, "d’autres ne sont pas inclus.")
        html = response.content.decode().lower()
        self.assertNotIn("health score", html)
        self.assertNotIn("performance score", html)
        self.assertNotIn("space score", html)

    def test_service_only_pilot_and_analytics_handoff(self):
        from activities.models import Activity
        from services.models import ServiceDetails, ServiceKind
        service = Activity.objects.create(
            space=self.space, created_by=self.owner, title="Audit métier",
        )
        ServiceDetails.objects.create(activity=service, service_kind=ServiceKind.OTHER)
        self.client.force_login(self.owner)
        response = self.client.get(self.url("organizations:space-pilot"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Activités et démarches de cet Espace")
        self.assertContains(response, "Prestations")
        self.assertContains(response, "Ensemble des activités de cet Espace")
        self.assertContains(response, "Aucun événement accessible dans ce périmètre.")
        self.assertNotContains(response, "d’autres ne sont pas inclus.")
        self.assertContains(response, "Ces mesures ne comparent pas différentes périodes.")
        self.assertContains(response, "Observation du ")
        self.assertNotContains(response, "Aucun signal interprétable")
        self.assertNotContains(response, "Pas encore assez d’activité pour dégager une tendance utile.")
        analytics = self.client.get(self.url("organizations:console-analytics"))
        self.assertEqual(analytics.status_code, 200)
        details_url = reverse("analytics:service-activity-detail", args=[service.pk])
        self.assertContains(analytics, details_url)
        self.assertContains(analytics, "Audit métier")
        details = self.client.get(details_url, {"scope": "space", "organization": self.space.slug})
        self.assertEqual(details.status_code, 200)
        self.assertContains(details, self.url("organizations:console-analytics"))
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(details_url).status_code, 404)
        self.assertEqual(self.client.get(details_url, {"scope": "space", "organization": self.space.slug}).status_code, 404)

    def test_pilot_renders_unknown_unavailable_and_insufficient_as_distinct_states(self):
        projection = {
            "authority": {"scope": "space", "limited_to_activities": False},
            "sections": {
                "analytics": {
                    "state": "known",
                    "metrics": [
                        {"key": "known_zero", "state": "known", "value": 0, "unit": "count"},
                        {"key": "unknown_value", "state": "unknown", "value": None, "unit": "count"},
                        {"key": "unavailable_value", "state": "unavailable", "value": None, "unit": "count"},
                        {"key": "thin_value", "state": "insufficient_data", "value": None, "unit": "percent"},
                    ],
                    "money": [],
                    "signals": [],
                    "coverage": {"kind": "test", "limit": 40},
                    "links": {},
                }
            },
            "signals": [],
            "links": {},
            "capabilities": {"view_analytics": True, "view_financials": False},
        }
        self.client.force_login(self.owner)
        with patch(
            "organizations.space_web_views.build_space_pilot_projection",
            return_value=projection,
        ):
            response = self.client.get(self.url("organizations:space-pilot"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Inconnu")
        self.assertContains(response, "Indisponible")
        self.assertContains(response, "Données insuffisantes")
        self.assertContains(response, "<strong>0</strong>", html=True)

    def test_pilot_web_renders_only_owner_linked_activity_contributors(self):
        from uuid import uuid4
        activity_id = str(uuid4())
        projection = {
            "authority": {"scope": "space"},
            "sections": {"analytics": {
                "state": "known", "metrics": [], "money": [],
                "coverage": {"kind": "latest_visible_events", "limit": 40,
                             "state": "partial", "observed_count": 40},
                "observed_events": {"state": "partial", "items": [
                    {"title": "Atelier C", "active_tickets": 2, "used_tickets": 1,
                     "confirmed_orders": 1, "waitlist_waiting": 0,
                     "work_ref": {"kind": "activity", "id": activity_id, "section": "activities"}},
                    {"title": "Atelier D", "active_tickets": 0, "used_tickets": 0,
                     "confirmed_orders": 0, "waitlist_waiting": 0},
                ]},
                "signals": [{"title": "Attente observée", "contributors": {
                    "state": "partial", "items": [
                        {"title": "Atelier A", "waiting_requests": 2, "work_ref": {
                            "kind": "activity", "id": activity_id, "section": "activities",
                        }},
                        {"title": "Atelier B", "waiting_requests": 1},
                    ],
                }}],
            }},
            "capabilities": {"view_analytics": True, "view_financials": False},
        }
        self.client.force_login(self.owner)
        with patch("organizations.space_web_views.build_space_pilot_projection", return_value=projection):
            response = self.client.get(self.url("organizations:space-pilot"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        owner_path = reverse("organizations:space-work-depth-g3", kwargs={
            "slug": self.space.slug, "kind": "activity", "owner_id": activity_id,
        })
        self.assertContains(response, owner_path)
        self.assertContains(response, "Atelier A")
        self.assertContains(response, "Atelier B : 1 demande en attente")
        self.assertNotContains(response, ">Atelier B</a>")
        self.assertContains(response, "Le détail de certaines demandes n’est pas établi.")
        self.assertContains(response, "40 événements couverts ; d’autres ne sont pas inclus.")
        self.assertContains(response, "Examiner les événements couverts")
        self.assertContains(response, "Atelier C")
        self.assertContains(response, "Atelier D")
        self.assertNotContains(response, ">Atelier D</a>")
        self.assertContains(response, "Accès actifs : 0")
        self.assertContains(response, "Le détail de certaines mesures n’est pas établi.")

    def test_foreign_responsibility_never_falls_back_on_ws4_routes(self):
        foreign_space = Organization.objects.create(
            name="Responsabilité étrangère",
            slug="responsabilite-etrangere-ws4",
            created_by=self.owner,
        )
        foreign = grant_space_role(
            profile=self.owner,
            space=foreign_space,
            role=SystemRoleCode.SPACE_OWNER,
            granted_by=self.owner,
        )

        self.client.force_login(self.owner)
        for route in (
            "organizations:space-us",
            "organizations:space-relationships",
            "organizations:space-pilot",
        ):
            response = self.client.get(
                self.url(route, responsibility=f"mandate:{foreign.pk}")
            )
            self.assertEqual(response.status_code, 404)

    def test_transverse_retrieval_is_secondary_and_authority_scoped(self):
        from datetime import timedelta
        from django.utils import timezone
        from activities.models import Occurrence, OccurrenceStatus
        past = Occurrence.objects.create(
            activity=Activity.objects.create(
                title="Atelier de mémoire", created_by=self.owner, space=self.space,
            ),
            label="Session achevée",
            status=OccurrenceStatus.COMPLETED,
            start_at=timezone.now() - timedelta(days=2),
            end_at=timezone.now() - timedelta(days=1),
        )
        self.client.force_login(self.owner)
        history = self.client.get(self.url("organizations:space-history"))
        self.assertEqual(history.status_code, 200)
        self.assertContains(history, "Session achevée")
        self.assertEqual(history.context["retrieval"]["coverage"]["state"], "partial")
        self.assertContains(history, "Recherche parmi les séances terminées et les commandes annulées accessibles.")
        self.assertNotContains(history, "Historique exhaustif")
        search = self.client.get(
            self.url("organizations:space-search", q="Atelier")
        )
        self.assertEqual(search.status_code, 200)
        self.assertContains(search, "Atelier de mémoire")
        self.client.force_login(self.member)
        self.assertEqual(
            self.client.get(self.url("organizations:space-history")).status_code, 404
        )
        self.assertEqual(
            self.client.get(self.url("organizations:space-search")).status_code, 404
        )
