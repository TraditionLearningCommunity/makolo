from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.models.signals import post_init
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, grant_space_role
from journeys.collaboration_models import JourneyBlocker, JourneyBlockerStatus
from journeys.models import Journey, JourneyStatus, WorkflowKind
from organizations.models import Organization
from services.models import ServiceDetails, ServiceKind


class SpaceWorkBlockerCostTests(TestCase):
    def test_registration_and_service_blocker_preview_uses_one_active_read_per_family(self):
        users = get_user_model().objects
        owner = users.create_user(username="work-cost-owner")
        learner = users.create_user(username="work-cost-learner")
        space = Organization.objects.create(name="Synthetic Space", slug="work-cost", created_by=owner)
        grant_space_role(
            profile=owner, space=space, role=SystemRoleCode.SPACE_OWNER, granted_by=owner,
        )
        activity = Activity.objects.create(title="Synthetic Activity", created_by=owner, space=space)
        ServiceDetails.objects.create(activity=activity, service_kind=ServiceKind.ADMINISTRATIVE_SUPPORT)
        grant_activity_role(
            profile=owner, activity=activity, role_code=SystemRoleCode.ACTIVITY_SERVICE_MANAGER, granted_by=owner,
        )

        expected = {}
        now = timezone.now()
        for workflow, count in ((WorkflowKind.REGISTRATION, 24), (WorkflowKind.SERVICE, 8)):
            for index in range(count):
                status = JourneyStatus.SUBMITTED if index == 0 else JourneyStatus.IN_PROGRESS
                journey = Journey.objects.create(
                    initiated_by=learner, beneficiary=learner, activity=activity,
                    workflow=workflow, status=status,
                )
                active = []
                if index % 2 == 0:
                    active = [
                        JourneyBlocker.objects.create(
                            journey=journey, title="Synthetic blocker",
                            detected_at=now - timedelta(minutes=minutes),
                        )
                        for minutes in (5, 10)
                    ]
                for closed_status in (JourneyBlockerStatus.RESOLVED, JourneyBlockerStatus.WAIVED):
                    JourneyBlocker.objects.create(
                        journey=journey, title="Closed blocker",
                        status=closed_status, resolved_at=now,
                    )
                target = "requests" if index == 0 else "blocked" if active else "active"
                expected[str(journey.pk)] = (target, [str(blocker.pk) for blocker in active])

        client = APIClient()
        client.force_authenticate(owner)
        loaded = []

        def observe(sender, instance, **kwargs):
            loaded.append(instance.pk)

        post_init.connect(observe, sender=JourneyBlocker)
        try:
            with CaptureQueriesContext(connection) as queries:
                response = client.get("/api/v1/organizations/workspaces/work-cost/work/")
        finally:
            post_init.disconnect(observe, sender=JourneyBlocker)
        self.assertEqual(response.status_code, 200, response.data)
        actual = {}
        for section in ("requests", "blocked", "active"):
            for item in response.data["sections"][section]["items"]:
                if item["source"]["kind"] == "journey":
                    blockers = [
                        row["id"] for row in item["continuity_facet"]["blockers"]
                    ]
                    actual[item["source"]["id"]] = (section, blockers)
        self.assertEqual(actual, expected)
        self.assertNotIn("Closed blocker", str(response.data))
        self.assertNotIn("Synthetic blocker", str(response.data))
        self.assertNotIn(learner.username, str(response.data))
        active_ids = {value for _, ids in expected.values() for value in ids}
        self.assertEqual(len(active_ids), 32)
        blocker_queries = [
            query for query in queries
            if JourneyBlocker._meta.db_table in query["sql"]
        ]
        print(
            f"WORK_BLOCKERS rows={len(expected)} loaded={len(loaded)} "
            f"blocker_sql={len(blocker_queries)} total_sql={len(queries)}"
        )
        self.assertEqual({str(pk) for pk in loaded}, active_ids)
        self.assertEqual(len(loaded), len(active_ids))
        self.assertEqual(len(blocker_queries), 2)
