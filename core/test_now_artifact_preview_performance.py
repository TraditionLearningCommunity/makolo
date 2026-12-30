from datetime import timedelta
from time import perf_counter
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity
from journeys.collaboration_models import (
    JourneyArtifact, JourneyArtifactSensitivity, JourneyArtifactStatus, JourneyStep,
)
from journeys.models import Journey, JourneyStatus, WorkflowKind


class NowArtifactPreviewPerformanceTests(TestCase):
    def test_now_media_reads_only_top_three_for_each_owner_journey(self):
        User = get_user_model()
        viewer = User.objects.create_user(username="media-preview-viewer", email="media-preview-viewer@example.test", password="Synthetic-Only!")
        other = User.objects.create_user(username="media-preview-other", email="media-preview-other@example.test", password="Synthetic-Only!")
        activity = Activity.objects.create(created_by=viewer, owner_profile=viewer, title="Documents de préparation")
        observed_at = timezone.now()
        journeys = [
            Journey.objects.create(initiated_by=viewer, beneficiary=beneficiary, activity=activity,
                                   workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.APPROVED)
            for beneficiary in (viewer, viewer, other)
        ]
        for journey in journeys:
            JourneyStep.objects.create(journey=journey, title="Préparer la pièce", position=10,
                                       is_required=True, due_at=observed_at + timedelta(minutes=30),
                                       created_by=viewer)

        def artifact(journey, title, *, offset, file_name="fixtures/synthetic.pdf",
                     status=JourneyArtifactStatus.DRAFT,
                     sensitivity=JourneyArtifactSensitivity.NORMAL):
            return JourneyArtifact(
                journey=journey, title=title, kind="other", file=file_name, size=123,
                mime_type="application/pdf", content_hash="0" * 64,
                uploaded_by=viewer, uploaded_at=observed_at + timedelta(seconds=offset),
                status=status, sensitivity=sensitivity,
            )

        initial = []
        expected = set()
        for ix, journey in enumerate(journeys):
            records = [
                artifact(journey, f"Visible {ix}-{n}", offset=n)
                for n in range(4)
            ]
            initial.extend(records)
            if ix < 2:
                expected.update(f"journey_artifact:{r.pk}" for r in records[-3:])
            initial.extend([
                artifact(journey, f"Restricted {ix}", offset=9, sensitivity=JourneyArtifactSensitivity.RESTRICTED),
                artifact(journey, f"Replaced {ix}", offset=8, status=JourneyArtifactStatus.SUPERSEDED),
                artifact(journey, f"Missing {ix}", offset=7, file_name=""),
            ])
        # Read-model fixture only. These are metadata for stored-file references;
        # no file is served in this test. Existing NowMediaEntryTests exercise bytes.
        JourneyArtifact.objects.bulk_create(initial)
        self.client.force_login(viewer)
        counts = []
        previous_bindings = None
        for historical in (0, 100):
            JourneyArtifact.objects.bulk_create([
                artifact(journey, f"Historical {index}-{n}", offset=-n-1)
                for index, journey in enumerate(journeys)
                for n in range(historical)
            ])
            row_count = 0
            query_count = 0
            original_from_db = JourneyArtifact.from_db

            def count_row(*args, **kwargs):
                nonlocal row_count
                row_count += 1
                return original_from_db(*args, **kwargs)

            def count_sql(execute, sql, params, many, context):
                nonlocal query_count
                query_count += 1
                return execute(sql, params, many, context)

            start = perf_counter()
            with patch.object(JourneyArtifact, "from_db", side_effect=count_row), connection.execute_wrapper(count_sql):
                response = self.client.get(reverse("personal-projections:now"))
                self.assertEqual(response.status_code, 200)
            elapsed = perf_counter() - start
            data = response.json()["data"]
            bindings = [
                binding for item in data["items"]
                for binding in item.get("media_bindings", [])
                if binding["resource_ref"].startswith("journey_artifact:")
            ]
            self.assertEqual({binding["resource_ref"] for binding in bindings}, expected)
            if previous_bindings is not None:
                self.assertEqual(bindings, previous_bindings)
            previous_bindings = bindings
            counts.append(row_count)
            print(f"NOW_ARTIFACT_PREVIEW history_per_journey={historical} rows={row_count} "
                  f"sql={query_count} elapsed_ms={elapsed * 1000:.2f} bytes={len(response.content)}")
        self.assertEqual(counts, [6, 6])
