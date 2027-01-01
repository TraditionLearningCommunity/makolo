"""CONV-47: explicit participation withdrawal, not a contextual departure."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from groups.models import Group, GroupMembership, GroupMembershipStatus
from .core_models import ConversationContextKind, ConversationParticipationStatus
from .services import activate_participation, ensure_context_conversation


class ExplicitLeaveReceiptTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="leave-owner", password="x")
        self.member = User.objects.create_user(username="leave-member", password="x")
        self.guest = User.objects.create_user(username="leave-guest", password="x")
        self.group = Group.objects.create(name="Collectif", owner_profile=self.owner)
        self.membership = GroupMembership.objects.create(
            group=self.group, profile=self.member,
            status=GroupMembershipStatus.ACTIVE,
        )
        self.conversation = ensure_context_conversation(
            actor=self.owner, kind=ConversationContextKind.GROUP, group=self.group,
        )
        self.participation = activate_participation(
            actor=self.owner, conversation=self.conversation, profile=self.member,
        )

    def url(self, name):
        return reverse(f"conversations-api:{name}", kwargs={"pk": self.conversation.pk})

    def leave(self, actor, participation, **changes):
        self.client.force_login(actor)
        data = {
            "action": "leave", "participation_id": str(participation.pk),
            "joined_at": participation.joined_at.isoformat(),
        }
        data.update(changes)
        return self.client.post(self.url("self-entry"), data, content_type="application/json")

    def test_owner_projection_and_derived_access_survive_exact_withdrawal(self):
        self.client.force_login(self.member)
        before = self.client.get(self.url("participants")).json()
        self.assertTrue(before["can_leave"])
        self.assertEqual(before["members"]["self_participation"], {
            "id": str(self.participation.pk),
            "joined_at": self.participation.joined_at.isoformat(),
        })
        web = self.client.get(reverse("conversations:participants", kwargs={"pk": self.conversation.pk}))
        self.assertContains(web, "Retirer ma participation explicite")
        result = self.leave(self.member, self.participation)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result["Cache-Control"], "private, no-store")
        self.assertEqual(result.json(), {
            "id": str(self.participation.pk), "status": "left",
            "conversation_id": str(self.conversation.pk),
            "joined_at": self.participation.joined_at.isoformat(),
            "access_remaining": True,
        })
        self.participation.refresh_from_db()
        self.membership.refresh_from_db()
        self.assertEqual(self.participation.status, ConversationParticipationStatus.LEFT)
        self.assertEqual(self.membership.status, GroupMembershipStatus.ACTIVE)
        after = self.client.get(self.url("participants")).json()
        self.assertFalse(after["can_leave"])
        self.assertIsNone(after["members"]["self_participation"])
        self.assertEqual(after["members"]["people"], [])

    def test_stale_activation_and_foreign_id_do_not_remove_current_participation(self):
        stale = self.participation.joined_at.isoformat()
        result = self.leave(self.member, self.participation)
        self.assertEqual(result.status_code, 200)
        current = activate_participation(
            actor=self.owner, conversation=self.conversation, profile=self.member,
        )
        # A later activation can reuse the same canonical participation PK.
        self.assertEqual(current.pk, self.participation.pk)
        current.joined_at += timedelta(seconds=1)
        current.save(update_fields=["joined_at"])
        self.assertEqual(
            self.leave(self.member, current, joined_at=stale).status_code, 400,
        )
        other = activate_participation(
            actor=self.owner, conversation=self.conversation, profile=self.guest,
        )
        self.assertEqual(
            self.leave(self.member, current, participation_id=str(other.pk)).status_code,
            400,
        )
        current.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(current.status, ConversationParticipationStatus.ACTIVE)
        self.assertEqual(other.status, ConversationParticipationStatus.ACTIVE)

    def test_explicit_only_access_ends_without_altering_other_participation(self):
        other = activate_participation(
            actor=self.owner, conversation=self.conversation, profile=self.guest,
        )
        result = self.leave(self.guest, other)
        self.assertEqual(result.status_code, 200)
        self.assertFalse(result.json()["access_remaining"])
        self.assertEqual(self.client.get(self.url("participants")).status_code, 404)
        self.participation.refresh_from_db()
        self.assertEqual(self.participation.status, ConversationParticipationStatus.ACTIVE)
