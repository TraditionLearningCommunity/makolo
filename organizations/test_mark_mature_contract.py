from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from activities.models import Activity, ActivityStatus
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, grant_space_role, revoke_mandate
from organizations.models import Organization, SpaceArchetype
from subscriptions.runtime_models import Subscription


class MatureSpaceMarkContractTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="mark-space-owner",
            email="mark-space-owner@test.local",
            password="Strong-Mark-Space-2026!",
        )
        self.space = Organization.objects.create(
            name="Mark Space",
            slug="mark-space",
            created_by=self.owner,
        )
        grant_space_role(
            profile=self.owner,
            space=self.space,
            role=SystemRoleCode.SPACE_OWNER,
            granted_by=self.owner,
        )
        self.client.force_login(self.owner)

    def _create_intent(self, context=None):
        return self.client.post(
            reverse("organizations_api:workspace-mark", kwargs={"slug": self.space.slug}),
            {"input": {"kind": "text", "value": "ajouter une activité"},
             "context": context or {}},
            content_type="application/json",
        )

    def test_multiple_explicit_space_requests_are_clarified_before_owner_dispatch(self):
        text = "Ajouter une activité et ouvre le scanner"
        count = Activity.objects.count()
        response = self.client.post(
            reverse("organizations_api:workspace-mark", kwargs={"slug": self.space.slug}),
            {"input": {"kind": "text", "value": text}, "context": {}},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["state"], "needs_clarification")
        self.assertEqual(data["question"]["code"], "multiple_requests")
        self.assertIn("préparer une activité", data["message"])
        self.assertIn("ouvrir le Scanner", data["message"])
        self.assertIsNone(data["handoff"])
        self.assertIsNone(data["action"])
        self.assertEqual(Activity.objects.count(), count)
        page = self.client.post(
            reverse("organizations:space-mark", kwargs={"slug": self.space.slug}),
            {"value": text},
        )
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, text)
        self.assertContains(page, "préparer une activité")
        self.assertContains(page, "ouvrir le Scanner")

    def test_creation_handoff_uses_existing_owner_and_never_creates(self):
        before = Activity.objects.count()
        for archetype, surface in (
            (SpaceArchetype.GENERIC, "space_create"),
            (SpaceArchetype.COMMUNITY, "space_create"),
            (SpaceArchetype.CREATIVE, "space_create"),
            (SpaceArchetype.MEDIA, "space_create"),
            (SpaceArchetype.COMMERCE, "space_create"),
            (SpaceArchetype.EDUCATION, "space_create_g2"),
            (SpaceArchetype.SERVICE_PROVIDER, "space_create_g2"),
        ):
            with self.subTest(archetype=archetype):
                self.space.archetype = archetype
                self.space.save(update_fields=["archetype", "updated_at"])
                response = self._create_intent()
                self.assertEqual(response.status_code, 200)
                data = response.json()["data"]
                self.assertEqual(data["state"], "resolved")
                self.assertEqual(data["handoff"], {
                    "owner": "activities", "surface": surface,
                })
                self.assertEqual(data["result"]["archetype"], archetype)
                self.assertEqual(data["result"]["space_slug"], self.space.slug)
                self.assertIsNone(data["action"])
        self.assertEqual(Activity.objects.count(), before)

    def test_narrow_responsibility_and_suspended_subscription_cannot_offer_creation(self):
        data = self._create_intent({"responsibility": "assignment-selected"}).json()["data"]
        self.assertEqual(data["state"], "needs_clarification")
        self.assertEqual(data["question"]["code"], "choose_space_context")
        self.assertIsNone(data["handoff"])
        subscription = Subscription.objects.get(space=self.space)
        subscription.status = "suspended"
        subscription.save(update_fields=["status"])
        data = self._create_intent().json()["data"]
        self.assertEqual(data["state"], "forbidden")
        self.assertIsNone(data["handoff"])

    def test_activity_responsibility_does_not_grant_creation(self):
        operator = User.objects.create_user(
            username="mark-space-operator", password="x",
        )
        activity = Activity.objects.create(
            title="Activité existante", created_by=self.owner, space=self.space,
        )
        grant_activity_role(
            profile=operator, activity=activity,
            role_code=SystemRoleCode.ACTIVITY_MANAGER,
            granted_by=self.owner,
        )
        self.client.force_login(operator)
        response = self._create_intent()
        if response.status_code == 200:
            data = response.json()["data"]
            self.assertEqual(data["state"], "forbidden")
            self.assertIsNone(data["handoff"])
        else:
            self.assertEqual(response.status_code, 404)
        self.assertEqual(Activity.objects.count(), 1)

    def test_web_creation_intent_opens_canonical_space_form(self):
        self.space.archetype = SpaceArchetype.GENERIC
        self.space.save(update_fields=["archetype", "updated_at"])
        before = Activity.objects.count()
        response = self.client.post(
            reverse("organizations:space-mark", kwargs={"slug": self.space.slug}),
            {"value": "ajouter une activité"},
        )
        self.assertEqual(response.status_code, 200)
        target = reverse("activities:create") + "?space=" + self.space.slug
        self.assertEqual(response.context["mark_handoff_url"], target)
        self.assertContains(response, f'href="{target}"')
        form = self.client.get(target)
        self.assertEqual(form.status_code, 200)
        self.assertEqual(form.context["create_space_context"], self.space)
        self.assertEqual(Activity.objects.count(), before)

    def _collection_intent(self, text, context=None):
        return self.client.post(
            reverse("organizations_api:workspace-mark", kwargs={"slug": self.space.slug}),
            {"input": {"kind": "text", "value": text}, "context": context or {}},
            content_type="application/json",
        )

    def test_collective_activity_collection_uses_owner_grammar_and_never_creates(self):
        published = Activity.objects.create(
            title="Activité publiée de recette", created_by=self.owner,
            space=self.space, status=ActivityStatus.PUBLISHED,
        )
        draft = Activity.objects.create(
            title="Activité à préparer", created_by=self.owner,
            space=self.space, status=ActivityStatus.DRAFT,
        )
        before = Activity.objects.count()
        expected_grammar = {
            SpaceArchetype.GENERIC: "Toutes les activités",
            SpaceArchetype.COMMUNITY: "Initiatives",
            SpaceArchetype.CREATIVE: "Créations",
            SpaceArchetype.MEDIA: "Productions",
            SpaceArchetype.COMMERCE: "Ce que nous rendons disponible",
            SpaceArchetype.EDUCATION: "Programmes",
            SpaceArchetype.SERVICE_PROVIDER: "Prestations",
            SpaceArchetype.TRANSPORT_OPERATOR: "Services",
        }
        for archetype, representation in expected_grammar.items():
            with self.subTest(archetype=archetype):
                self.space.archetype = archetype
                self.space.save(update_fields=["archetype", "updated_at"])
                root = self._collection_intent("Retrouve nos activités").json()["data"]
                self.assertEqual(root["state"], "resolved")
                self.assertEqual(root["handoff"], {"owner": "organizations", "surface": "space_work"})
                self.assertEqual(root["result"]["space_id"], str(self.space.pk))
                self.assertIsNone(root["question"])
                self.assertIsNone(root["action"])
                self.assertNotIn("count", root["result"])
                owner_root = self.client.get(root["links"]["owner"])
                self.assertEqual(owner_root.status_code, 200)
                root_sections = owner_root.json()["sections"]
                self.assertIn(str(draft.pk), str(root_sections["preparation"]))
                specific = self._collection_intent("Ouvre nos activités publiées").json()["data"]
                self.assertEqual(specific["state"], "resolved")
                self.assertEqual(specific["handoff"], {
                    "owner": "organizations", "surface": "space_published_activities",
                })
                self.assertIsNone(specific["action"])
                self.assertNotIn("count", specific["result"])
                owner_page = self.client.get(specific["links"]["owner"])
                self.assertEqual(owner_page.status_code, 200)
                section = owner_page.json()["sections"]["activities"]
                self.assertEqual(section["representation"], representation)
                self.assertIn(str(published.pk), str(section))
                self.assertNotIn(str(draft.pk), str(section))
        # Explicit owner route is allowed even for an empty portfolio if the
        # user has its direct read capability; no Mark count is invented.
        empty = Organization.objects.create(name="Espace vide de recette", slug="mark-empty", created_by=self.owner)
        grant_space_role(profile=self.owner, space=empty, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        response = self.client.post(
            reverse("organizations_api:workspace-mark", kwargs={"slug": empty.slug}),
            {"input": {"kind": "text", "value": "Nos activités"}, "context": {}},
            content_type="application/json",
        )
        self.assertEqual(response.json()["data"]["state"], "resolved")
        self.assertEqual(Activity.objects.count(), before)

    def test_collective_work_handoff_revalidates_limited_context_and_revocation(self):
        first = Activity.objects.create(
            title="Activité autorisée A", created_by=self.owner,
            space=self.space, status=ActivityStatus.PUBLISHED,
        )
        second = Activity.objects.create(
            title="Activité autorisée B", created_by=self.owner,
            space=self.space, status=ActivityStatus.PUBLISHED,
        )
        operator = User.objects.create_user(username="mark-work-limited", password="x")
        mandate = grant_activity_role(profile=operator, activity=first,
                                      role_code=SystemRoleCode.ACTIVITY_MANAGER, granted_by=self.owner)
        grant_activity_role(profile=operator, activity=second,
                            role_code=SystemRoleCode.ACTIVITY_MANAGER, granted_by=self.owner)
        key = f"mandate:{mandate.pk}"
        self.client.force_login(operator)
        result = self._collection_intent("Nos activités publiées", {"responsibility": key}).json()["data"]
        self.assertEqual(result["state"], "resolved")
        self.assertEqual(result["result"]["responsibility"], key)
        self.assertNotIn(str(first.pk), str(result["result"]))
        self.assertNotIn(str(second.pk), str(result["result"]))
        owner_page = self.client.get(result["links"]["owner"])
        self.assertEqual(owner_page.status_code, 200)
        self.assertContains(owner_page, first.title)
        self.assertNotContains(owner_page, second.title)
        # Web follows the same exact lens, not global or a different mandate.
        web_mark = reverse("organizations:space-mark", kwargs={"slug": self.space.slug})
        response = self.client.post(web_mark + "?responsibility=" + key, {"value": "Nos activités publiées"})
        self.assertEqual(response.status_code, 200)
        target = response.context["mark_handoff_url"]
        self.assertContains(response, "Voir les activités publiées")
        self.assertIn("work/collection/activities/", target)
        owner_web = self.client.get(target)
        self.assertEqual(owner_web.status_code, 200)
        self.assertContains(owner_web, first.title)
        # The selector legitimately names the other CURRENT mandate. Assert
        # scope of actual owner rows, not absence of that authorized label.
        self.assertEqual(owner_web.context["selected_responsibility"]["key"], key)
        items = owner_web.context["projection"]["sections"]["activities"]["items"]
        self.assertEqual({item["source"]["id"] for item in items}, {str(first.pk)})
        self.assertContains(owner_web, f'data-work-item="activity:{first.pk}"')
        self.assertNotContains(owner_web, f'data-work-item="activity:{second.pk}"')
        root_mark = self.client.post(web_mark + "?responsibility=" + key, {"value": "Nos activités"})
        self.assertContains(root_mark, "Ouvrir Métier")
        root_target = root_mark.context["mark_handoff_url"]
        self.assertIn(reverse("organizations:space-work", kwargs={"slug": self.space.slug}), root_target)
        root_web = self.client.get(root_target)
        self.assertEqual(root_web.status_code, 200)
        self.assertEqual(root_web.context["selected_responsibility"]["key"], key)
        self.assertContains(root_web, f'data-work-item="activity:{first.pk}"')
        self.assertNotContains(root_web, f'data-work-item="activity:{second.pk}"')

        revoke_mandate(mandate=mandate, actor=self.owner)
        stale = self._collection_intent("Nos activités publiées", {"responsibility": key}).json()["data"]
        self.assertEqual(stale["state"], "forbidden")
        self.assertIsNone(stale["handoff"])
        self.assertEqual(self.client.get(result["links"]["owner"]).status_code, 404)
        self.assertEqual(self.client.get(target).status_code, 404)
        self.assertEqual(self.client.get(root_target).status_code, 404)

    def test_scanner_or_unrelated_context_is_not_a_collective_portfolio_permission(self):
        activity = Activity.objects.create(
            title="Activité de contrôle uniquement", created_by=self.owner,
            space=self.space, status=ActivityStatus.PUBLISHED,
        )
        scanner = User.objects.create_user(username="mark-work-scanner", password="x")
        grant_activity_role(profile=scanner, activity=activity,
                            role_code=SystemRoleCode.ACTIVITY_SCANNER, granted_by=self.owner)
        self.client.force_login(scanner)
        response = self._collection_intent("Nos activités")
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["state"], "forbidden")
        self.assertIsNone(data["handoff"])
        self.assertNotContains(response, activity.title)
        self.client.force_login(self.owner)
        for text, context in (
            ("Nos activités", {"responsibility": "inconnue"}),
            ("Nos activités publiées", {"selected": {"kind": "occurrence", "id": "fixture"}}),
            ("Ne pas ouvrir nos activités", {}),
        ):
            data = self._collection_intent(text, context).json()["data"]
            self.assertIsNone(data["handoff"])

    def test_space_mark_response_exposes_server_resolved_actor_context(self):
        response = self.client.post(
            reverse("organizations_api:workspace-mark", kwargs={"slug": self.space.slug}),
            {
                "input": {"kind": "text", "value": "Ouvre le Jour J."},
                "context": {
                    "selected": {"kind": "occurrence", "id": "not-used"},
                    "space_id": "spoofed",
                },
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("space_id", response.json())

        response = self.client.post(
            reverse("organizations_api:workspace-mark", kwargs={"slug": self.space.slug}),
            {
                "input": {"kind": "text", "value": "Ouvre le Jour J."},
                "context": {
                    "selected": {"kind": "occurrence", "id": "not-used"},
                },
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(
            data["actor_context"],
            {"kind": "space", "slug": self.space.slug},
        )
        self.assertEqual(data["accepted_input_kinds"], ["text"])

    def test_space_mark_does_not_accept_client_permission(self):
        response = self.client.post(
            reverse("organizations_api:workspace-mark", kwargs={"slug": self.space.slug}),
            {
                "input": {"kind": "text", "value": "Ajoute Marie."},
                "context": {"permission": "space.owner"},
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("permission", response.json())
