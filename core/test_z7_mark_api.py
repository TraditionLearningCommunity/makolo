from datetime import timedelta

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from rest_framework.test import APIClient

from access.models import Access
from access.services import issue_access
from accounts.models import User
from activities.models import Activity, ActivityStatus, Occurrence, OccurrenceStatus
from discovery.models import ActivityBookmark, DiscoveryWatch
from journeys.models import Journey, JourneyStatus, WorkflowKind
from topics.models import ProfileInterest
from recognition.models import RecognitionRedemption, RewardDefinition, RewardKind
from recognition.services import get_or_create_account


PASSWORD = "Makolo!2026-Z7-MarkA8"


class Z7MakoloMarkAPIContractTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = self._user("z7-mark-user")
        self.other = self._user("z7-mark-other")
        self.activity = Activity.objects.create(
            title="Candidature Z7",
            created_by=self.other,
            owner_profile=self.other,
            status=ActivityStatus.PUBLISHED,
        )

    def _user(self, username):
        return User.objects.create_user(
            username=username,
            email=f"{username}@makolo.test",
            password=PASSWORD,
        )

    def _post(self, text, *, context=None):
        return self.client.post(
            "/api/v1/me/mark/",
            {
                "input": {"kind": "text", "value": text},
                "context": context or {},
            },
            format="json",
        )

    def test_explicit_multiple_requests_keep_original_text_and_do_not_execute_first_match(self):
        self.client.force_authenticate(self.user)
        cases = (
            ("Ajouter une activité et retrouve mon passeport", "préparer une activité", "ouvrir votre passeport"),
            ("Continue à chercher un cours et retrouve mon passeport", "préparer une veille", "ouvrir votre passeport"),
            ("Mes projets ; mes démarches", "consulter vos projets", "consulter vos démarches"),
        )
        activities = Activity.objects.count()
        watches = DiscoveryWatch.objects.count()
        for text, first, second in cases:
            with self.subTest(text=text):
                response = self._post(text)
                self.assertEqual(response.status_code, 200)
                data = response.json()["data"]
                self.assertEqual(data["state"], "needs_clarification")
                self.assertEqual(data["question"]["code"], "multiple_requests")
                self.assertIn(first, data["message"])
                self.assertIn(second, data["message"])
                self.assertIsNone(data["handoff"])
                self.assertIsNone(data["action"])
        self.assertEqual(Activity.objects.count(), activities)
        self.assertEqual(DiscoveryWatch.objects.count(), watches)

        browser = Client()
        browser.force_login(self.user)
        text = cases[0][0]
        page = browser.post(reverse("core:makolo-mark"), {"intent": text})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, text)
        self.assertContains(page, "préparer une activité")
        self.assertContains(page, "ouvrir votre passeport")

    def test_single_watch_with_conjunction_is_not_split_into_multiple_requests(self):
        self.client.force_authenticate(self.user)
        response = self._post("Continue à chercher Python et Django")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["state"], "completed")
        self.assertEqual(DiscoveryWatch.objects.filter(owner=self.user).count(), 1)

    def test_explicit_creation_and_plural_collections_open_owner_without_mutation(self):
        self.client.force_authenticate(self.user)
        cases = (
            ("Ajouter une activité", "activities", "personal_create"),
            ("Retrouve mes démarches", "journey", "ongoing"),
            ("Mes projets encours", "objectives", "projects"),
            ("Mes dossiers", "objectives", "dossiers"),
        )
        before = Activity.objects.count()
        for text, owner, surface in cases:
            with self.subTest(text=text):
                response = self._post(text)
                self.assertEqual(response.status_code, 200)
                data = response.json()["data"]
                self.assertEqual(data["state"], "resolved")
                self.assertEqual(data["handoff"], {"owner": owner, "surface": surface})
                self.assertIsNone(data["question"])
                self.assertIsNone(data["action"])
        self.assertEqual(Activity.objects.count(), before)

    def test_explicit_personal_activity_collection_follows_existing_owner(self):
        mine = Activity.objects.create(
            title="Atelier personnel de recette",
            created_by=self.user,
            owner_profile=self.user,
            status=ActivityStatus.DRAFT,
        )
        self.client.force_authenticate(self.user)
        browser = Client()
        browser.force_login(self.user)
        before = Activity.objects.count()
        api_url = reverse("activities_api:personal")
        web_url = reverse("activities:personal")
        for text in ("Mes activités", "Retrouve mes activités", "Ouvre mes activités", "Montre mes activités"):
            with self.subTest(text=text):
                response = self._post(text)
                self.assertEqual(response.status_code, 200)
                data = response.json()["data"]
                self.assertEqual(data["state"], "resolved")
                self.assertEqual(data["handoff"], {"owner": "activities", "surface": "personal_activities"})
                self.assertIsNone(data["question"])
                self.assertIsNone(data["action"])
                self.assertNotIn("id", data["result"])
                self.assertNotIn("count", data["result"])
                self.assertEqual(data["links"]["detail"], api_url)
        result = self.client.get(api_url)
        self.assertContains(result, mine.title)
        self.assertNotContains(result, self.activity.title)
        result = browser.post(reverse("core:makolo-mark"), {"intent": "Mes activités"})
        self.assertRedirects(result, web_url)
        self.assertContains(browser.get(web_url), mine.title)
        self.assertNotContains(browser.get(web_url), self.activity.title)
        self.assertEqual(Activity.objects.count(), before)
        for text in ("Je ne veux pas ouvrir mes activités", "Mes activités à modifier"):
            self.assertNotEqual(self._post(text).json()["data"].get("handoff"),
                                {"owner": "activities", "surface": "personal_activities"})

    def test_explicit_access_collection_does_not_choose_one_or_expose_foreign_access(self):
        other_activity = Activity.objects.create(
            title="Autre accès personnel de recette", created_by=self.other,
            owner_profile=self.other, status=ActivityStatus.PUBLISHED,
        )
        mine = issue_access(beneficiary=self.user, activity=self.activity,
                            source_key="mark-collection-first")
        second = issue_access(beneficiary=self.user, activity=other_activity,
                             source_key="mark-collection-second")
        foreign_activity = Activity.objects.create(
            title="Activité étrangère de recette", created_by=self.other,
            owner_profile=self.other, status=ActivityStatus.PUBLISHED,
        )
        foreign = issue_access(beneficiary=self.other, activity=foreign_activity,
                               source_key="mark-collection-foreign")
        self.client.force_authenticate(self.user)
        browser = Client()
        browser.force_login(self.user)
        before = Access.objects.count()
        owner_api = reverse("personal-projections:accesses")
        owner_web = reverse("core:participant-accesses")
        for text in ("Mes accès", "Retrouve mes accès", "Montre mes accès", "Mes billets", "Ouvre mes tickets"):
            with self.subTest(text=text):
                response = self._post(text)
                self.assertEqual(response.status_code, 200)
                data = response.json()["data"]
                self.assertEqual(data["state"], "resolved")
                self.assertEqual(data["handoff"], {"owner": "access", "surface": "personal_accesses"})
                self.assertIsNone(data["question"])
                self.assertIsNone(data["action"])
                self.assertNotIn("id", data["result"])
                self.assertNotIn("count", data["result"])
                self.assertNotContains(response, str(foreign.pk))
                self.assertEqual(data["links"]["detail"], owner_api)
        owner_response = self.client.get(owner_api)
        self.assertContains(owner_response, str(mine.pk))
        self.assertContains(owner_response, str(second.pk))
        self.assertNotContains(owner_response, str(foreign.pk))
        self.assertRedirects(browser.post(reverse("core:makolo-mark"), {"intent": "Mes accès"}), owner_web)
        self.assertContains(browser.get(owner_web), other_activity.title)
        self.assertNotContains(browser.get(owner_web), foreign_activity.title)

        singular = self._post("Retrouve mon accès").json()["data"]
        self.assertEqual(singular["state"], "needs_clarification")
        foreign_response = self._post("Retrouve mes accès", context={
            "selected": {"kind": "access", "id": str(foreign.pk)},
        })
        self.assertEqual(foreign_response.json()["data"]["state"], "unknown")
        self.assertNotContains(foreign_response, str(foreign.pk))
        self.assertEqual(Access.objects.count(), before)

    def test_collection_verbs_and_existing_temporal_variants_do_not_select_one_project(self):
        self.client.force_authenticate(self.user)
        for text, owner, surface in (
            ("Retrouve mes démarches en cours", "journey", "ongoing"),
            ("Ouvre mes projets en cours", "objectives", "projects"),
            ("Montre mes dossiers encours", "objectives", "dossiers"),
        ):
            with self.subTest(text=text):
                data = self._post(text).json()["data"]
                self.assertEqual(data["state"], "resolved")
                self.assertEqual(data["handoff"], {"owner": owner, "surface": surface})
                self.assertIsNone(data["question"])
                self.assertNotIn("count", data["result"])

    def test_negated_activity_creation_is_not_a_creation_handoff(self):
        self.client.force_authenticate(self.user)
        data = self._post("Je ne veux pas ajouter une activité").json()["data"]
        self.assertNotEqual(data.get("handoff"), {
            "owner": "activities", "surface": "personal_create",
        })

    def test_mark_requires_authentication_and_uses_z_envelope(self):
        response = self._post("Trouve une bourse")
        self.assertEqual(response.status_code, 401)

        self.client.force_authenticate(self.user)
        response = self._post("Trouve une bourse")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["meta"]["projection"], "personal.mark")
        self.assertEqual(payload["meta"]["scope"], "personal")
        self.assertEqual(payload["data"]["state"], "resolved")

    def test_open_search_routes_to_discover_without_mutation(self):
        self.client.force_authenticate(self.user)

        response = self._post("Trouve une bourse")
        data = response.json()["data"]

        self.assertEqual(data["understanding"]["intent"], "discover_search")
        self.assertEqual(data["handoff"]["owner"], "discovery")
        self.assertIn("/api/v1/discovery/items/?q=", data["links"]["collection"])
        self.assertFalse(ActivityBookmark.objects.filter(user=self.user).exists())
        self.assertFalse(DiscoveryWatch.objects.filter(owner=self.user).exists())
        self.assertFalse(ProfileInterest.objects.filter(profile=self.user).exists())
        self.assertFalse(Journey.objects.filter(beneficiary=self.user).exists())

    def test_retrieve_saved_does_not_become_open_search(self):
        self.client.force_authenticate(self.user)

        response = self._post("Retrouve la bourse que j'avais sauvegardée")
        data = response.json()["data"]

        self.assertEqual(data["understanding"]["intent"], "retrieve_saved")
        self.assertEqual(data["handoff"]["surface"], "saved")
        self.assertEqual(data["links"]["detail"], "/api/v1/me/considerations/")

    def test_history_and_passport_route_to_existing_personal_surfaces(self):
        self.client.force_authenticate(self.user)

        history = self._post("Retrouve mon historique").json()["data"]
        self.assertEqual(history["understanding"]["intent"], "retrieve_history")
        self.assertEqual(history["links"]["detail"], "/api/v1/me/history/")

        passport = self._post("Montre mon passeport").json()["data"]
        self.assertEqual(passport["understanding"]["intent"], "retrieve_passport")
        self.assertEqual(passport["links"]["detail"], "/api/v1/me/passport/")

    def test_recognition_redemption_requires_confirmation_and_reuses_owner_idempotence(self):
        account = get_or_create_account(profile=self.user)
        account.points_balance = 100
        account.lifetime_earned = 100
        account.save(
            update_fields=["points_balance", "lifetime_earned", "updated_at"]
        )
        reward = RewardDefinition.objects.create(
            code="z7-mark-reward",
            version=1,
            name="Reward Z7",
            kind=RewardKind.OTHER,
            points_cost=20,
            beneficiary_allowed=True,
            fulfillment={"owner_domain": "z7-test"},
        )
        selected = {
            "selected": {
                "kind": "recognition_reward",
                "id": str(reward.pk),
            }
        }
        self.client.force_authenticate(self.user)

        pending = self._post("Utilise cette récompense", context=selected)
        pending_data = pending.json()["data"]
        self.assertEqual(pending_data["state"], "needs_confirmation")
        self.assertEqual(pending_data["action"]["code"], "redeem_recognition")
        self.assertEqual(RecognitionRedemption.objects.count(), 0)

        context = {
            **selected,
            "confirmation": {
                "code": "redeem_recognition",
                "target_id": str(reward.pk),
            },
            "idempotency_key": "z7-mark-redeem-1",
        }
        first = self._post("Utilise cette récompense", context=context)
        second = self._post("Utilise cette récompense", context=context)
        first_data = first.json()["data"]
        second_data = second.json()["data"]

        self.assertEqual(first_data["state"], "completed")
        self.assertEqual(second_data["state"], "completed")
        self.assertEqual(
            first_data["result"]["redemption"]["id"],
            second_data["result"]["redemption"]["id"],
        )
        self.assertEqual(
            RecognitionRedemption.objects.filter(owner_account=account).count(),
            1,
        )
        account.refresh_from_db()
        self.assertEqual(account.points_balance, 80)

    def test_access_retrieve_is_personal_and_foreign_context_does_not_leak(self):
        occurrence = Occurrence.objects.create(
            activity=self.activity,
            start_at=timezone.now(),
            status=OccurrenceStatus.SCHEDULED,
        )
        mine = issue_access(
            beneficiary=self.user,
            activity=self.activity,
            occurrence=occurrence,
            source_key="z7:mine",
        )
        foreign = issue_access(
            beneficiary=self.other,
            activity=self.activity,
            occurrence=occurrence,
            source_key="z7:foreign",
        )
        self.client.force_authenticate(self.user)

        response = self._post("Retrouve mon accès")
        data = response.json()["data"]
        self.assertEqual(data["result"]["id"], str(mine.pk))
        self.assertNotIn(str(foreign.pk), response.content.decode())

        response = self._post(
            "Retrouve mon accès",
            context={"selected": {"kind": "access", "id": str(foreign.pk)}},
        )
        data = response.json()["data"]
        self.assertEqual(data["state"], "unknown")
        self.assertNotIn(str(foreign.pk), response.content.decode())

    def test_two_personal_journeys_require_bounded_clarification(self):
        first = Journey.objects.create(
            initiated_by=self.user,
            beneficiary=self.user,
            activity=self.activity,
            workflow=WorkflowKind.REGISTRATION,
            status=JourneyStatus.DRAFT,
        )
        second_activity = Activity.objects.create(
            title="Deuxième candidature Z7",
            created_by=self.other,
            owner_profile=self.other,
            status=ActivityStatus.PUBLISHED,
        )
        second = Journey.objects.create(
            initiated_by=self.user,
            beneficiary=self.user,
            activity=second_activity,
            workflow=WorkflowKind.REGISTRATION,
            status=JourneyStatus.DRAFT,
        )
        self.client.force_authenticate(self.user)

        response = self._post("Ouvre ma candidature")
        data = response.json()["data"]

        self.assertEqual(data["state"], "needs_clarification")
        self.assertEqual(data["question"]["code"], "which_journey")
        ids = {row["id"] for row in data["question"]["options"]}
        self.assertEqual(ids, {str(first.pk), str(second.pk)})
        self.assertLessEqual(len(data["question"]["options"]), 5)

    def test_context_spoofing_cannot_grant_space_or_profile_authority(self):
        self.client.force_authenticate(self.user)

        response = self._post(
            "Ouvre ma candidature",
            context={
                "space_id": "00000000-0000-0000-0000-000000000001",
                "profile_id": str(self.other.pk),
                "role": "owner",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(str(self.other.pk), response.content.decode())

        for key in (
            "user_id",
            "beneficiary_id",
            "subject_id",
            "space_context",
            "organization_actor",
        ):
            with self.subTest(key=key):
                attempt = self._post(
                    "Ouvre ma candidature",
                    context={key: str(self.other.pk)},
                )
                self.assertEqual(attempt.status_code, 403)
                self.assertNotIn(str(self.other.pk), attempt.content.decode())

    def test_mark_rejects_top_level_actor_override_and_is_no_store(self):
        self.client.force_authenticate(self.user)

        response = self.client.post(
            "/api/v1/me/mark/",
            {
                "input": {"kind": "text", "value": "Trouve une bourse"},
                "context": {},
                "beneficiary_id": str(self.other.pk),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertNotIn(str(self.other.pk), response.content.decode())

        safe = self._post("Trouve une bourse")
        self.assertEqual(safe.status_code, 200)
        self.assertEqual(safe["Cache-Control"], "private, no-store")

    def test_bookmark_mutation_is_explicit_idempotent_and_does_not_create_watch_interest_or_journey(self):
        Occurrence.objects.create(
            activity=self.activity,
            start_at=timezone.now() + timedelta(hours=1),
            status=OccurrenceStatus.SCHEDULED,
        )
        self.client.force_authenticate(self.user)
        context = {
            "selected": {
                "kind": "discovery_item",
                "family": "activity",
                "id": str(self.activity.pk),
            }
        }

        first = self._post("Garde cette possibilité", context=context)
        second = self._post("Garde cette possibilité", context=context)

        self.assertEqual(first.json()["data"]["state"], "completed")
        self.assertEqual(second.json()["data"]["state"], "completed")
        self.assertEqual(
            ActivityBookmark.objects.filter(
                user=self.user,
                activity=self.activity,
            ).count(),
            1,
        )
        self.assertFalse(DiscoveryWatch.objects.filter(owner=self.user).exists())
        self.assertFalse(ProfileInterest.objects.filter(profile=self.user).exists())
        self.assertFalse(Journey.objects.filter(beneficiary=self.user).exists())

    def test_watch_creation_is_idempotent_and_distinct_from_bookmark_interest_and_journey(self):
        self.client.force_authenticate(self.user)
        context = {"search": {"q": "bourse"}}

        first = self._post("Continue à chercher ça", context=context)
        second = self._post("Continue à chercher ça", context=context)

        self.assertEqual(first.json()["data"]["result"]["effect"], "watch_created")
        self.assertEqual(
            second.json()["data"]["result"]["effect"],
            "watch_already_active",
        )
        self.assertEqual(
            DiscoveryWatch.objects.filter(owner=self.user).count(),
            1,
        )
        self.assertFalse(ActivityBookmark.objects.filter(user=self.user).exists())
        self.assertFalse(ProfileInterest.objects.filter(profile=self.user).exists())
        self.assertFalse(Journey.objects.filter(beneficiary=self.user).exists())

    def test_personal_asset_phrase_does_not_create_empty_asset_or_satisfy_requirement(self):
        from personal_assets.models import PersonalAsset

        self.client.force_authenticate(self.user)
        response = self._post("Garde ce document comme ressource")
        data = response.json()["data"]

        self.assertEqual(data["state"], "unsupported")
        self.assertEqual(data["result"]["reason"], "file_ingestion_not_exposed")
        self.assertFalse(PersonalAsset.objects.filter(controller=self.user).exists())

    def test_live_context_is_participant_scoped(self):
        occurrence = Occurrence.objects.create(
            activity=self.activity,
            start_at=timezone.now(),
            status=OccurrenceStatus.SCHEDULED,
        )
        issue_access(
            beneficiary=self.user,
            activity=self.activity,
            occurrence=occurrence,
            source_key="z7:live",
        )
        foreign_activity = Activity.objects.create(
            title="Occurrence étrangère Z7",
            created_by=self.other,
            owner_profile=self.other,
            status=ActivityStatus.PUBLISHED,
        )
        foreign_occurrence = Occurrence.objects.create(
            activity=foreign_activity,
            start_at=timezone.now(),
            status=OccurrenceStatus.SCHEDULED,
        )
        issue_access(
            beneficiary=self.other,
            activity=foreign_activity,
            occurrence=foreign_occurrence,
            source_key="z7:live:foreign",
        )
        self.client.force_authenticate(self.user)

        response = self._post(
            "Je suis arrivé",
            context={"occurrence_id": str(occurrence.pk)},
        )
        self.assertEqual(response.json()["data"]["state"], "resolved")
        self.assertIn(
            str(occurrence.pk),
            response.json()["data"]["links"]["live"],
        )

        response = self._post(
            "Je suis arrivé",
            context={"occurrence_id": str(foreign_occurrence.pk)},
        )
        data = response.json()["data"]
        self.assertEqual(data["state"], "unknown")
        self.assertNotIn(str(foreign_occurrence.pk), response.content.decode())

    def test_unsupported_and_ambiguous_requests_are_honest(self):
        self.client.force_authenticate(self.user)

        unsupported = self._post("Négocie automatiquement le prix avec l'organisateur")
        self.assertEqual(unsupported.json()["data"]["state"], "unsupported")

        ambiguous = self._post("Ouvre mon truc")
        self.assertEqual(
            ambiguous.json()["data"]["state"],
            "needs_clarification",
        )

    def test_interpretation_only_request_does_not_mutate_domains(self):
        self.client.force_authenticate(self.user)

        response = self._post("J'ai reçu quelque chose, qu'est-ce que ça veut dire ?")
        self.assertEqual(
            response.json()["data"]["state"],
            "needs_clarification",
        )
        self.assertFalse(ActivityBookmark.objects.filter(user=self.user).exists())
        self.assertFalse(DiscoveryWatch.objects.filter(owner=self.user).exists())
        self.assertFalse(ProfileInterest.objects.filter(profile=self.user).exists())
        self.assertFalse(Journey.objects.filter(beneficiary=self.user).exists())

    def test_non_text_modality_is_unsupported_without_persistence(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            "/api/v1/me/mark/",
            {
                "input": {"kind": "file_reference", "value": "opaque-client-ref"},
                "context": {},
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["state"], "unsupported")
