from datetime import timedelta
from time import perf_counter

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.models import Mandate
from authorization.services import grant_activity_role, grant_space_role
from organizations.console_context import authorized_space_ids, has_space_authority
from organizations.models import Organization


class MeCollectivesPerformanceTests(TestCase):
    def test_portrait_query_growth_and_live_owner_authority(self):
        User = get_user_model()
        viewer = User.objects.create_user(username="portrait-viewer", email="portrait-viewer@example.test", password="Synthetic-Only!")
        other = User.objects.create_user(username="portrait-other", email="portrait-other@example.test", password="Synthetic-Only!")
        self.client.force_login(viewer)
        spaces = []
        mandates = []
        foreign = Organization.objects.create(name="Foreign", slug="portrait-foreign", created_by=other, public_profile=False, description="Foreign opaque")
        counts = []
        for total in (2, 20):
            for ix in range(len(spaces), total):
                space = Organization.objects.create(
                    name=f"Space {ix:02d}", slug=f"portrait-{ix:02d}", created_by=other,
                    public_profile=False, description=f"Private portrait {ix:02d}",
                )
                spaces.append(space)
                activity = Activity.objects.create(created_by=other, space=space, title=f"Activity {ix}")
                grant_activity_role(profile=viewer, activity=activity)
                if ix % 2 == 0:
                    mandates.append(grant_space_role(profile=viewer, space=space, role=SystemRoleCode.SPACE_OWNER))
            sqls = 0

            def count_sql(execute, sql, params, many, context):
                nonlocal sqls
                sqls += 1
                return execute(sql, params, many, context)

            start = perf_counter()
            with connection.execute_wrapper(count_sql):
                response = self.client.get(reverse("personal-projections:collectives"))
                self.assertEqual(response.status_code, 200)
            elapsed = perf_counter() - start
            rows = {row["id"]: row for row in response.json()["data"]["authorized_spaces"]["items"]}
            self.assertEqual(set(rows), {str(pk) for pk in authorized_space_ids(viewer)})
            self.assertEqual(len(rows), total)
            self.assertNotIn(str(foreign.pk), rows)
            for space in spaces:
                self.assertEqual(rows[str(space.pk)]["description"], space.description if has_space_authority(viewer, space) else "")
            counts.append(sqls)
            print(f"ME_COLLECTIVES spaces={total} sql={sqls} elapsed_ms={elapsed*1000:.2f} bytes={len(response.content)}")
        self.assertLessEqual(counts[1], counts[0] + 2)
        # Activity mandate continues to allow context, not the private bio.
        Mandate.objects.filter(pk=mandates[0].pk).update(valid_until=timezone.now() - timedelta(seconds=1))
        self.assertFalse(has_space_authority(viewer, spaces[0]))
        rows = {row["id"]: row for row in self.client.get(reverse("personal-projections:collectives")).json()["data"]["authorized_spaces"]["items"]}
        self.assertEqual(rows[str(spaces[0].pk)]["description"], "")
