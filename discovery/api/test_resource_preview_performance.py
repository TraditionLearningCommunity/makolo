from datetime import timedelta
from time import perf_counter
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.utils import timezone

from accounts.models import UserProfile
from activities.models import Activity, ActivityStatus, ActivityVisibility, Occurrence
from preparation.models import ActivityResource, ResourceKind, ResourceStatus, ResourceVisibility

from .composition import _activity_resource_previews


class DiscoveryResourcePreviewPerformanceTests(TestCase):
    def test_scoped_preview_loads_only_admitted_occurrence_resources(self):
        owner = get_user_model().objects.create_user(
            username="resource-scope-owner", email="resource-scope-owner@example.test",
            password="Synthetic-Only!",
        )
        UserProfile.objects.update_or_create(
            user=owner, defaults={"public_profile": True, "searchable": True},
        )
        activity = Activity.objects.create(
            owner_profile=owner, created_by=owner, title="Resource scope",
            status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC,
        )
        now = timezone.now()
        included = Occurrence.objects.create(activity=activity, start_at=now + timedelta(days=1), end_at=now + timedelta(days=1, hours=1))
        excluded = Occurrence.objects.create(activity=activity, start_at=now + timedelta(days=2), end_at=now + timedelta(days=2, hours=1))

        def resource(key, occurrence=None, visibility=ResourceVisibility.PUBLIC):
            return ActivityResource.objects.create(
                activity=activity, occurrence=occurrence, key=key, title=key,
                kind=ResourceKind.TEXT, text_content="Préparation du participant. " * 200,
                status=ResourceStatus.PUBLISHED, visibility=visibility,
                created_by=owner, published_at=now,
            )

        common = resource("common")
        admitted = resource("admitted", included)
        resource("private", included, ResourceVisibility.PARTICIPANT)
        resource("other", excluded)
        counts = []
        previous = None
        for extra in (0, 100):
            for ix in range(extra):
                resource(f"other-{ix:03d}", excluded)
            rows = 0
            sqls = 0
            original_from_db = ActivityResource.from_db

            def count_row(*args, **kwargs):
                nonlocal rows
                rows += 1
                return original_from_db(*args, **kwargs)

            def count_sql(execute, sql, params, many, context):
                nonlocal sqls
                sqls += 1
                return execute(sql, params, many, context)

            start = perf_counter()
            with patch.object(ActivityResource, "from_db", side_effect=count_row), connection.execute_wrapper(count_sql):
                result = _activity_resource_previews(
                    [activity.pk], occurrence_scope={str(activity.pk): {str(included.pk)}},
                )[str(activity.pk)]
            self.assertEqual({row["id"] for row in result}, {str(common.pk), str(admitted.pk)})
            if previous is not None:
                self.assertEqual(result, previous)
            previous = result
            counts.append(rows)
            print(f"DISCOVERY_RESOURCE_SCOPE extra={extra} rows={rows} sql={sqls} elapsed_ms={(perf_counter()-start)*1000:.2f}")
        self.assertEqual(counts, [2, 2])
        # A caller requesting an unscoped catalogue still receives all public identities.
        unscoped = _activity_resource_previews([activity.pk])[str(activity.pk)]
        self.assertEqual(len(unscoped), 103)
