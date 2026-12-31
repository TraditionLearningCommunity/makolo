"""Samsung recipe: direct Conversations through the real Web entry."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile, ProfileVisibilityPolicy
from social.models import ActionNetworkBlock

from .contact_models import ContactPolicyMode, ContactRequest, ProfileContactPolicy
from .core_models import Conversation
from .services import can_view_conversation


class ConversationStartWebTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.actor = user_model.objects.create_user(username="sender_test", first_name="Sender")
        self.direct = user_model.objects.create_user(username="direct_test", first_name="Chosen")
        self.pending = user_model.objects.create_user(username="pending_test", first_name="Chosen")
        for user in (self.actor, self.direct, self.pending):
            UserProfile.objects.update_or_create(user=user, defaults={
                "public_profile": True, "searchable": True,
            })
        ProfileContactPolicy.objects.create(profile=self.direct, mode=ContactPolicyMode.DIRECT)
        self.start = reverse("conversations:start")
        self.client.force_login(self.actor)

    def test_dedicated_page_entry_and_no_duplicate_floating_launcher(self):
        response = self.client.get(reverse("conversations:list"))
        self.assertContains(response, 'href="' + self.start + '"')
        self.assertIn("no-store", response["Cache-Control"])
        self.assertContains(response, 'class="mk-messaging-launch" hidden')
        search = self.client.get(self.start, {"q": "Chosen"})
        self.assertContains(search, "direct_test")
        self.assertContains(search, "pending_test")
        self.assertContains(search, 'aria-label="Rechercher une personne"')
        self.assertContains(search, 'class="mk-messaging-launch" hidden')
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertEqual(ContactRequest.objects.count(), 0)

    def test_exact_selection_direct_create_and_reuse(self):
        response = self.client.get(self.start, {"q": "Chosen", "recipient": self.direct.username})
        self.assertContains(response, "Ouvrir la conversation")
        data = {"recipient": self.direct.username, "action": "open"}
        first = self.client.post(self.start, data)
        thread = Conversation.objects.get(context__kind="direct")
        self.assertRedirects(first, reverse("conversations:detail", kwargs={"pk": thread.pk}))
        self.assertTrue(can_view_conversation(self.direct, thread))
        self.assertRedirects(self.client.post(self.start, data), first.url)
        self.assertEqual(Conversation.objects.filter(context__kind="direct").count(), 1)
        self.assertEqual(ContactRequest.objects.count(), 0)

    def test_request_policy_creates_no_thread_before_consent_then_reuses(self):
        selected = self.client.get(self.start, {"recipient": self.pending.username})
        self.assertContains(selected, "Envoyer la demande")
        self.assertNotContains(selected, "Ouvrir la conversation")
        self.assertFalse(ProfileContactPolicy.objects.filter(profile=self.pending).exists())
        data = {"recipient": self.pending.username, "action": "request", "intent": "question",
                "message": "Pourriez-vous me renseigner ?", "client_reference": "contact-start-test"}
        self.assertRedirects(self.client.post(self.start, data), reverse("conversations:list"))
        self.assertRedirects(self.client.post(self.start, data), reverse("conversations:list"))
        request = ContactRequest.objects.get()
        self.assertEqual(request.status, "pending")
        self.assertEqual(Conversation.objects.count(), 0)
        self.client.force_login(self.pending)
        self.assertContains(self.client.get(reverse("conversations:list")), "Pourriez-vous me renseigner ?")
        respond = reverse("conversations:contact-respond", kwargs={"contact_pk": request.pk})
        accepted = self.client.post(respond, {"decision": "accept"})
        thread = Conversation.objects.get(context__kind="direct")
        self.assertRedirects(accepted, reverse("conversations:detail", kwargs={"pk": thread.pk}))
        self.assertRedirects(self.client.post(respond, {"decision": "accept"}), accepted.url)
        self.assertEqual(Conversation.objects.count(), 1)
        request.refresh_from_db()
        self.assertEqual(request.status, "accepted")
        self.client.force_login(self.actor)
        self.assertRedirects(self.client.post(self.start, {
            "recipient": self.pending.username, "action": "open",
        }), accepted.url)

    def test_refusal_leaves_no_conversation(self):
        self.client.post(self.start, {"recipient": self.pending.username, "action": "request",
            "intent": "question", "message": "Question", "client_reference": "decline-test"})
        request = ContactRequest.objects.get()
        self.client.force_login(self.pending)
        self.assertRedirects(self.client.post(reverse("conversations:contact-respond", kwargs={
            "contact_pk": request.pk,
        }), {"decision": "decline"}), reverse("conversations:list"))
        request.refresh_from_db()
        self.assertEqual(request.status, "declined")
        self.assertEqual(Conversation.objects.count(), 0)

    def test_private_and_unsearchable_people_are_not_suggestions(self):
        UserProfile.objects.filter(user=self.pending).update(searchable=False)
        search = self.client.get(self.start, {"q": self.pending.username})
        self.assertNotContains(search, "Profil Makolo")
        UserProfile.objects.filter(user=self.pending).update(searchable=True)
        ProfileVisibilityPolicy.objects.create(owner=self.pending, target_kind="field", field_key="name")
        search = self.client.get(self.start, {"q": "Chosen"})
        self.assertContains(search, "direct_test")
        self.assertNotContains(search, "pending_test")

    def test_unavailable_recipient_is_not_created(self):
        ActionNetworkBlock.objects.create(blocker_profile=self.direct, blocked_profile=self.actor,
                                          created_by=self.direct)
        response = self.client.get(self.start, {"q": self.direct.username})
        self.assertNotContains(response, "Ouvrir la conversation")
        self.assertFalse(Conversation.objects.exists())
