"""Personal draft creation receipts are references to current owner facts."""
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from threading import Barrier
from unittest import skipUnless
from uuid import UUID, uuid4, uuid5

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection, connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from authorization.constants import SystemRoleCode
from authorization.models import Mandate
from authorization.services import revoke_mandate
from subscriptions.catalog_defaults import ensure_default_catalog
from subscriptions.runtime_models import Subscription

from .models import Activity, ActivityStatus
from .services import create_activity, update_activity_common


class PersonalActivityCreationTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_user(username="activity-create-owner")
        self.other = users.create_user(username="activity-create-other")
        self.api = APIClient()
        self.api.force_authenticate(self.owner)
        self.url = reverse("activities_api:personal")
        self.command = {"title": "Création confirmée", "creation_id": str(uuid4())}

    def test_same_reference_is_one_owner_fact_and_legacy_creation_remains(self):
        created = self.api.post(self.url, self.command, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        activity = Activity.objects.get(pk=created.data["id"])
        self.assertNotEqual(str(activity.pk), self.command["creation_id"])
        self.assertEqual(activity.owner_profile_id, self.owner.pk)
        self.assertEqual(activity.status, ActivityStatus.DRAFT)
        self.assertIsNone(activity.space_id)
        previous_revision = activity.updated_at
        replay = self.api.post(self.url, self.command, format="json")
        self.assertEqual(replay.status_code, 200, replay.data)
        self.assertEqual(replay.data, created.data)
        self.assertEqual(replay["Cache-Control"], "private, no-store")
        activity.refresh_from_db()
        self.assertEqual(activity.updated_at, previous_revision)
        self.assertEqual(Activity.objects.filter(owner_profile=self.owner).count(), 1)
        self.assertEqual(Mandate.objects.filter(activity=activity).count(), 1)
        self.assertEqual(self.api.get(replay.data["links"]["draft"]).status_code, 200)
        for _ in range(2):
            self.assertEqual(self.api.post(self.url, {"title": "Legacy draft"}, format="json").status_code, 201)
        self.assertEqual(Activity.objects.filter(owner_profile=self.owner).count(), 3)

    def test_reference_owner_scope_and_no_mutation_after_divergence(self):
        first = self.api.post(self.url, self.command, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        activity = Activity.objects.get(pk=first.data["id"])
        self.api.force_authenticate(self.other)
        second = self.api.post(self.url, self.command, format="json")
        self.assertEqual(second.status_code, 201, second.data)
        self.assertNotEqual(first.data["id"], second.data["id"])
        self.assertEqual(second.data["owner_profile_id"], str(self.other.pk))
        self.assertEqual(self.api.get(first.data["links"]["draft"]).status_code, 404)
        self.api.force_authenticate(self.owner)
        conflict = self.api.post(self.url, dict(self.command, title="Divergence"), format="json")
        self.assertEqual(conflict.status_code, 409)
        self.assertIn("Retrouvez", str(conflict.data))
        update_activity_common(activity=activity, title="Edited by owner")
        self.assertEqual(self.api.post(self.url, self.command, format="json").status_code, 409)
        activity.refresh_from_db()
        self.assertEqual(activity.title, "Edited by owner")
        update_activity_common(activity=activity, title=self.command["title"], status=ActivityStatus.PUBLISHED)
        self.assertEqual(self.api.post(self.url, self.command, format="json").status_code, 409)
        activity.refresh_from_db()
        self.assertEqual(activity.status, ActivityStatus.PUBLISHED)
        self.assertEqual(Activity.objects.filter(owner_profile=self.owner).count(), 1)

    def test_canonical_permissions_and_entitlement_on_replay(self):
        created = self.api.post(self.url, self.command, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        activity = Activity.objects.get(pk=created.data["id"])
        subscription = Subscription.objects.get(profile=self.owner)
        subscription.status = "suspended"
        subscription.save(update_fields=["status"])
        self.assertEqual(self.api.post(self.url, self.command, format="json").status_code, 400)
        self.assertEqual(self.api.post(self.url, dict(self.command, creation_id=str(uuid4())), format="json").status_code, 400)
        subscription.status = "active"
        subscription.save(update_fields=["status"])
        mandate = Mandate.objects.get(activity=activity, profile=self.owner, role__code=SystemRoleCode.ACTIVITY_LOCAL_MANAGER)
        revoke_mandate(mandate=mandate, actor=self.owner)
        response = self.api.post(self.url, self.command, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertNotIn(str(activity.pk), str(response.data))
        self.assertEqual(Activity.objects.filter(owner_profile=self.owner).count(), 1)
        self.assertEqual(self.api.get(created.data["links"]["draft"]).status_code, 403)
        self.assertEqual(self.api.patch(created.data["links"]["draft"], {"creation_id": str(uuid4())}, format="json").status_code, 400)

    def test_reference_is_not_a_primary_key_override_or_delete_capability(self):
        forced_id = str(uuid4())
        for field in ("id", "activity_id", "owner_profile", "space", "status"):
            response = self.api.post(self.url, dict(self.command, **{field: forced_id}), format="json")
            self.assertEqual(response.status_code, 400)
        self.assertEqual(Activity.objects.filter(owner_profile=self.owner).count(), 0)
        created = self.api.post(self.url, self.command, format="json")
        self.assertEqual(created.status_code, 201)
        activity_id = created.data["id"]
        self.assertFalse(Activity.objects.filter(pk=forced_id).exists())
        for url in (self.url, created.data["links"]["draft"], created.data["links"]["detail"]):
            self.assertEqual(self.api.delete(url).status_code, 405)
        self.assertTrue(Activity.objects.filter(pk=activity_id, owner_profile=self.owner).exists())
        self.assertEqual(self.api.post(self.url, self.command, format="json").status_code, 200)

    def test_collision_has_neutral_conflict_without_touching_foreign_object(self):
        # Deliberate synthetic PK collision with the deterministic namespace.
        # This is not an externally discovered identifier or real user data.
        target = uuid5(UUID("79e10b3d-dd77-46a1-a711-e73f238a1159"), f"{self.owner.pk}:{self.command['creation_id']}")
        foreign = Activity.objects.create(pk=target, created_by=self.other, owner_profile=self.other, title="Foreign synthetic title")
        response = self.api.post(self.url, self.command, format="json")
        self.assertEqual(response.status_code, 409, response.data)
        self.assertNotIn(foreign.title, str(response.data))
        self.assertNotIn(str(foreign.pk), str(response.data))
        foreign.refresh_from_db()
        self.assertEqual(foreign.owner_profile_id, self.other.pk)
        self.assertEqual(foreign.title, "Foreign synthetic title")
        self.assertEqual(Activity.objects.filter(owner_profile=self.owner).count(), 0)


@skipUnless(connection.vendor == "postgresql", "Requires actual PostgreSQL row locking.")
class PersonalActivityCreationConcurrencyTests(TransactionTestCase):
    def test_same_owner_reference_concurrently_creates_one_activity_and_mandate(self):
        ensure_default_catalog()
        import_module(
            "authorization.migrations.0006_activity_permissions"
        ).migrate_activity_permissions(apps, None)
        import_module(
            "authorization.migrations.0007_activity_roles"
        ).migrate_activity_roles(apps, None)
        owner = get_user_model().objects.create_user(username="activity-create-concurrent-owner")
        owner_id = owner.pk
        url = reverse("activities_api:personal")
        command = {"title": "Concurrent confirmed draft", "creation_id": str(uuid4())}
        barrier = Barrier(2, timeout=15)

        def submit():
            close_old_connections()
            try:
                actor = get_user_model().objects.get(pk=owner_id)
                client = APIClient()
                client.force_authenticate(actor)
                barrier.wait()
                response = client.post(url, command, format="json")
                return response.status_code, response.data
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as workers:
            first, second = [workers.submit(submit) for _ in range(2)]
            results = [first.result(timeout=60), second.result(timeout=60)]
        self.assertCountEqual([result[0] for result in results], [201, 200])
        self.assertEqual(results[0][1], results[1][1])
        activity = Activity.objects.get(owner_profile_id=owner_id)
        self.assertEqual(results[0][1]["id"], str(activity.pk))
        self.assertEqual(activity.status, ActivityStatus.DRAFT)
        self.assertEqual(activity.title, command["title"])
        self.assertEqual(activity.occurrences.count(), 0)
        self.assertEqual(Mandate.objects.filter(activity=activity, profile_id=owner_id).count(), 1)
