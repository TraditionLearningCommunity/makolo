from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from rest_framework.test import APIClient

from access.models import Access, AccessCredential, AccessStatus, AccessUse, AccessUseResult
from access.services import render_access_credential
from accounts.models import User
from activities.models import Activity, ActivityStatus, Occurrence, OccurrenceStatus
from commerce.models import CommerceOrder, PaymentMode
from journeys.models import Journey, JourneyStatus, WorkflowKind
from notifications.models import Notification


PASSWORD = "Makolo!2026-Z6-HistoryA7"


class Z6PersonalHistoryAPIContractTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = self._user("z6-history-owner")
        self.other = self._user("z6-history-other")
        self.now = timezone.now()
        self.activity = Activity.objects.create(
            title="Mémoire Z6",
            created_by=self.other,
            owner_profile=self.other,
            status=ActivityStatus.PUBLISHED,
        )
        self.future_occurrence = Occurrence.objects.create(
            activity=self.activity,
            start_at=self.now + timedelta(days=2),
            end_at=self.now + timedelta(days=2, hours=2),
            status=OccurrenceStatus.SCHEDULED,
        )
        self.past_occurrence = Occurrence.objects.create(
            activity=self.activity,
            start_at=self.now - timedelta(days=2),
            end_at=self.now - timedelta(days=2) + timedelta(hours=2),
            status=OccurrenceStatus.COMPLETED,
        )

    def _user(self, username):
        return User.objects.create_user(
            username=username,
            email=f"{username}@makolo.test",
            password=PASSWORD,
        )

    def _journey(self, *, status, beneficiary=None, activity=None, fulfilled_at=None):
        return Journey.objects.create(
            initiated_by=self.owner,
            beneficiary=beneficiary or self.owner,
            activity=activity or self.activity,
            occurrence=self.past_occurrence,
            workflow=WorkflowKind.REGISTRATION,
            status=status,
            fulfilled_at=fulfilled_at,
        )

    def test_history_requires_authentication_and_rejects_profile_override(self):
        response = self.client.get("/api/v1/me/history/")
        self.assertEqual(response.status_code, 401)

        self.client.force_authenticate(self.owner)
        response = self.client.get(
            f"/api/v1/me/history/?profile_id={self.other.pk}"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "validation_error")

    def test_empty_history_is_stable_and_private(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/history/")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["meta"]["projection"], "personal.history")
        self.assertEqual(payload["data"]["items"], [])
        self.assertEqual(payload["data"]["page"]["count"], 0)
        self.assertEqual(response["Cache-Control"], "private, no-store")

    def test_active_journey_and_current_access_stay_out_of_history(self):
        self._journey(status=JourneyStatus.PENDING_PAYMENT)
        Access.objects.create(
            beneficiary=self.owner,
            activity=self.activity,
            occurrence=self.future_occurrence,
            status=AccessStatus.VALID,
        )

        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/history/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["items"], [])

    def test_history_contains_completed_journey_and_historical_access(self):
        completed_activity = Activity.objects.create(
            title="Démarche accomplie Z6",
            created_by=self.other,
            owner_profile=self.other,
            status=ActivityStatus.PUBLISHED,
        )
        journey = Journey.objects.create(
            initiated_by=self.owner,
            beneficiary=self.owner,
            activity=completed_activity,
            workflow=WorkflowKind.REGISTRATION,
            status=JourneyStatus.FULFILLED,
            fulfilled_at=self.now - timedelta(hours=4),
        )
        used = Access.objects.create(
            beneficiary=self.owner,
            activity=self.activity,
            occurrence=self.past_occurrence,
            status=AccessStatus.USED,
        )
        AccessUse.objects.create(
            access=used,
            result=AccessUseResult.ACCEPTED,
            used_at=self.now - timedelta(hours=2),
        )

        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/history/")
        self.assertEqual(response.status_code, 200)

        rows = response.json()["data"]["items"]
        refs = {(row["kind"], row["source"]["id"]) for row in rows}
        self.assertIn(("journey", str(journey.pk)), refs)
        self.assertIn(("access", str(used.pk)), refs)

        by_ref = {
            (row["kind"], row["source"]["id"]): row
            for row in rows
        }
        self.assertEqual(
            by_ref[("journey", str(journey.pk))]["links"]["detail"],
            f"/api/v1/me/journeys/{journey.pk}/",
        )
        self.assertEqual(
            by_ref[("access", str(used.pk))]["links"]["detail"],
            f"/api/v1/me/accesses/{used.pk}/",
        )

    def test_linked_journey_and_access_are_one_history_experience(self):
        journey = self._journey(
            status=JourneyStatus.FULFILLED,
            fulfilled_at=self.now - timedelta(hours=3),
        )
        access = Access.objects.create(
            beneficiary=self.owner,
            activity=self.activity,
            occurrence=self.past_occurrence,
            journey=journey,
            status=AccessStatus.USED,
        )
        AccessUse.objects.create(
            access=access,
            result=AccessUseResult.ACCEPTED,
            used_at=self.now - timedelta(hours=2),
        )

        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/history/")
        rows = [
            row
            for row in response.json()["data"]["items"]
            if row["activity"]["id"] == str(self.activity.pk)
        ]

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["kind"], "access")
        self.assertEqual(rows[0]["source"]["id"], str(access.pk))

    def test_business_timestamp_orders_journeys_not_updated_at(self):
        older = self._journey(
            status=JourneyStatus.FULFILLED,
            fulfilled_at=self.now - timedelta(days=5),
        )
        newer = self._journey(
            status=JourneyStatus.FULFILLED,
            fulfilled_at=self.now - timedelta(days=1),
        )
        Journey.objects.filter(pk=older.pk).update(updated_at=self.now)
        Journey.objects.filter(pk=newer.pk).update(
            updated_at=self.now - timedelta(days=10)
        )

        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/history/?type=journeys")
        ids = [row["source"]["id"] for row in response.json()["data"]["items"]]

        self.assertLess(ids.index(str(newer.pk)), ids.index(str(older.pk)))
        by_id = {row["source"]["id"]: row for row in response.json()["data"]["items"]}
        self.assertEqual(
            by_id[str(newer.pk)]["occurred_at"],
            newer.fulfilled_at.isoformat(),
        )

    def test_partial_legacy_terminal_journey_falls_back_without_500(self):
        legacy = self._journey(status=JourneyStatus.REJECTED)
        Journey.objects.filter(pk=legacy.pk).update(
            updated_at=self.now - timedelta(days=3)
        )

        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/history/?type=journeys")

        self.assertEqual(response.status_code, 200)
        row = next(
            item
            for item in response.json()["data"]["items"]
            if item["source"]["id"] == str(legacy.pk)
        )
        self.assertEqual(row["outcome"]["code"], JourneyStatus.REJECTED)
        self.assertIsNotNone(row["occurred_at"])

    def test_other_profile_and_buyer_only_facts_never_become_my_history(self):
        foreign = Journey.objects.create(
            initiated_by=self.other,
            beneficiary=self.other,
            activity=self.activity,
            occurrence=self.past_occurrence,
            workflow=WorkflowKind.REGISTRATION,
            status=JourneyStatus.FULFILLED,
            fulfilled_at=self.now - timedelta(hours=1),
        )
        bought_journey = Journey.objects.create(
            initiated_by=self.owner,
            beneficiary=self.other,
            activity=self.activity,
            occurrence=self.past_occurrence,
            workflow=WorkflowKind.PURCHASE,
            status=JourneyStatus.FULFILLED,
            fulfilled_at=self.now - timedelta(hours=1),
        )
        CommerceOrder.objects.create(
            journey=bought_journey,
            buyer=self.owner,
            payment_mode=PaymentMode.NONE,
            currency="USD",
            subtotal=Decimal("0.00"),
            discount_total=Decimal("0.00"),
            total=Decimal("0.00"),
        )
        bought_access = Access.objects.create(
            beneficiary=self.other,
            activity=self.activity,
            occurrence=self.past_occurrence,
            journey=bought_journey,
            status=AccessStatus.USED,
        )

        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/history/")
        rendered = str(response.json())

        self.assertNotIn(str(foreign.pk), rendered)
        self.assertNotIn(str(bought_journey.pk), rendered)
        self.assertNotIn(str(bought_access.pk), rendered)
        self.assertNotIn(self.other.email, rendered)

    def test_history_never_serializes_credentials_or_notifications(self):
        access = Access.objects.create(
            beneficiary=self.owner,
            activity=self.activity,
            occurrence=self.past_occurrence,
            status=AccessStatus.USED,
        )
        credential = AccessCredential.objects.create(access=access)
        AccessUse.objects.create(
            access=access,
            credential=credential,
            result=AccessUseResult.ACCEPTED,
            used_at=self.now - timedelta(hours=1),
        )
        notification = Notification.objects.create(
            recipient=self.owner,
            title="TRACE-TECHNIQUE-Z6",
            message="Ne doit pas devenir un fait historique.",
        )

        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/history/")
        rendered = str(response.json())

        self.assertNotIn(str(credential.public_id), rendered)
        self.assertNotIn(render_access_credential(credential), rendered)
        self.assertNotIn(notification.title, rendered)
        self.assertNotIn("credential", rendered.lower())
        self.assertNotIn("notification", rendered.lower())
        self.assertNotIn("domain_event", rendered.lower())

    def test_filters_search_and_pagination_are_stable(self):
        for index in range(28):
            activity = Activity.objects.create(
                title=f"Archive Z6 {index:02d}",
                created_by=self.other,
                owner_profile=self.other,
                status=ActivityStatus.PUBLISHED,
            )
            journey = Journey.objects.create(
                initiated_by=self.owner,
                beneficiary=self.owner,
                activity=activity,
                workflow=WorkflowKind.REGISTRATION,
                status=JourneyStatus.REJECTED,
            )
            Journey.objects.filter(pk=journey.pk).update(
                updated_at=self.now - timedelta(minutes=index)
            )

        self.client.force_authenticate(self.owner)
        first = self.client.get(
            "/api/v1/me/history/?type=journeys&q=Archive&limit=10&offset=0"
        )
        second = self.client.get(
            "/api/v1/me/history/?type=journeys&q=Archive&limit=10&offset=10"
        )
        repeat = self.client.get(
            "/api/v1/me/history/?type=journeys&q=Archive&limit=10&offset=0"
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json()["data"]["page"]["count"], 28)
        first_ids = [row["source"]["id"] for row in first.json()["data"]["items"]]
        second_ids = [row["source"]["id"] for row in second.json()["data"]["items"]]
        repeat_ids = [row["source"]["id"] for row in repeat.json()["data"]["items"]]
        self.assertEqual(first_ids, repeat_ids)
        self.assertTrue(set(first_ids).isdisjoint(second_ids))

        invalid = self.client.get("/api/v1/me/history/?limit=51")
        self.assertEqual(invalid.status_code, 400)
        invalid_type = self.client.get("/api/v1/me/history/?type=events")
        self.assertEqual(invalid_type.status_code, 400)

    def test_moi_links_to_history_without_embedding_the_collection(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["data"]["links"]["history"],
            "/api/v1/me/history/",
        )
        self.assertNotIn("history", response.json()["data"])

    def test_web_history_and_api_share_order(self):
        from django.test import Client
        from django.urls import reverse

        happened_at = self.now - timedelta(hours=3)
        used = Access.objects.create(
            beneficiary=self.owner, activity=self.activity,
            occurrence=self.past_occurrence, status=AccessStatus.USED,
        )
        AccessUse.objects.create(
            access=used, result=AccessUseResult.ACCEPTED, used_at=happened_at,
        )
        journey = self._journey(status=JourneyStatus.FULFILLED, fulfilled_at=happened_at)
        Access.objects.filter(pk=used.pk).update(created_at=self.now - timedelta(days=3))
        Journey.objects.filter(pk=journey.pk).update(created_at=self.now - timedelta(days=1))
        self.client.force_authenticate(self.owner)
        api = self.client.get("/api/v1/me/history/").json()["data"]
        refs = [(row["kind"], row["source"]["id"]) for row in api["items"]]
        self.assertEqual(refs, [("journey", str(journey.pk)), ("access", str(used.pk))])
        web_client = Client()
        web_client.force_login(self.owner)
        response = web_client.get(reverse("core:participant-history"))
        self.assertEqual(response.status_code, 200)
        web_refs = [
            (item["kind"], str(item["access_card"]["access"].pk if item["kind"] == "access"
                 else item["journey_card"]["journey"].pk))
            for item in response.context["history_items"]
        ]
        self.assertEqual(web_refs, refs)
        web_client.force_login(self.other)
        foreign = web_client.get(reverse("core:participant-history"))
        self.assertEqual(foreign.context["history_items"], [])

    def test_web_and_api_history_pagination_share_stable_tie_breaks(self):
        from django.test import Client
        from django.urls import reverse
        from core.participant_views import PERSONAL_PAGE_SIZE

        happened_at = self.now - timedelta(hours=1)
        expected_refs = []
        for index in range(PERSONAL_PAGE_SIZE + 3):
            activity = Activity.objects.create(
                title=f"Mémoire frontière {index}", created_by=self.other,
                owner_profile=self.other, status=ActivityStatus.PUBLISHED,
            )
            if index % 2:
                row = Journey.objects.create(
                    initiated_by=self.owner, beneficiary=self.owner, activity=activity,
                    workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.FULFILLED,
                    fulfilled_at=happened_at,
                )
                kind = "journey"
            else:
                row = Access.objects.create(
                    beneficiary=self.owner, activity=activity, status=AccessStatus.USED,
                )
                AccessUse.objects.create(access=row, result=AccessUseResult.ACCEPTED, used_at=happened_at)
                kind = "access"
            type(row).objects.filter(pk=row.pk).update(created_at=self.now - timedelta(days=2, seconds=-index))
            expected_refs.insert(0, (kind, str(row.pk)))
        self.client.force_authenticate(self.owner)
        web_client = Client()
        web_client.force_login(self.owner)
        all_refs = []
        for page in (1, 2):
            offset = (page - 1) * PERSONAL_PAGE_SIZE
            query = {"q": "Mémoire frontière", "type": "all"}
            api = self.client.get("/api/v1/me/history/", {
                **query, "offset": offset, "limit": PERSONAL_PAGE_SIZE,
            }).json()["data"]
            web = web_client.get(reverse("core:participant-history"), {**query, "page": page})
            refs = [(row["kind"], row["source"]["id"]) for row in api["items"]]
            web_refs = [
                (item["kind"], str(item["access_card"]["access"].pk if item["kind"] == "access"
                     else item["journey_card"]["journey"].pk))
                for item in web.context["history_items"]
            ]
            self.assertEqual(web_refs, refs)
            self.assertEqual(api["page"]["count"], len(expected_refs))
            self.assertEqual(api["page"]["has_more"], web.context["page_obj"].has_next())
            all_refs.extend(refs)
        self.assertEqual(all_refs, expected_refs)
        self.assertEqual(Access.objects.filter(beneficiary=self.owner).count(),
                         sum(kind == "access" for kind, _ in expected_refs))
        self.assertEqual(Journey.objects.filter(beneficiary=self.owner).count(),
                         sum(kind == "journey" for kind, _ in expected_refs))

    def test_web_history_empty_does_not_claim_full_coverage(self):
        from django.test import Client
        from django.urls import reverse

        self.client.force_authenticate(self.owner)
        api = self.client.get("/api/v1/me/history/").json()["data"]
        web_client = Client()
        web_client.force_login(self.owner)
        response = web_client.get(reverse("core:participant-history"))
        self.assertEqual(response.context.get("history_coverage"), api["coverage"])
        self.assertContains(response, "Les autres événements ne sont pas encore tous réunis ici.")
        empty = web_client.get(reverse("core:participant-history"), {"q": "aucun-resultat-test"})
        self.assertEqual(empty.context["history_items"], [])
        self.assertContains(empty, "Les autres événements ne sont pas encore tous réunis ici.")
        self.assertContains(empty, "Aucun accès ni démarche correspondant.")
        web_client.force_login(self.other)
        foreign = web_client.get(reverse("core:participant-history"))
        self.assertEqual(foreign.context["history_items"], [])

    def test_history_coverage_does_not_claim_exhaustiveness(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/history/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["coverage"]["state"], "partial")
        self.assertEqual(
            set(response.json()["data"]["coverage"]["owners"]),
            {"journey", "access"},
        )

    def test_journey_with_access_for_another_beneficiary_remains_personal_history(self):
        journey = self._journey(
            status=JourneyStatus.FULFILLED,
            fulfilled_at=self.now - timedelta(hours=3),
        )
        Access.objects.create(
            beneficiary=self.other,
            activity=self.activity,
            occurrence=self.past_occurrence,
            journey=journey,
            status=AccessStatus.USED,
        )
        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/history/")
        self.assertEqual(response.status_code, 200)
        ids = {row["source"]["id"] for row in response.json()["data"]["items"]}
        self.assertIn(str(journey.pk), ids)

    def test_multiple_historical_accesses_on_same_journey_are_one_memory(self):
        journey = self._journey(
            status=JourneyStatus.FULFILLED,
            fulfilled_at=self.now - timedelta(hours=3),
        )
        first = Access.objects.create(
            beneficiary=self.owner,
            activity=self.activity,
            occurrence=self.past_occurrence,
            journey=journey,
            status=AccessStatus.USED,
        )
        second = Access.objects.create(
            beneficiary=self.owner,
            activity=self.activity,
            occurrence=self.past_occurrence,
            journey=journey,
            status=AccessStatus.USED,
        )
        AccessUse.objects.create(
            access=first,
            result=AccessUseResult.ACCEPTED,
            used_at=self.now - timedelta(hours=2),
        )
        AccessUse.objects.create(
            access=second,
            result=AccessUseResult.ACCEPTED,
            used_at=self.now - timedelta(hours=1),
        )
        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/me/history/")
        self.assertEqual(response.status_code, 200)
        rows = response.json()["data"]["items"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source"]["id"], str(second.pk))
        self.assertEqual(response.json()["data"]["page"]["count"], 1)

    def test_legacy_updated_at_is_marked_unknown_without_inventing_event_time(self):
        row = self._journey(status=JourneyStatus.REJECTED)
        self.client.force_authenticate(self.owner)
        result = self.client.get("/api/v1/me/history/?type=journeys")
        self.assertEqual(result.status_code, 200)
        matching = next(
            item for item in result.json()["data"]["items"]
            if item["source"]["id"] == str(row.pk)
        )
        self.assertEqual(matching["time_quality"], "unknown_legacy")
        self.assertIsNotNone(matching["occurred_at"])
