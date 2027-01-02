from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import UserProfile
from social.models import ActionNetworkBlock
from .contact_models import ContactRequest, ContactPolicyMode, ProfileContactPolicy
from .core_models import Conversation


class ContactStartAPITest(TestCase):
    def setUp(self):
        User = get_user_model()
        self.sender = User.objects.create_user(username="sender_mobile")
        self.recipient = User.objects.create_user(username="recipient_mobile")
        self.direct = User.objects.create_user(username="direct_mobile")
        for user in (self.sender, self.recipient, self.direct):
            UserProfile.objects.update_or_create(user=user, defaults={"public_profile": True, "searchable": True})
        ProfileContactPolicy.objects.create(profile=self.direct, mode=ContactPolicyMode.DIRECT)
        self.api = APIClient()
        self.api.force_authenticate(self.sender)
        self.start = reverse("conversations-api:contact-start")
        self.invites = reverse("conversations-api:invitation-list")

    def prepare(self, user, identifier):
        return self.api.get(self.start, {"context": "profile", "recipient": identifier},
                            HTTP_X_MAKOLO_PROFILE=str(user.pk))

    def mutate(self, user, **kwargs):
        return self.api.post(self.start, {"context": "profile", "viewer_profile_id": str(user.pk), **kwargs}, format="json")

    def request_contact(self):
        return self.mutate(self.sender, recipient=self.recipient.username, action="request",
                           intent="question", message="Une question", client_reference="mobile-test-ref")

    def decision(self, contact, user, decision):
        return self.api.post(reverse("conversations-api:contact-respond", kwargs={"contact_pk": contact.pk}),
                             {"context": "profile", "viewer_profile_id": str(user.pk), "decision": decision}, format="json")

    def test_direct_search_read_only_and_reuse(self):
        response = self.prepare(self.sender, self.direct.username)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertTrue(response.data["can_open"])
        self.assertEqual(response.data["selected"]["identifier"], self.direct.username)
        self.assertFalse(Conversation.objects.exists())
        a = self.mutate(self.sender, recipient=self.direct.username, action="open")
        b = self.mutate(self.sender, recipient=self.direct.username, action="open")
        self.assertEqual(a.data, b.data)
        self.assertEqual(a.data["kind"], "conversation")
        self.assertEqual(Conversation.objects.count(), 1)

    def test_request_replay_not_conversation_until_recipient_accepts(self):
        before = self.prepare(self.sender, self.recipient.username)
        self.assertFalse(before.data["can_open"])
        self.assertFalse(ProfileContactPolicy.objects.filter(profile=self.recipient).exists())
        first = self.request_contact()
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data, self.request_contact().data)
        self.assertEqual(first.data["kind"], "contact_request")
        self.assertNotIn("conversation_id", first.data)
        self.assertFalse(Conversation.objects.exists())
        self.assertEqual(ContactRequest.objects.count(), 1)
        self.assertEqual(self.mutate(self.sender, recipient=self.recipient.username, action="request",
                            intent="collaboration", message="Different", client_reference="mobile-test-ref").status_code, 400)
        contact = ContactRequest.objects.get()
        self.assertEqual(self.api.get(self.invites).data["contact_requests"], [])
        self.assertEqual(self.api.get(self.invites).data["sent_contact_requests"][0]["id"], str(contact.pk))
        self.assertEqual(self.decision(contact, self.sender, "accept").status_code, 404)
        self.api.force_authenticate(self.recipient)
        inbox = self.api.get(self.invites)
        self.assertEqual(inbox.data["contact_requests"][0]["id"], str(contact.pk))
        self.assertEqual(inbox.data["sent_contact_requests"], [])
        receipt = self.decision(contact, self.recipient, "accept")
        self.assertEqual(receipt.status_code, 200)
        self.assertEqual(receipt.data["status"], "accepted")
        self.assertEqual(receipt.data, self.decision(contact, self.recipient, "accept").data)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(self.api.get(self.invites).data["contact_requests"], [])
        self.assertEqual(self.decision(contact, self.recipient, "decline").status_code, 409)

    def test_decline_has_no_thread(self):
        self.request_contact()
        contact = ContactRequest.objects.get()
        self.api.force_authenticate(self.recipient)
        response = self.decision(contact, self.recipient, "decline")
        self.assertEqual(response.data["status"], "declined")
        self.assertNotIn("conversation_id", response.data)
        self.assertFalse(Conversation.objects.exists())

    def test_blocked_or_changed_context_no_command(self):
        self.assertEqual(self.prepare(self.direct, self.direct.username).status_code, 403)
        self.assertEqual(self.mutate(self.direct, recipient=self.direct.username, action="open").status_code, 403)
        self.assertEqual(self.mutate(self.sender, context="space", recipient=self.direct.username, action="open").status_code, 400)
        ActionNetworkBlock.objects.create(blocker_profile=self.direct, blocked_profile=self.sender, created_by=self.direct)
        self.assertIsNone(self.prepare(self.sender, self.direct.username).data["selected"])
        self.assertEqual(self.mutate(self.sender, recipient=self.direct.username, action="open").status_code, 400)
        self.assertFalse(Conversation.objects.exists())

    def test_block_after_request_refuses_accept_without_mutating(self):
        self.request_contact()
        contact = ContactRequest.objects.get()
        ActionNetworkBlock.objects.create(blocker_profile=self.recipient, blocked_profile=self.sender, created_by=self.recipient)
        self.api.force_authenticate(self.recipient)
        self.assertEqual(self.decision(contact, self.recipient, "accept").status_code, 400)
        contact.refresh_from_db()
        self.assertEqual(contact.status, "pending")
        self.assertFalse(Conversation.objects.exists())
