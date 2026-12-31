"""Measure real synthetic owner admission with bounded acquisition budgets."""
import json
from datetime import timedelta
from time import perf_counter
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from activities.models import Activity
from core.api.now_acquisition import SourceAcquisition
from core.api.personal_projections import (
    NOW_LIMIT, build_personal_now_projection, now_continuation_offset,
)
from core.home_presentation import HOME_JOURNEY_CANDIDATE_LIMIT
from journeys.models import Journey, JourneyStatus, WorkflowKind


class NowAcquisitionPerformanceTests(TestCase):
    def test_first_and_next_reads_are_bounded_at_10_50_100_admitted(self):
        profile = get_user_model().objects.create_user(username="now-acquisition-performance")
        activity = Activity.objects.create(
            owner_profile=profile, created_by=profile, title="Recette synthétique",
        )
        now = timezone.now()
        counts = []
        window = SourceAcquisition.window

        def measure(state):
            scans = {}

            def measured(instance, source, queryset, **kwargs):
                result = window(instance, source, queryset, **kwargs)
                scans[source] = instance.scanned[source]
                return result

            with patch.object(SourceAcquisition, "window", measured):
                with CaptureQueriesContext(connection) as queries:
                    start = perf_counter()
                    data = build_personal_now_projection(
                        profile, observed_at=now, continuation_offset=state,
                    )
                    elapsed = perf_counter() - start
            self.assertLessEqual(len(data["items"]), NOW_LIMIT)
            self.assertLessEqual(scans.get("journey", 0), HOME_JOURNEY_CANDIDATE_LIMIT + 1)
            return data, len(queries), len(json.dumps(data, default=str).encode()), elapsed, scans

        previous = 0
        for total in (10, 50, 100):
            Journey.objects.bulk_create([
                Journey(
                    activity=activity, beneficiary=profile, initiated_by=profile,
                    workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.PENDING_APPROVAL,
                    expires_at=now - timedelta(minutes=1),
                )
                for _ in range(total - previous)
            ])
            previous = total
            data, queries, size, elapsed, scans = measure({})
            counts.append(queries)
            print(f"NOW_ACQUISITION total={total} page=first sql={queries} bytes={size} ms={elapsed * 1000:.2f} token_bytes={len((data['continuation'] or {}).get('token') or '')} candidates={scans}")
            if data["continuation"] and data["continuation"]["state"] == "more":
                state = now_continuation_offset(data["continuation"]["token"], profile=profile)
                next_page, following_queries, size, elapsed, scans = measure(state)
                print(f"NOW_ACQUISITION total={total} page=next sql={following_queries} bytes={size} ms={elapsed * 1000:.2f} token_bytes={len((next_page['continuation'] or {}).get('token') or '')} candidates={scans}")
                self.assertFalse(
                    {item["id"] for item in data["items"]}
                    & {item["id"] for item in next_page["items"]}
                )
                self.assertLessEqual(following_queries, queries + 3)
        # A larger history is not allowed to increase first-page SQL
        # round-trips in proportion to its size.
        self.assertLessEqual(counts[-1], counts[1] + 2)

    def test_over_100_silent_candidates_do_not_hide_old_required_step(self):
        from journeys.collaboration_models import JourneyStep
        profile = get_user_model().objects.create_user(username="now-acquisition-quiet")
        activity = Activity.objects.create(
            owner_profile=profile, created_by=profile, title="Recette silencieuse",
        )
        now = timezone.now()
        older = Journey.objects.create(
            activity=activity, beneficiary=profile, initiated_by=profile,
            workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED,
        )
        JourneyStep.objects.create(
            journey=older, title="Justificatif encore requis", created_by=profile,
            is_required=True, due_at=now - timedelta(days=20),
        )
        Journey.objects.bulk_create([
            Journey(
                activity=activity, beneficiary=profile, initiated_by=profile,
                workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED,
            )
            for _ in range(105)
        ])
        state = {}
        admitted = []
        for page_index in range(8):
            start = perf_counter()
            with CaptureQueriesContext(connection) as queries:
                page = build_personal_now_projection(
                    profile, observed_at=now, continuation_offset=state,
                )
            print(f"NOW_QUIET page={page_index + 1} sql={len(queries)} ms={(perf_counter() - start) * 1000:.2f}")
            admitted.extend(row["source"]["id"] for row in page["items"])
            if page["continuation"]["state"] == "end":
                self.assertEqual(page["coverage_state"], "complete")
                break
            self.assertEqual(page["coverage_state"], "partial")
            self.assertEqual(page["coverage_scope"]["kind"], "owner_traversal")
            if not page["items"]:
                self.assertEqual(page["actor_attention_state"], "unknown")
            state = now_continuation_offset(page["continuation"]["token"], profile=profile)
        self.assertEqual(page["continuation"]["state"], "end")
        self.assertEqual(admitted, [str(older.pk)])

    def test_many_required_steps_use_bounded_cursor_and_invalidate_if_anchor_changes(self):
        from django.urls import reverse
        from core.api.now_acquisition import MAX_SEEN_IDS
        from journeys.collaboration_models import JourneyStep, JourneyStepStatus
        profile = get_user_model().objects.create_user(username="now-acquisition-many-steps")
        activity = Activity.objects.create(
            owner_profile=profile, created_by=profile, title="Démarche à plusieurs étapes",
        )
        now = timezone.now()
        journey = Journey.objects.create(
            activity=activity, beneficiary=profile, initiated_by=profile,
            workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED,
        )
        steps = JourneyStep.objects.bulk_create([
            JourneyStep(
                journey=journey, title=f"Étape réellement nécessaire {i}",
                created_by=profile, is_required=True, position=i,
                due_at=now - timedelta(days=2),
            )
            for i in range(90)
        ])
        self.client.force_login(profile)
        url = reverse("personal-projections:now")
        response = self.client.get(url)
        seen = []
        anchor_token = None
        token_sizes = []
        for _ in range(12):
            self.assertEqual(response.status_code, 200)
            data = response.json()["data"]
            self.assertLessEqual(len(data["items"]), NOW_LIMIT)
            seen.extend(item["id"] for item in data["items"])
            self.assertTrue(all(item["source"]["id"] == str(journey.pk) for item in data["items"]))
            continuation = data["continuation"]
            if continuation["state"] == "end":
                break
            token = continuation["token"]
            token_sizes.append(len(token))
            state = now_continuation_offset(token, profile=profile)
            self.assertLessEqual(len(state.get("seen", [])), MAX_SEEN_IDS)
            if state.get("anchor"):
                self.assertLess(len(token), 1500)
                anchor_token = token
            response = self.client.get(url, {"continuation": token})
        print(f"NOW_MANY_STEPS admitted={len(seen)} peak_token_bytes={max(token_sizes)}")
        self.assertEqual(continuation["state"], "end")
        self.assertEqual(data["coverage_state"], "complete")
        self.assertEqual(len(seen), 90)
        self.assertEqual(len(set(seen)), 90)
        self.assertIsNotNone(anchor_token)
        # A compacted prefix cannot safely resume after owner facts change.
        JourneyStep.objects.filter(pk=steps[0].pk).update(status=JourneyStepStatus.COMPLETED)
        response = self.client.get(url, {"continuation": anchor_token})
        self.assertEqual(response.status_code, 400)
        self.assertIn("continuation", response.json())
        self.assertEqual(self.client.get(url).status_code, 200)
