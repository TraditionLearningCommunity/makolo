from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from groups.models import Group, GroupMembership, ActivityGroupEligibility
from tickets.models import TicketType, TicketWaitlistEntry, TicketOrder
from tickets.services import create_order
from tickets.tests import make_event, User


class EventWaitlistPreparationTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="event-owner", email="owner@sample.test")
        self.holder = User.objects.create_user(username="holder", email="holder@sample.test")
        self.waiter = User.objects.create_user(username="waiter", email="waiter@sample.test")
        self.event = make_event(self.owner, capacity=2)
        self.ticket = TicketType.objects.create(event=self.event, name="Séance atelier", price=0,
                                                 quantity_total=2, min_per_order=2, max_per_order=2)
        create_order(buyer=self.holder, event=self.event, customer_name="Holder",
                     customer_email=self.holder.email, selections=[(self.ticket, 2)])
        self.occurrence = self.ticket.offer.occurrence
        self.offers = reverse("participant-ticket-type-list", kwargs={"slug": self.event.slug})
        self.detail = reverse("events:detail", kwargs={"slug": self.event.slug})
        self.checkout = reverse("tickets:order-create", kwargs={"event_slug": self.event.slug})
        self.api = APIClient()

    def test_real_sold_out_waitlist_from_web_and_api(self):
        data = self.api.get(self.offers).json()["results"][0]
        self.assertEqual(data["occurrence"]["id"], str(self.occurrence.pk))
        self.assertEqual(data["occurrence"]["start_date"], self.occurrence.start_date.isoformat())
        self.assertFalse(data["is_on_sale"])
        self.assertEqual(data["waitlist_state"], "available")
        self.client.force_login(self.waiter)
        web = self.client.get(self.detail)
        self.assertContains(web, f'{self.checkout}?occurrence={self.occurrence.pk}')
        checkout = self.client.get(f'{self.checkout}?occurrence={self.occurrence.pk}')
        self.assertContains(checkout, 'Rejoindre la liste d’attente')
        self.assertContains(checkout, f'name="occurrence" value="{self.occurrence.pk}"')
        before = TicketOrder.objects.count()
        response = self.client.post(reverse('tickets:waitlist-join', args=[self.ticket.pk]), {"quantity": 2})
        self.assertRedirects(response, f'{self.checkout}?occurrence={self.occurrence.pk}')
        self.api.force_authenticate(self.waiter)
        self.assertEqual(self.api.get(self.offers).json()["results"][0]["waitlist_state"], "waiting")
        replay = self.api.post('/api/v1/tickets/waitlist/', {"ticket_type_id": str(self.ticket.pk), "quantity": 2}, format="json")
        self.assertEqual(replay.status_code, 201, replay.data)
        self.assertEqual(str(TicketWaitlistEntry.objects.get(user=self.waiter).pk), replay.data["id"])
        self.assertEqual(TicketWaitlistEntry.objects.get(user=self.waiter).requested_quantity, 2)
        self.assertEqual(TicketOrder.objects.count(), before)

    def test_group_gate_public_read_and_direct_write(self):
        group = Group.objects.create(name="Atelier réservé", owner_profile=self.owner)
        ActivityGroupEligibility.objects.create(group=group, activity=self.event.activity, status="approved")
        self.assertEqual(self.api.get(self.offers).status_code, 404)
        self.assertEqual(self.client.get(self.detail).status_code, 404)
        self.api.force_authenticate(self.waiter)
        self.client.force_login(self.waiter)
        self.assertEqual(self.client.get(self.checkout).status_code, 404)
        payload = {"ticket_type_id": str(self.ticket.pk), "quantity": 2}
        self.assertEqual(self.api.post('/api/v1/tickets/waitlist/', payload, format="json").status_code, 400)
        self.assertFalse(TicketWaitlistEntry.objects.filter(user=self.waiter).exists())
        membership = GroupMembership.objects.create(group=group, profile=self.waiter, status="active")
        self.assertEqual(self.api.get(self.offers).status_code, 200)
        self.assertEqual(self.client.get(f'{self.checkout}?occurrence={self.occurrence.pk}').status_code, 200)
        membership.status = "left"
        membership.save(update_fields=["status"])
        self.assertEqual(self.api.get(self.offers).status_code, 404)
        self.assertEqual(self.api.post('/api/v1/tickets/waitlist/', payload, format="json").status_code, 400)
        self.assertFalse(TicketWaitlistEntry.objects.filter(user=self.waiter).exists())

    def test_ticket_types_keep_exact_sessions_and_closed_session_cannot_join(self):
        from datetime import timedelta
        from activities.models import Occurrence
        from tickets.services import configure_ticket_type
        later = Occurrence.objects.create(
            activity=self.event.activity,
            start_at=self.occurrence.start_at + timedelta(days=1),
            end_at=self.occurrence.end_at + timedelta(days=1),
            status="scheduled",
        )
        # Same name is not a substitute for occurrence identity.
        second = configure_ticket_type(actor=self.owner, event=self.event, occurrence=later,
                                       name=self.ticket.name, quantity_total=2)
        self.occurrence.status = "cancelled"
        self.occurrence.save(update_fields=["status"])
        items = {item["id"]: item for item in self.api.get(self.offers).json()["results"]}
        self.assertEqual(items[str(second.pk)]["occurrence"]["id"], str(later.pk))
        first = items[str(self.ticket.pk)]
        self.assertEqual(first["occurrence"]["id"], str(self.occurrence.pk))
        self.assertFalse(first["is_on_sale"])
        self.assertEqual(first["waitlist_state"], "unavailable")
        self.api.force_authenticate(self.waiter)
        refused = self.api.post('/api/v1/tickets/waitlist/', {"ticket_type_id": str(self.ticket.pk), "quantity": 2}, format="json")
        self.assertEqual(refused.status_code, 400)
        self.assertFalse(TicketWaitlistEntry.objects.filter(user=self.waiter).exists())
