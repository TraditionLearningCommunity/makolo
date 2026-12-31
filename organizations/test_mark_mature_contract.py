from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, grant_space_role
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
