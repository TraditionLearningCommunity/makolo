from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError, PermissionDenied
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from core.api.personal_projections import build_personal_ongoing_projection, build_personal_now_projection
from groups.models import Group, GroupMembership, ActivityGroupEligibility
from payments.models import Payment
from payments.services import initiate_payment, initiate_commerce_payment, initiate_obligation_payment
from payments.obligation_services import create_commerce_payment_obligation
from tickets.models import TicketType, WaitlistStatus, TicketOrderStatus
from tickets.services import (create_order, cancel_order, promote_waitlist_for_ticket_type,
                              join_waitlist, accept_waitlist_offer, confirm_order)
from tickets import test_waitlist_transfer as waitlist_fixtures
from tickets.test_waitlist_transfer import make_event


class WaitlistDecisionBoundaryTests(TestCase):
    def setUp(self):
        waitlist_fixtures.SmartWaitlistServiceTests.setUp(self)
        self.api = APIClient()
        self.api.force_authenticate(self.waiter)

    def offer(self, *, paid=False):
        if paid:
            self.event = make_event(self.organizer, capacity=1)
            self.ticket_type = TicketType.objects.create(event=self.event, name="Payant",
                price="15.00", quantity_total=1, max_per_order=1)
            self.owner_order = create_order(buyer=self.owner, event=self.event,
                customer_name="Holder", customer_email=self.owner.email,
                selections=[(self.ticket_type, 1)])
        entry = join_waitlist(user=self.waiter, ticket_type=self.ticket_type)
        cancel_order(order=self.owner_order, actor=self.organizer)
        self.assertEqual(promote_waitlist_for_ticket_type(self.ticket_type.pk), 1)
        entry.refresh_from_db()
        self.assertEqual(entry.offered_order.expires_at, entry.offer_expires_at)
        self.assertTrue(entry.is_offer_active)
        return entry

    def revoke_group(self):
        group = Group.objects.create(name="Participation", owner_profile=self.organizer)
        ActivityGroupEligibility.objects.create(group=group, activity=self.event.activity, status="approved")
        membership = GroupMembership.objects.create(group=group, profile=self.waiter)
        self.assertTrue(membership.status == "active")
        membership.status = "removed"
        membership.save(update_fields=["status"])

    def call_accept(self, entry):
        return self.api.post(reverse("ticket-waitlist-accept", kwargs={"pk": entry.pk}), {}, format="json")

    def now_items(self, entry):
        return [item for item in build_personal_now_projection(self.waiter)["items"]
                if item["source"] == {"kind": "waitlist", "id": str(entry.pk)}]

    def ongoing_item(self, entry):
        return next(item for item in build_personal_ongoing_projection(self.waiter)["items"]
                    if item["source"] == {"kind": "waitlist", "id": str(entry.pk)})

    def test_revoked_group_removes_decision_and_refuses_free_accept(self):
        entry = self.offer()
        self.assertEqual(set(self.now_items(entry)[0]["capabilities"]), {"accept", "leave"})
        self.revoke_group()
        entry.refresh_from_db()
        self.assertFalse(entry.is_offer_active)
        self.assertFalse(self.now_items(entry))
        ongoing = self.ongoing_item(entry)
        self.assertEqual(ongoing["state"], "unavailable")
        self.assertNotIn("accept", ongoing["capabilities"])
        self.client.force_login(self.waiter)
        self.assertNotContains(self.client.get(reverse("tickets:waitlist-list")), ">Accepter<")
        self.assertNotContains(self.client.get(reverse("tickets:order-detail", args=[entry.offered_order_id])),
                               "Accepter et recevoir mon billet")
        self.assertEqual(self.call_accept(entry).status_code, 400)
        entry.refresh_from_db()
        self.assertEqual(entry.status, WaitlistStatus.OFFERED)
        self.assertEqual(entry.offered_order.tickets.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)

    def test_paid_offer_cancellation_refuses_accept_and_clears_entry(self):
        entry = self.offer(paid=True)
        good = self.call_accept(entry)
        self.assertEqual(good.status_code, 200)
        self.assertEqual(good.data["id"], str(entry.offered_order_id))
        self.assertEqual(good.data["waitlist_entry_id"], str(entry.pk))
        self.assertEqual(good.data["status"], "pending")
        self.assertEqual(Payment.objects.count(), 0)
        cancel_order(order=entry.offered_order, actor=self.waiter)
        entry.refresh_from_db()
        self.assertEqual(entry.status, WaitlistStatus.CANCELLED)
        self.assertFalse(entry.is_offer_active)
        self.assertFalse(self.now_items(entry))
        self.assertEqual(self.call_accept(entry).status_code, 400)

    def test_expired_offer_releases_stock_despite_refusal(self):
        entry = self.offer()
        order = entry.offered_order
        expired = timezone.now() - timedelta(seconds=1)
        order.commerce_order.expires_at = expired
        order.commerce_order.save(update_fields=["expires_at"])
        entry.offer_expires_at = expired
        entry.save(update_fields=["offer_expires_at"])
        self.assertFalse(self.now_items(entry))
        self.assertEqual(self.ongoing_item(entry)["state"], WaitlistStatus.EXPIRED)
        response = self.call_accept(entry)
        self.assertEqual(response.status_code, 400, response.data)
        entry.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(entry.status, WaitlistStatus.EXPIRED)
        self.assertEqual(order.canonical_status, TicketOrderStatus.EXPIRED)
        self.assertEqual(self.ticket_type.available_quantity, 1)
        self.assertEqual(order.tickets.count(), 0)

    def test_foreign_order_and_manual_confirmation_cannot_issue_free_ticket(self):
        entry = self.offer()
        with self.assertRaises(ValidationError):
            confirm_order(order=entry.offered_order, actor=self.organizer)
        with self.assertRaises(PermissionDenied):
            accept_waitlist_offer(entry=entry, user=self.owner)
        self.assertEqual(entry.offered_order.tickets.count(), 0)
        result = self.call_accept(entry)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["status"], "confirmed")
        self.assertEqual(len(result.data["tickets"]), 1)
        self.assertEqual(result.data["waitlist_entry_id"], str(entry.pk))

    def test_revoked_group_denies_new_payment_before_provider(self):
        entry = self.offer(paid=True)
        order = entry.offered_order
        obligation = create_commerce_payment_obligation(commerce_order=order.commerce_order, actor=self.waiter)
        self.revoke_group()
        with patch("payments.services._validate_provider") as provider:
            for method, args in (
                (initiate_payment, {"order": order}),
                (initiate_commerce_payment, {"commerce_order": order.commerce_order}),
                (initiate_obligation_payment, {"obligation": obligation}),
            ):
                with self.subTest(method=method.__name__), self.assertRaisesMessage(ValidationError, "Cette offre de liste d’attente n’est plus disponible."):
                    method(actor=self.waiter, provider="sandbox", method="card", **args)
            provider.assert_not_called()
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(self.call_accept(entry).status_code, 400)

    def test_occurrence_cancelled_before_decision(self):
        from events.services import cancel_event_occurrence
        entry = self.offer()
        cancel_event_occurrence(event=self.event, occurrence=self.ticket_type.offer.occurrence, actor=self.organizer)
        self.assertFalse(self.now_items(entry))
        response = self.call_accept(entry)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(entry.offered_order.tickets.count(), 0)

    def test_historical_authorized_manual_paid_confirmation_converts_waitlist(self):
        entry = self.offer(paid=True)
        result = confirm_order(order=entry.offered_order, actor=self.organizer)
        entry.refresh_from_db()
        self.assertEqual(entry.status, WaitlistStatus.CONVERTED)
        self.assertEqual(result.canonical_status, TicketOrderStatus.CONFIRMED)
        self.assertEqual(result.tickets.count(), 1)
