from time import perf_counter

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from objectives.models import ProjectLifecycle
from objectives.selectors import visible_dossiers_for_project
from objectives.services import (
    create_dossier, create_project, link_dossier_to_project,
    set_project_lifecycle, unlink_dossier_from_project,
)


class OngoingProjectCountPerformanceTests(TestCase):
    def test_project_counts_batch_matches_owner_selector(self):
        User = get_user_model()
        viewer = User.objects.create_user(username="projects-viewer", email="projects-viewer@example.test", password="Test-Synthetic-Only!")
        other = User.objects.create_user(username="projects-other", email="projects-other@example.test", password="Test-Synthetic-Only!")
        platform = User.objects.create_user(username="projects-platform", email="projects-platform@example.test", password="Test-Synthetic-Only!")
        grant_platform_role(profile=platform, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=platform)
        self.client.force_login(viewer)
        projects = []
        counts = []
        for total in (2, 10):
            for index in range(len(projects), total):
                project = create_project(actor=viewer, owner_profile=viewer, title=f"Project {index}")
                project = set_project_lifecycle(actor=viewer, project=project, lifecycle=ProjectLifecycle.ACTIVE)
                projects.append(project)
                own = create_dossier(actor=viewer, owner_profile=viewer, title=f"Mine {index}")
                hidden = create_dossier(actor=other, owner_profile=other, title=f"Hidden {index}")
                removed = create_dossier(actor=viewer, owner_profile=viewer, title=f"Removed {index}")
                link_dossier_to_project(actor=platform, project=project, dossier=own)
                link_dossier_to_project(actor=platform, project=project, dossier=hidden)
                link_dossier_to_project(actor=platform, project=project, dossier=removed)
                unlink_dossier_from_project(actor=platform, project=project, dossier=removed)
            sql_count = 0

            def count_sql(execute, sql, params, many, context):
                nonlocal sql_count
                sql_count += 1
                return execute(sql, params, many, context)

            start = perf_counter()
            with connection.execute_wrapper(count_sql):
                response = self.client.get(reverse("personal-projections:ongoing"))
                self.assertEqual(response.status_code, 200)
                response.render() if hasattr(response, "render") else None
            elapsed = perf_counter() - start
            data = response.json()["data"]
            items = {row["source"]["id"]: row for row in data["items"] if row["kind"] == "project"}
            self.assertEqual(set(items), {str(project.pk) for project in projects})
            for project in projects:
                expected = visible_dossiers_for_project(viewer, project).count()
                self.assertEqual(expected, 1)
                self.assertEqual(items[str(project.pk)]["composition"][0]["count"], expected)
            self.assertNotIn("Hidden", str(items))
            counts.append(sql_count)
            print(f"ONGOING_PROJECT_COUNTS projects={total} sql={sql_count} wall_ms={elapsed * 1000:.2f} bytes={len(response.content)}")
        self.assertLessEqual(counts[1], counts[0] + 2)
