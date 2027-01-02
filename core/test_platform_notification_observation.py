"""F18/F22: delivery facts aggregated by the owner, no individual notification access."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import NotificationPreference
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from core.demo_markers import DEMO_SEED
from notifications.models import (
    DeliveryChannel, DeliveryStatus, Notification, NotificationCategory,
    NotificationDelivery, NotificationKind, PushEndpoint,
)
from notifications.selectors import operator_delivery_observation
from notifications.services import create_notification, dispatch_delivery
from operations.models import OperationsIncident
from operations.product_overview import build_product_operations_overview
from operations.services import build_operations_overview


class PlatformNotificationObservationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="notification-observer")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.curator = User.objects.create_user(username="notification-curator")
        grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.holder = User.objects.create_user(username="private-fixture-recipient", email="private-fixture-recipient@example.test")
        self.endpoint = PushEndpoint.objects.create(
            user=self.holder, provider="fcm", platform="android", installation_id="fixture-private-install",
            token_hash="0" * 64, encrypted_token="fixture-encrypted-private-token", token_hint="fixture-hint", active=True,
        )
        NotificationPreference.objects.update_or_create(user=self.holder, defaults={
            "push_notifications": True, "security_notifications": True, "quiet_hours_enabled": False,
        })
        self.client.force_login(self.operator)
        self.system_url = reverse("platform_web:system")

    def queued(self, label):
        notification = create_notification(
            recipient=self.holder, kind=NotificationKind.SYSTEM, category=NotificationCategory.SECURITY,
            title="Private fixture title " + label, message="Private fixture message", queue_email=False,
        )
        delivery = notification.deliveries.get(channel=DeliveryChannel.PUSH)
        self.assertEqual(delivery.status, DeliveryStatus.QUEUED)
        return delivery

    def synthetic(self, *, channel, status, old=False, demo=False, delayed=False):
        now = timezone.now()
        notification = Notification.objects.create(
            recipient=self.holder, title="Private synthetic title", message="Private fixture message",
            metadata={"seed": DEMO_SEED} if demo else {},
        )
        delivery = NotificationDelivery.objects.create(
            notification=notification, channel=channel, destination="fixture-private-destination",
            status=status, scheduled_for=now - timedelta(minutes=30 if delayed else 5),
            last_error="fixture-private-error", provider_reference="fixture-private-provider",
        )
        if old:
            NotificationDelivery.objects.filter(pk=delivery.pk).update(updated_at=now - timedelta(hours=25))
        return delivery

    def test_live_owner_states_and_same_population_route_to_existing_incident(self):
        accepted, failed, skipped = (self.queued(label) for label in ("accepted", "failed", "skip"))
        with patch("notifications.services.send_push_notification", return_value="fixture-private-accepted-ref"):
            self.assertEqual(dispatch_delivery(accepted.pk), "sent")
        NotificationDelivery.objects.filter(pk=failed.pk).update(max_attempts=1)
        with patch("notifications.services.send_push_notification", side_effect=RuntimeError("fixture-private-failure")):
            self.assertEqual(dispatch_delivery(failed.pk), "failed")
        holder_api = APIClient()
        holder_api.force_authenticate(self.holder)
        self.assertEqual(holder_api.patch("/api/v1/accounts/notification-preferences/", {"push_notifications": False}, format="json").status_code, 200)
        with patch("notifications.services.send_push_notification") as send:
            self.assertEqual(dispatch_delivery(skipped.pk), "skipped")
            send.assert_not_called()
        self.synthetic(channel="email", status=DeliveryStatus.QUEUED, delayed=True)
        self.synthetic(channel="sms", status=DeliveryStatus.PROCESSING, delayed=True)
        self.synthetic(channel="email", status=DeliveryStatus.FAILED, old=True)
        self.synthetic(channel="email", status=DeliveryStatus.QUEUED)
        self.synthetic(channel="email", status=DeliveryStatus.FAILED, demo=True)
        self.synthetic(channel="email", status=DeliveryStatus.QUEUED, demo=True, delayed=True)
        # A non-enumerated historical value is counted without copying its raw label.
        self.synthetic(channel="private-channel", status=DeliveryStatus.FAILED)

        with CaptureQueriesContext(connection) as queries:
            observation = operator_delivery_observation(self.operator)
        aggregate_sql = [q["sql"].lower() for q in queries if "notifications_notificationdelivery" in q["sql"].lower()]
        self.assertEqual(len(aggregate_sql), 1)
        for field in ('"destination"', '"provider_reference"', '"last_error"', '"message"', '"recipient_id"'):
            self.assertNotIn(field, aggregate_sql[0])
        self.assertEqual((observation["sent_24h"], observation["failed_24h"], observation["skipped_24h"], observation["overdue"]), (1, 2, 1, 2))
        push = next(row for row in observation["rows"] if row["label"] == "Push")
        self.assertEqual((push["sent_24h"], push["failed_24h"], push["skipped_24h"], push["overdue"]), (1, 1, 1, 0))
        self.assertTrue(observation["demo_excluded"])
        self.assertNotIn("private-channel", repr(observation))
        product = build_product_operations_overview(self.operator)
        self.assertEqual(product["metrics"]["failed_deliveries_24h"], 2)
        self.assertEqual(product["metrics"]["overdue_deliveries"], 2)
        legacy = build_operations_overview(self.operator)
        self.assertEqual(legacy["metrics"]["failed_deliveries_24h"], 3)
        self.assertEqual(legacy["metrics"]["overdue_deliveries"], 3)
        self.assertIn("notification_failures", {signal["code"] for signal in product["signals"]})
        self.assertIn("notification_backlog", {signal["code"] for signal in product["signals"]})
        before = list(NotificationDelivery.objects.order_by("pk").values_list("pk", "status", "attempts"))
        home = self.client.get(reverse("platform_web:home"))
        self.assertContains(home, self.system_url + "#notification-deliveries-heading")
        system = self.client.get(self.system_url)
        self.assertContains(system, "Envois de notifications")
        self.assertContains(system, "Un envoi enregistré ne prouve pas sa réception")
        self.assertContains(system, "Autres canaux enregistrés")
        self.assertContains(system, "Incidents de notification")
        self.assertIn("no-store", system["Cache-Control"])
        for private in (
            self.holder.email, str(accepted.notification_id), str(self.endpoint.pk), "Private fixture message",
            "fixture-private-accepted-ref", "fixture-encrypted-private-token", "fixture-private-error",
            "fixture-private-install", "fixture-private-destination", "private-channel",
        ):
            self.assertNotContains(system, private)
        create_url = reverse("operations:incident-new")
        self.assertContains(system, create_url + "?category=notification")
        form = self.client.get(create_url + "?category=notification")
        self.assertEqual(form.context["form"].initial["category"], "notification")
        self.assertEqual(self.client.post(create_url, {
            "title": "Fixture suivi notifications", "category": "notification", "severity": "medium",
            "description": "Examen synthétique d'un agrégat.",
        }).status_code, 302)
        incident = OperationsIncident.objects.get(title="Fixture suivi notifications")
        self.assertEqual(incident.category, "notification")
        self.assertContains(self.client.get(reverse("operations:incidents") + "?category=notification"), incident.title)
        self.assertEqual(list(NotificationDelivery.objects.order_by("pk").values_list("pk", "status", "attempts")), before)

    def test_unimportant_system_information_remains_in_app(self):
        notification = create_notification(
            recipient=self.holder, kind=NotificationKind.SYSTEM, category=NotificationCategory.SYSTEM,
            title="Information courante", message="Disponible dans Makolo", queue_email=False,
        )
        delivery = notification.deliveries.get(channel=DeliveryChannel.PUSH)
        self.assertEqual(delivery.status, DeliveryStatus.SKIPPED)
        self.assertTrue(delivery.skipped_reason)
        with patch("notifications.services.send_push_notification") as send:
            self.assertEqual(dispatch_delivery(delivery.pk), "ignored")
            send.assert_not_called()
        self.assertTrue(Notification.objects.filter(pk=notification.pk, recipient=self.holder).exists())
        self.assertEqual(operator_delivery_observation(self.operator)["skipped_24h"], 1)

    def test_empty_observation_and_authority(self):
        observation = operator_delivery_observation(self.operator)
        self.assertFalse(observation["observed"])
        self.assertEqual(observation["rows"], [])
        self.assertContains(self.client.get(self.system_url), "Aucun enregistrement observé dans ce périmètre")
        for user in (self.curator, self.holder):
            with self.assertRaises(PermissionDenied):
                operator_delivery_observation(user)
            client = Client()
            client.force_login(user)
            self.assertEqual(client.get(self.system_url).status_code, 403)
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        with self.assertRaises(PermissionDenied):
            operator_delivery_observation(self.operator)
        self.assertEqual(self.client.get(self.system_url).status_code, 403)
