"""Real PostgreSQL owner publication race; no external services or real data."""
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from threading import Barrier
from unittest import skipUnless

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection, connections
from django.test import TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from domain_events.models import DomainEventOutbox
from subscriptions.catalog_defaults import ensure_default_catalog

from .models import ActivityStatus, ActivityVisibility
from .services import create_activity


@skipUnless(connection.vendor == "postgresql", "Requires actual PostgreSQL row locking.")
class PersonalActivityPublicationConcurrencyTests(TransactionTestCase):
    def test_two_same_revision_confirmations_have_one_owner_publication(self):
        # TransactionTestCase flushes migration-seeded catalogs. Restore only
        # the canonical personal Activity role and base entitlement.
        ensure_default_catalog()
        import_module(
            "authorization.migrations.0006_activity_permissions"
        ).migrate_activity_permissions(apps, None)
        import_module(
            "authorization.migrations.0007_activity_roles"
        ).migrate_activity_roles(apps, None)
        owner = get_user_model().objects.create_user(username="publication-race-owner")
        activity = create_activity(
            created_by=owner,
            owner_profile=owner,
            title="Concurrent reviewed draft",
            visibility=ActivityVisibility.PUBLIC,
            status=ActivityStatus.DRAFT,
        )
        owner_id = owner.pk
        activity_id = activity.pk
        revision = activity.updated_at.isoformat()
        event_key = f"activity:{activity_id}:published"
        self.assertFalse(DomainEventOutbox.objects.filter(idempotency_key=event_key).exists())
        barrier = Barrier(2, timeout=15)
        draft = reverse("activities_api:personal-draft", kwargs={"pk": activity_id})

        def submit():
            close_old_connections()
            try:
                local_actor = get_user_model().objects.get(pk=owner_id)
                client = APIClient()
                client.force_authenticate(local_actor)
                read = client.get(draft)
                self.assertEqual(read.status_code, 200)
                self.assertEqual(read.data["revision"], revision)
                publish = read.data["links"]["publish"]
                # Both reviews must have completed against the same revision
                # before either confirmation reaches the real owner service.
                barrier.wait()
                response = client.post(
                    publish, {"revision": revision, "confirm": True}, format="json",
                )
                return response.status_code, response.data, response["Cache-Control"]
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as workers:
            first, second = [workers.submit(submit) for _ in range(2)]
            results = [first.result(timeout=60), second.result(timeout=60)]
        self.assertCountEqual([result[0] for result in results], [200, 409])
        succeeded = next(result for result in results if result[0] == 200)
        stale = next(result for result in results if result[0] == 409)
        self.assertEqual(succeeded[1]["id"], str(activity_id))
        self.assertEqual(succeeded[1]["state"], ActivityStatus.PUBLISHED)
        self.assertIn("Retrouvez son état actuel", str(stale[1]))
        self.assertTrue(all(result[2] == "private, no-store" for result in results))

        activity.refresh_from_db()
        self.assertEqual(activity.status, ActivityStatus.PUBLISHED)
        self.assertEqual(activity.owner_profile_id, owner_id)
        self.assertEqual(activity.visibility, ActivityVisibility.PUBLIC)
        self.assertEqual(activity.title, "Concurrent reviewed draft")
        self.assertEqual(activity.occurrences.count(), 0)
        self.assertEqual(DomainEventOutbox.objects.filter(idempotency_key=event_key).count(), 1)
