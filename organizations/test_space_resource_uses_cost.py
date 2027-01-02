from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.models.signals import post_init
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from activities.models import Activity
from authorization.constants import PermissionCode, SystemRoleCode
from authorization.services import (
    can, create_custom_space_role, grant_activity_role, grant_space_role,
)
from organizations.services import create_organization
from presentations.asset_models import PresentationAsset
from presentations.enums import Provenance
from presentations.media_models import (
    PresentationMediaPurpose, PresentationMediaState, PresentationMediaUse,
)
from subscriptions.models import FeatureDefinition
from subscriptions.runtime_services import create_entitlement_grant


class SpaceResourceUsesCostTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_user(username="resource-cost-owner")
        self.reader = users.create_user(username="resource-cost-reader")
        self.space = create_organization(creator=self.owner, name="Synthetic resource costs")
        self.url = f"/api/v1/organizations/workspaces/{self.space.slug}/us/resources/?kind=asset"
        self.client = APIClient()
        self.now = timezone.now()
        self.activities = [
            Activity.objects.create(title=f"Activity {index:02d}", created_by=self.owner, space=self.space)
            for index in range(26)
        ]

    def _asset(self, index, count):
        asset = PresentationAsset.objects.create(
            provenance=Provenance.SPACE, owner_space=self.space, uploaded_by=self.owner,
            mime_type="image/png", size=4, checksum="a"*64,
        )
        PresentationAsset.objects.filter(pk=asset.pk).update(
            created_at=self.now + timedelta(seconds=index),
        )
        uses = []
        for number, activity in enumerate(self.activities[:count]):
            row = PresentationMediaUse.objects.create(
                activity=activity, asset=asset, purpose=PresentationMediaPurpose.UNDERSTAND,
                alt_text=f"Image {index:02d} {number:02d}", created_by=self.owner,
            )
            PresentationMediaUse.objects.filter(pk=row.pk).update(
                updated_at=self.now + timedelta(seconds=number),
            )
            uses.append(row)
        # A historical retired usage may have the latest timestamp but cannot
        # enter the active/non-retired candidate window.
        retired = PresentationMediaUse.objects.create(
            activity=self.activities[-1], asset=asset, purpose=PresentationMediaPurpose.UNDERSTAND,
            alt_text="Retired historic usage", created_by=self.owner,
        )
        PresentationMediaUse.objects.filter(pk=retired.pk).update(
            state=PresentationMediaState.RETIRED,
            updated_at=self.now + timedelta(days=1),
        )
        return asset, list(reversed(uses))[:20]

    def test_asset_page_batches_only_twenty_non_retired_uses_per_returned_asset(self):
        pairs = [self._asset(index, 25 if index == 20 else 2) for index in range(21)]
        expected = {str(asset.pk): uses for asset, uses in pairs}
        self.client.force_authenticate(self.owner)
        loaded = []

        def observe(sender, instance, **kwargs):
            loaded.append(instance.pk)

        post_init.connect(observe, sender=PresentationMediaUse)
        try:
            with CaptureQueriesContext(connection) as queries:
                first = self.client.get(self.url)
            first_sql = list(queries.captured_queries)
            first_loaded = loaded[:]
            loaded.clear()
            with CaptureQueriesContext(connection) as queries:
                second = self.client.get(self.url + "&offset=20")
            second_sql = list(queries.captured_queries)
            second_loaded = loaded[:]
        finally:
            post_init.disconnect(observe, sender=PresentationMediaUse)

        ordered = [str(asset.pk) for asset, _ in reversed(pairs)]
        for label, response, ids, loaded, sql in (
            ("first", first, ordered[:20], first_loaded, first_sql),
            ("continuation", second, ordered[20:], second_loaded, second_sql),
        ):
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response["Cache-Control"], "private, no-store")
            self.assertEqual(response.data["count"], 21)
            self.assertEqual([row["id"] for row in response.data["items"]], ids)
            expected_uses = set()
            for item in response.data["items"]:
                uses = expected[item["id"]]
                self.assertEqual(item["metadata"]["use_count"], len(uses))
                self.assertEqual(
                    [row["id"] for row in item["metadata"]["uses"]],
                    [str(use.pk) for use in uses],
                )
                self.assertEqual(item["title"], uses[0].alt_text)
                expected_uses.update(str(use.pk) for use in uses)
            self.assertNotIn("Retired historic usage", str(response.data))
            queries = sum(PresentationMediaUse._meta.db_table in row["sql"] for row in sql)
            print(
                f"SPACE_RESOURCE_USES {label} total_sql={len(sql)} "
                f"media_sql={queries} media_loaded={len(loaded)}"
            )
            with self.subTest(label=label):
                self.assertEqual({str(pk) for pk in loaded}, expected_uses)
                self.assertEqual(len(loaded), len(expected_uses))
                self.assertEqual(queries, 1)
        self.assertTrue(first.data["has_more"])
        self.assertEqual(first.data["next_offset"], 20)
        self.assertFalse(second.data["has_more"])

    def test_permission_check_remains_after_non_retired_candidate_window(self):
        asset, expected = self._asset(0, 25)
        # Existing custom-role entitlement and canonical owner services form
        # a synthetic asset manager who is not a reader of all Activities.
        create_entitlement_grant(
            feature=FeatureDefinition.objects.get(code="custom_roles"), value=True,
            space=self.space, granted_by=self.owner, reason="Synthetic qualification",
        )
        role = create_custom_space_role(
            actor=self.owner, space=self.space, code="media-manager",
            name="Synthetic media manager", permission_codes=[PermissionCode.SPACE_MANAGE],
        )
        grant_space_role(profile=self.reader, space=self.space, role=role, granted_by=self.owner)
        inside = expected[0].activity
        outside = self.activities[0]
        for activity in (inside, outside):
            grant_activity_role(
                profile=self.reader, activity=activity,
                role_code=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner,
            )
        self.assertTrue(can(self.reader, PermissionCode.ACTIVITY_VIEW, activity=inside))
        self.assertTrue(can(self.reader, PermissionCode.ACTIVITY_VIEW, activity=outside))
        self.assertFalse(can(self.reader, PermissionCode.ACTIVITY_VIEW, activity=expected[1].activity))
        self.client.force_authenticate(self.reader)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200, response.data)
        row = response.data["items"][0]
        self.assertEqual(row["id"], str(asset.pk))
        self.assertEqual(row["metadata"]["use_count"], 1)
        self.assertEqual(
            [use["id"] for use in row["metadata"]["uses"]], [str(expected[0].pk)],
        )
        self.assertEqual(row["title"], expected[0].alt_text)
        self.assertNotIn(outside.title, str(row["metadata"]["uses"]))
        self.assertNotIn(expected[1].activity.title, str(row["metadata"]["uses"]))
