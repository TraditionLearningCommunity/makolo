from contextlib import contextmanager

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.models.signals import post_init
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from .models import DeliveryChannel, DeliveryStatus, Notification, NotificationDelivery


class InboxReadCostTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="inbox-cost-owner")
        self.other = get_user_model().objects.create_user(username="inbox-cost-other")
        self.rows = Notification.objects.bulk_create([
            Notification(recipient=self.owner, title=f"Signal {index:02d}", message="Synthetic signal")
            for index in range(25)
        ])
        self.foreign = Notification.objects.create(
            recipient=self.other, title="Foreign signal", message="Synthetic other signal",
        )
        NotificationDelivery.objects.bulk_create([
            NotificationDelivery(
                notification=row,
                channel=DeliveryChannel.EMAIL,
                destination=f"synthetic-{index}@example.test",
                status=DeliveryStatus.SKIPPED,
            )
            for row in [*self.rows, self.foreign]
            for index in range(3)
        ])
        self.client.force_login(self.owner)

    @contextmanager
    def capture_deliveries(self):
        loaded = []
        captured = []

        def receive(sender, instance, **kwargs):
            loaded.append(instance.pk)

        post_init.connect(receive, sender=NotificationDelivery)
        try:
            with CaptureQueriesContext(connection) as queries:
                yield loaded, captured
                captured.extend(queries.captured_queries)
        finally:
            post_init.disconnect(receive, sender=NotificationDelivery)

    def assert_inbox_read_cost(self, label, loaded, queries):
        delivery_queries = [
            query for query in queries
            if NotificationDelivery._meta.db_table in query["sql"]
        ]
        print(
            f"NOTIFICATION_READ {label} sql={len(queries)} "
            f"delivery_sql={len(delivery_queries)} deliveries_loaded={len(loaded)}"
        )
        self.assertEqual(len(loaded), 0)
        self.assertEqual(len(delivery_queries), 0)

    def test_api_pages_and_detail_do_not_load_transport_history(self):
        with self.capture_deliveries() as (loaded, queries):
            page = self.client.get("/api/v1/notifications/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("private", page["Cache-Control"])
        self.assertIn("no-store", page["Cache-Control"])
        data = page.json()
        self.assertEqual(data["total_count"], 25)
        self.assertEqual(data["unread_count"], 25)
        self.assertEqual(len(data["results"]), 15)
        self.assertTrue(data["next"])
        self.assertNotIn(str(self.foreign.pk), str(data))
        self.assertNotIn("@example.test", str(data))
        with self.capture_deliveries() as (second_loaded, second_queries):
            second = self.client.get(data["next"])
        self.assertEqual(second.status_code, 200)
        second_rows = second.json()["results"]
        self.assertEqual(len(second_rows), 10)
        ids = {row["id"] for row in data["results"] + second_rows}
        self.assertEqual(ids, {str(row.pk) for row in self.rows})
        with self.capture_deliveries() as (detail_loaded, detail_queries):
            detail = self.client.get(f"/api/v1/notifications/{self.rows[0].pk}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["id"], str(self.rows[0].pk))
        self.assertEqual(detail.json()["visual"]["kind"], "icon")
        self.assertNotIn("@example.test", str(detail.json()))
        self.assertEqual(NotificationDelivery.objects.count(), 78)
        for label, objects, sql in (
            ("API page", loaded, queries),
            ("API continuation", second_loaded, second_queries),
            ("API detail", detail_loaded, detail_queries),
        ):
            with self.subTest(label=label):
                self.assert_inbox_read_cost(label, objects, sql)

    def test_mark_read_preserves_delivery_history(self):
        delivery_snapshot = list(
            NotificationDelivery.objects.order_by("id").values(
                "id", "notification_id", "status", "destination", "updated_at",
            )
        )
        with self.capture_deliveries() as (loaded, queries):
            marked = self.client.post(f"/api/v1/notifications/{self.rows[0].pk}/read/")
        self.assertEqual(marked.status_code, 200)
        self.assertTrue(marked.json()["is_read"])
        self.rows[0].refresh_from_db()
        self.assertIsNotNone(self.rows[0].read_at)
        self.assertEqual(
            self.client.get("/api/v1/notifications/unread-count/").json()["unread_count"], 24,
        )
        self.assertEqual(list(NotificationDelivery.objects.order_by("id").values(
            "id", "notification_id", "status", "destination", "updated_at",
        )), delivery_snapshot)
        self.assert_inbox_read_cost("API mark read", loaded, queries)

    def test_web_inbox_keeps_preview_and_counts_without_delivery_history(self):
        with self.capture_deliveries() as (loaded, queries):
            page = self.client.get(reverse("notifications:list"))
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.context["total_count"], 25)
        self.assertEqual(page.context["unread_count"], 25)
        self.assertEqual(len(page.context["notifications"]), 15)
        self.assertContains(page, "Signal 24")
        self.assertNotContains(page, "Foreign signal")
        self.assertNotContains(page, "synthetic-0@example.test")
        self.assert_inbox_read_cost("Web inbox", loaded, queries)
