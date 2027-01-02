"""Personal contact receipts and owner-scoped continuation on the Web."""
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from social.models import ActionNetworkBlock
from .contact_models import ContactRequest, ContactRequestStatus
from .contact_start import page_pending_contacts, ContactCursorInvalid
from .core_models import Conversation


class PendingContactWebTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.actor = User.objects.create_user(username="contact-receipt-owner")
        self.person = User.objects.create_user(username="contact-receipt-person")
        self.foreign = User.objects.create_user(username="contact-receipt-other")
        for user in (self.actor, self.person, self.foreign):
            UserProfile.objects.update_or_create(user=user, defaults={"public_profile": True, "searchable": True})
        self.client.force_login(self.actor)
        self.start = reverse("conversations:start")
        self.list_url = reverse("conversations:list")

    def test_sent_receipt_review_and_repeat_selection_without_premature_thread(self):
        post = self.client.post(self.start, {
            "recipient": self.person.username, "action": "request", "intent": "question",
            "message": "Contact explicite synthétique", "client_reference": "pending-web-ref",
        })
        self.assertRedirects(post, self.list_url)
        sent = ContactRequest.objects.get()
        page = self.client.get(self.list_url)
        self.assertIn("no-store", page["Cache-Control"])
        self.assertContains(page, "Demandes de contact envoyées")
        self.assertContains(page, "Contact explicite synthétique")
        self.assertContains(page, "En attente de réponse")
        self.assertNotContains(page, reverse("conversations:contact-respond", kwargs={"contact_pk": sent.pk}))
        self.assertNotContains(self.client.get(self.list_url, {"tab": "for-me"}), "Contact explicite synthétique")
        selected = self.client.get(self.start, {"recipient": self.person.username})
        self.assertContains(selected, "Demandes déjà en attente")
        self.assertNotContains(selected, '<option value="question"')
        self.assertContains(selected, '<option value="collaboration"')
        self.assertNotContains(selected, "Ouvrir la conversation")
        self.assertEqual(ContactRequest.objects.count(), 1)
        self.assertFalse(Conversation.objects.exists())
        self.assertEqual(self.client.post(reverse("conversations:contact-respond", kwargs={
            "contact_pk": sent.pk,
        }), {"decision": "accept"}).status_code, 404)
        self.client.force_login(self.foreign)
        self.assertNotContains(self.client.get(self.list_url), "Contact explicite synthétique")
        self.client.force_login(self.person)
        self.assertContains(self.client.get(self.list_url), "Demandes de contact reçues")
        self.assertContains(self.client.get(self.list_url), "Contact explicite synthétique")

    def test_blocked_contact_keeps_owner_decline_without_offering_open(self):
        request = ContactRequest.objects.create(
            sender=self.person, recipient=self.actor, intent="question", message="Demande synthétique",
        )
        ActionNetworkBlock.objects.create(
            blocker_profile=self.actor, blocked_profile=self.person, created_by=self.actor,
        )
        page = self.client.get(self.list_url)
        self.assertContains(page, "Acceptation indisponible")
        self.assertNotContains(page, "Accepter et ouvrir")
        self.assertContains(page, "Refuser")
        self.client.post(reverse("conversations:contact-respond", kwargs={"contact_pk": request.pk}),
                         {"decision": "decline"})
        request.refresh_from_db()
        self.assertEqual(request.status, ContactRequestStatus.DECLINED)
        self.assertFalse(Conversation.objects.exists())

    def test_independent_direction_cursors_reach_older_pending_rows_and_revalidate(self):
        User = get_user_model()
        people = [User.objects.create_user(username=f"contact-page-{i}") for i in range(52)]
        ContactRequest.objects.bulk_create([
            ContactRequest(sender=sender, recipient=recipient, intent="question", message=f"{direction}-{i}")
            for i, person in enumerate(people)
            for sender, recipient, direction in ((person, self.actor, "received"), (self.actor, person, "sent"))
        ])
        # Stable tie on timestamp also exercises the UUID tie-breaker.
        ContactRequest.objects.filter(status=ContactRequestStatus.PENDING).update(created_at=timezone.now()-timedelta(seconds=2))
        received = set(ContactRequest.objects.filter(recipient=self.actor).values_list("pk", flat=True))
        sent = set(ContactRequest.objects.filter(sender=self.actor).values_list("pk", flat=True))
        ContactRequest.objects.create(sender=self.foreign, recipient=self.person, intent="question", message="Étranger")
        ContactRequest.objects.create(sender=self.person, recipient=self.actor, intent="question",
                                      message="Expiré", expires_at=timezone.now()-timedelta(seconds=1))
        page = self.client.get(self.list_url)
        first, second = page.context["contact_sections"]
        self.assertEqual(len(first["rows"]), 50)
        self.assertEqual(len(second["rows"]), 50)
        first_ids = {row.pk for row in first["rows"]}
        sent_ids = {row.pk for row in second["rows"]}
        received_remaining = received-first_ids
        self.assertEqual(len(received_remaining), 2)
        old = next(iter(received_remaining))
        ContactRequest.objects.filter(pk=old).update(status=ContactRequestStatus.DECLINED)
        ContactRequest.objects.create(sender=self.person, recipient=self.actor, intent="collaboration", message="Nouvelle demande")
        received_cursor = parse_qs(urlsplit(first["next_url"]).query)["contacts_received"][0]
        sent_cursor = parse_qs(urlsplit(second["next_url"]).query)["contacts_sent"][0]
        next_page = self.client.get(self.list_url, {"contacts_received": received_cursor, "contacts_sent": sent_cursor})
        tail_received, tail_sent = next_page.context["contact_sections"]
        self.assertEqual({row.pk for row in tail_received["rows"]}, received_remaining-{old})
        self.assertEqual({row.pk for row in tail_sent["rows"]}, sent-sent_ids)
        self.assertNotContains(next_page, "Nouvelle demande")
        self.assertNotContains(next_page, "Étranger")
        self.assertNotContains(next_page, "Expiré")
        self.assertTrue(tail_received["latest_url"])
        self.assertFalse(tail_received["next_url"])
        self.assertEqual(self.client.get(self.list_url, {"contacts_sent": received_cursor}).status_code, 400)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(self.list_url, {"contacts_received": received_cursor}).status_code, 400)

    def test_pending_owner_page_has_bounded_queries_and_cursor_scope(self):
        ContactRequest.objects.create(sender=self.actor, recipient=self.person, intent="question", message="A")
        ContactRequest.objects.create(sender=self.actor, recipient=self.person, intent="activity", message="B")
        with self.assertNumQueries(1):
            first = page_pending_contacts(actor=self.actor, direction="sent", limit=1)
        self.assertTrue(first["next_cursor"])
        with self.assertRaises(ContactCursorInvalid):
            page_pending_contacts(actor=self.actor, direction="received", limit=1, cursor=first["next_cursor"])
        self.person.is_active = False
        self.person.save(update_fields=["is_active"])
        following = page_pending_contacts(actor=self.actor, direction="sent", limit=1, cursor=first["next_cursor"])
        self.assertEqual(following["rows"], [])

    def test_api_consumes_same_pending_cursor_and_rejects_other_context(self):
        from rest_framework.test import APIClient
        api = APIClient()
        api.force_authenticate(self.actor)
        for intent in ("question", "activity"):
            ContactRequest.objects.create(sender=self.actor, recipient=self.person, intent=intent, message=intent)
        url = reverse("conversations-api:invitation-list")
        first = api.get(url, {"limit": 1})
        self.assertEqual(first.status_code, 200)
        self.assertIn("no-store", first["Cache-Control"])
        self.assertTrue(first.data["more_sent_contact_requests"])
        cursor = first.data["sent_contact_requests_next"]
        second = api.get(url, {"limit": 1, "contacts_sent": cursor})
        self.assertEqual(second.status_code, 200)
        self.assertNotEqual(first.data["sent_contact_requests"][0]["id"], second.data["sent_contact_requests"][0]["id"])
        self.assertFalse(second.data["more_sent_contact_requests"])
        self.assertIsNone(second.data["sent_contact_requests_next"])
        self.assertEqual(api.get(url, {"limit": 1, "contacts_received": cursor}).status_code, 400)
        self.assertEqual(api.get(url, {"limit": 2, "contacts_sent": cursor}).status_code, 400)
        api.force_authenticate(self.foreign)
        self.assertEqual(api.get(url, {"limit": 1, "contacts_sent": cursor}).status_code, 400)
