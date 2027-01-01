from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from access.models import Access, AccessStatus, AccessUse, AccessUseResult
from activities.models import Activity, ActivityStatus
from core.api import history_projection
from journeys.models import Journey, JourneyStatus, WorkflowKind
from obtention.models import ObtentionModeCode
from obtention.services import create_obtention
from rest_framework.test import APIClient


class HistoryWindowCostTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_user(username="history-cost-owner")
        self.host = users.create_user(username="history-cost-host")
        self.activity = Activity.objects.create(
            title="Synthetic history",
            created_by=self.host,
            owner_profile=self.host,
            status=ActivityStatus.PUBLISHED,
        )
        self.now = timezone.now()
        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    def test_deep_mixed_window_serializes_only_selected_rows(self):
        expected = []
        for index in range(40):
            at = self.now - timedelta(hours=2 * index + 2)
            access = Access.objects.create(
                beneficiary=self.owner, activity=self.activity, status=AccessStatus.USED,
            )
            AccessUse.objects.create(
                access=access, result=AccessUseResult.ACCEPTED, used_at=at,
            )
            journey = Journey.objects.create(
                initiated_by=self.owner, beneficiary=self.owner, activity=self.activity,
                workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.FULFILLED,
                fulfilled_at=at - timedelta(hours=1),
            )
            expected.extend([("access", str(access.pk)), ("journey", str(journey.pk))])

        with (
            patch.object(history_projection, "_access_item", wraps=history_projection._access_item) as access_render,
            patch.object(history_projection, "_journey_item", wraps=history_projection._journey_item) as journey_render,
            CaptureQueriesContext(connection) as queries,
        ):
            first = self.client.get("/api/v1/me/history/?limit=10")
            first_queries = list(queries.captured_queries)
            first_renders = access_render.call_count + journey_render.call_count
            access_render.reset_mock()
            journey_render.reset_mock()
        with (
            patch.object(history_projection, "_access_item", wraps=history_projection._access_item) as access_render,
            patch.object(history_projection, "_journey_item", wraps=history_projection._journey_item) as journey_render,
            CaptureQueriesContext(connection) as queries,
        ):
            deep = self.client.get("/api/v1/me/history/?offset=30&limit=10")
            deep_queries = list(queries.captured_queries)
            deep_renders = access_render.call_count + journey_render.call_count

        for label, response, offset, captured, renders in (
            ("first", first, 0, first_queries, first_renders),
            ("deep", deep, 30, deep_queries, deep_renders),
        ):
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Cache-Control"], "private, no-store")
            data = response.json()["data"]
            self.assertEqual(data["page"], {"count": 80, "offset": offset, "limit": 10, "has_more": True})
            self.assertEqual(
                [(row["kind"], row["source"]["id"]) for row in data["items"]],
                expected[offset:offset + 10],
            )
            self.assertTrue(all(row["representation"]["vertical"] == "generic" for row in data["items"]))
            self.assertTrue(all(row["time_quality"] == "owner_event" for row in data["items"]))
            details_queries = sum('FROM "obtention_obtentiondetails"' in query["sql"] for query in captured)
            print(f"HISTORY_COST {label} sql={len(captured)} detail_queries={details_queries} renders={renders}")
            with self.subTest(label=label):
                self.assertEqual(renders, 10)
                self.assertEqual(details_queries, 0)

    def test_actual_obtention_vocabulary_is_preserved(self):
        obtention = create_obtention(
            actor=self.host,
            title="Synthetic equipment loan",
            targets=[{"title": "Equipment", "quantity": "1", "unit": "pièce"}],
            modes=[ObtentionModeCode.BORROW],
            result_label="Equipment returned",
            status=ActivityStatus.PUBLISHED,
        )
        access = Access.objects.create(
            beneficiary=self.owner, activity=obtention.activity, status=AccessStatus.USED,
        )
        AccessUse.objects.create(
            access=access, result=AccessUseResult.ACCEPTED, used_at=self.now - timedelta(hours=1),
        )
        response = self.client.get("/api/v1/me/history/?type=accesses")
        self.assertEqual(response.status_code, 200)
        row = response.json()["data"]["items"][0]
        self.assertEqual(row["source"]["id"], str(access.pk))
        self.assertEqual(row["representation"], {"vertical": "obtention", "label": "Droit d'usage"})
