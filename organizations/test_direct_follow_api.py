from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from activities.models import Activity
from discovery.api.composition import _public_owner_facts

from .models import Organization, OrganizationFollow, ProfileFollow


User = get_user_model()


class DirectFollowAPITests(TestCase):
    def setUp(self):
        self.publisher = User.objects.create_user(
            username="direct-follow-publisher",
            email="direct-follow-publisher@example.test",
            password="follow-test-only",
        )
        self.viewer = User.objects.create_user(
            username="direct-follow-viewer",
            email="direct-follow-viewer@example.test",
            password="follow-test-only",
        )
        UserProfile.objects.create(
            user=self.publisher, public_profile=True, searchable=True,
        )
        self.space = Organization.objects.create(
            name="Direct Follow Space",
            created_by=self.publisher,
            public_profile=True,
            searchable=True,
        )
        self.profile_url = reverse(
            "organizations_api:follow-target",
            kwargs={"kind": "profile", "target_id": self.publisher.pk},
        )
        self.space_url = reverse(
            "organizations_api:follow-target",
            kwargs={"kind": "space", "target_id": self.space.pk},
        )

    def test_login_is_required_and_followers_are_not_public(self):
        for url in (self.profile_url, self.space_url):
            for method in (self.client.get, self.client.post, self.client.delete):
                self.assertIn(method(url).status_code, (401, 403))
        self.assertFalse(ProfileFollow.objects.exists())
        self.assertFalse(OrganizationFollow.objects.exists())

    def test_profile_follow_toggle_and_self_follow_rejection(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.profile_url).json(), {"followed": False})
        self.assertEqual(self.client.post(self.profile_url).json(), {"followed": True})
        self.assertEqual(self.client.post(self.profile_url).json(), {"followed": True})
        self.assertEqual(ProfileFollow.objects.count(), 1)
        self.assertEqual(self.client.delete(self.profile_url).json(), {"followed": False})
        self.assertEqual(self.client.delete(self.profile_url).json(), {"followed": False})
        self.assertFalse(ProfileFollow.objects.exists())

        self.client.force_login(self.publisher)
        self.assertEqual(self.client.post(self.profile_url).status_code, 404)
        self.publisher.profile.public_profile = False
        self.publisher.profile.save(update_fields=["public_profile"])
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post(self.profile_url).status_code, 404)

    def test_space_follow_toggle_preserves_existing_preferences(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.space_url).json(), {"followed": False})
        self.assertEqual(self.client.post(self.space_url).json(), {"followed": True})
        follow = OrganizationFollow.objects.get(user=self.viewer, organization=self.space)
        follow.email_new_events = True
        follow.save(update_fields=["email_new_events"])
        self.assertEqual(self.client.post(self.space_url).json(), {"followed": True})
        follow.refresh_from_db()
        self.assertTrue(follow.email_new_events)
        self.assertEqual(self.client.delete(self.space_url).json(), {"followed": False})
        self.assertFalse(OrganizationFollow.objects.exists())

        self.space.searchable = False
        self.space.save(update_fields=["searchable"])
        self.assertEqual(self.client.post(self.space_url).status_code, 404)

    def test_unfollow_remains_available_after_subject_stops_being_public(self):
        self.client.force_login(self.viewer)
        for url in (self.profile_url, self.space_url):
            self.assertEqual(self.client.post(url).status_code, 200)
        self.publisher.profile.public_profile = False
        self.publisher.profile.save(update_fields=["public_profile"])
        self.space.searchable = False
        self.space.save(update_fields=["searchable"])

        for url in (self.profile_url, self.space_url):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url).status_code, 404)
                for _ in range(2):
                    response = self.client.delete(url)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json(), {"followed": False})
        self.assertFalse(ProfileFollow.objects.filter(user=self.viewer).exists())
        self.assertFalse(OrganizationFollow.objects.filter(user=self.viewer).exists())

    def test_unfollow_does_not_change_another_persons_follow(self):
        self.client.force_login(self.viewer)
        for url in (self.profile_url, self.space_url):
            self.assertEqual(self.client.post(url).status_code, 200)
        self.publisher.profile.public_profile = False
        self.publisher.profile.save(update_fields=["public_profile"])
        self.space.searchable = False
        self.space.save(update_fields=["searchable"])

        self.client.force_login(self.publisher)
        for url in (self.profile_url, self.space_url):
            response = self.client.delete(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"followed": False})
        self.assertEqual(ProfileFollow.objects.filter(user=self.viewer).count(), 1)
        self.assertEqual(OrganizationFollow.objects.filter(user=self.viewer).count(), 1)

    def test_owned_web_follow_list_can_stop_following_without_opening_subject(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post(self.profile_url).status_code, 200)
        self.assertEqual(self.client.post(self.space_url).status_code, 200)
        profile_follow = ProfileFollow.objects.get(user=self.viewer)
        space_follow = OrganizationFollow.objects.get(user=self.viewer)

        self.publisher.profile.public_profile = False
        self.publisher.profile.save(update_fields=["public_profile"])
        self.space.searchable = False
        self.space.save(update_fields=["searchable"])
        choices = self.client.get(reverse("core:participant-me-choices"))
        profile_list = reverse("organizer_public:profile-following")
        space_list = reverse("organizations:following")
        self.assertContains(choices, profile_list)
        self.assertContains(choices, space_list)
        self.assertNotContains(choices, self.publisher.username)
        self.assertNotContains(choices, self.space.name)
        for list_url, follow, hidden_label in (
            (profile_list, profile_follow, self.publisher.username),
            (space_list, space_follow, self.space.name),
        ):
            with self.subTest(list_url=list_url):
                collection = self.client.get(list_url)
                self.assertContains(collection, "Ne plus suivre")
                self.assertNotContains(collection, hidden_label)
                self.assertNotContains(collection, self.publisher.email)
                self.assertNotContains(collection, self.space.slug)
                self.client.force_login(self.publisher)
                self.assertRedirects(self.client.post(list_url, {"follow_id": follow.pk}), list_url, fetch_redirect_response=False)
                self.assertTrue(type(follow).objects.filter(pk=follow.pk).exists())
                self.client.force_login(self.viewer)
                for _ in range(2):
                    self.assertRedirects(self.client.post(list_url, {"follow_id": follow.pk}), list_url, fetch_redirect_response=False)
                self.assertFalse(type(follow).objects.filter(pk=follow.pk).exists())

    def test_me_follow_collection_minimizes_withdrawn_subject_and_keeps_owned_relation(self):
        from accounts.models import ProfileVisibilityPolicy, ProfileVisibilityTargetKind

        self.publisher.first_name = "Nom de suivi confidentiel"
        self.publisher.save(update_fields=["first_name"])
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post(self.profile_url).status_code, 200)
        self.assertEqual(self.client.post(self.space_url).status_code, 200)
        profile_follow = ProfileFollow.objects.get(user=self.viewer)
        space_follow = OrganizationFollow.objects.get(user=self.viewer)
        root = self.client.get("/api/v1/me/").json()["data"]["considerations"]
        self.assertTrue(root["followed_profiles"]["items"][0]["subject_visible"])
        self.assertTrue(root["followed_spaces"]["items"][0]["subject_visible"])
        ProfileVisibilityPolicy.objects.create(
            owner=self.publisher, target_kind=ProfileVisibilityTargetKind.FIELD,
            field_key="name",
        )
        hidden_name = self.client.get("/api/v1/me/").json()["data"]["considerations"]["followed_profiles"]["items"][0]
        self.assertIsNone(hidden_name["profile"])
        self.assertFalse(hidden_name["subject_visible"])
        self.publisher.profile.public_profile = False
        self.publisher.profile.save(update_fields=["public_profile"])
        self.space.searchable = False
        self.space.save(update_fields=["searchable"])
        legacy = self.client.get(reverse("organizations_api:follows"))
        self.assertEqual(legacy.headers.get("Cache-Control"), "private, no-store")
        self.assertEqual(legacy.json()[0]["id"], str(space_follow.pk))
        self.assertFalse(legacy.json()[0]["subject_visible"])
        for field in ("organization_id", "organization_name", "organization_slug"):
            self.assertIsNone(legacy.json()[0][field])
        for family, kind, follow, target in (
            ("followed_profiles", "profile", profile_follow, self.publisher),
            ("followed_spaces", "space", space_follow, self.space),
        ):
            with self.subTest(family=family):
                response = self.client.get("/api/v1/me/")
                item = response.json()["data"]["considerations"][family]["items"][0]
                self.assertEqual(item["id"], str(follow.pk))
                self.assertFalse(item["subject_visible"])
                self.assertIsNone(item[kind])
                self.assertNotIn(str(target.pk), str(item))
                continuation = self.client.get("/api/v1/me/preview/considerations/", {
                    "family": family, "limit": 1, "offset": 0,
                }).json()["data"]["collection"]
                self.assertEqual(continuation["items"], [item])
                self.assertEqual(continuation["count"], 1)
                url = f"/api/v1/organizations/follows/owned/{kind}/{follow.pk}/"
                self.assertEqual(self.client.get(url).status_code, 405)
                self.assertEqual(self.client.post(url).status_code, 405)
                self.assertTrue(type(follow).objects.filter(pk=follow.pk).exists())
                self.client.logout()
                self.assertIn(self.client.delete(url).status_code, (401, 403))
                self.client.force_login(self.publisher)
                foreign = self.client.delete(url)
                self.assertEqual(foreign.json(), {"followed": False})
                self.assertTrue(type(follow).objects.filter(pk=follow.pk).exists())
                self.client.force_login(self.viewer)
                for _ in range(2):
                    result = self.client.delete(url)
                    self.assertEqual(result.status_code, 200)
                    self.assertEqual(result.json(), {"followed": False})
                    self.assertEqual(result.headers.get("Cache-Control"), "private, no-store")
                self.assertFalse(type(follow).objects.filter(pk=follow.pk).exists())
                refreshed = self.client.get("/api/v1/me/").json()["data"]["considerations"]
                self.assertEqual(refreshed[family]["items"], [])

    def test_web_follow_label_respects_name_visibility_while_public(self):
        from accounts.models import ProfileVisibilityPolicy, ProfileVisibilityTargetKind
        self.publisher.first_name = "Nom public de recette"
        self.publisher.save(update_fields=["first_name"])
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post(self.profile_url).status_code, 200)
        url = reverse("organizer_public:profile-following")
        self.assertContains(self.client.get(url), self.publisher.full_name)
        ProfileVisibilityPolicy.objects.create(
            owner=self.publisher, target_kind=ProfileVisibilityTargetKind.FIELD,
            field_key="name",
        )
        response = self.client.get(url)
        self.assertNotContains(response, self.publisher.full_name)
        self.assertContains(response, "Personne suivie")
        self.assertContains(response, "Ne plus suivre")

    def test_discovery_projects_only_the_viewers_follow_state(self):
        profile_activity = Activity.objects.create(
            created_by=self.publisher,
            owner_profile=self.publisher,
            title="Public personal presentation",
        )
        space_activity = Activity.objects.create(
            created_by=self.publisher,
            space=self.space,
            title="Public space presentation",
        )
        activity_ids = [profile_activity.pk, space_activity.pk]
        anonymous, _ = _public_owner_facts(activity_ids, [])
        self.assertNotIn("follow", anonymous[str(profile_activity.pk)]["owner"])
        self.assertNotIn("follow", anonymous[str(space_activity.pk)]["owner"])

        before, _ = _public_owner_facts(activity_ids, [], profile=self.viewer)
        self.assertEqual(
            before[str(profile_activity.pk)]["owner"]["follow"],
            {"followed": False, "can_toggle": True},
        )
        self.assertEqual(
            before[str(space_activity.pk)]["owner"]["follow"],
            {"followed": False, "can_toggle": True},
        )
        ProfileFollow.objects.create(user=self.viewer, organizer_profile=self.publisher)
        OrganizationFollow.objects.create(user=self.viewer, organization=self.space)
        after, _ = _public_owner_facts(activity_ids, [], profile=self.viewer)
        self.assertTrue(after[str(profile_activity.pk)]["owner"]["follow"]["followed"])
        self.assertTrue(after[str(space_activity.pk)]["owner"]["follow"]["followed"])
        own, _ = _public_owner_facts([profile_activity.pk], [], profile=self.publisher)
        self.assertNotIn("follow", own[str(profile_activity.pk)]["owner"])
