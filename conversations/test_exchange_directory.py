"""CONV-41: direct discovery of authorized free exchanges on existing surfaces."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role
from organizations.models import Organization

from .audience_models import ConversationAudienceRuleKind, ConversationAudienceRuleOperation
from .audience_services import add_audience_rule, create_audience_set
from .contact_models import ContactIntent
from .contact_services import create_contact_request, ensure_direct_conversation, respond_to_contact_request
from .core_models import ConversationContextKind, ConversationHistoryPolicy
from .point_models import ConversationPointKind
from .point_services import create_exchange_entry, create_point
from .services import activate_participation, ensure_context_conversation, remove_participation


class ExchangeDirectoryTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="directory-owner", password="SyntheticPass2026!")
        self.viewer = User.objects.create_user(username="directory-viewer", password="SyntheticPass2026!")
        self.peer = User.objects.create_user(username="directory-peer", password="SyntheticPass2026!")
        self.stranger = User.objects.create_user(username="directory-stranger", password="SyntheticPass2026!")
        self.space = Organization.objects.create(name="Groupe de travail", created_by=self.owner)
        activity = Activity.objects.create(space=self.space, created_by=self.owner, title="Activité collective")
        grant_activity_role(profile=self.owner, activity=activity, role_code=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        self.collective = ensure_context_conversation(actor=self.owner, kind=ConversationContextKind.ACTIVITY, activity=activity)
        self.membership = activate_participation(actor=self.owner, conversation=self.collective, profile=self.viewer)
        activate_participation(actor=self.owner, conversation=self.collective, profile=self.peer)

    def point(self, conversation, title, *, kind=ConversationPointKind.EXCHANGE, **kwargs):
        return create_point(actor=self.owner, conversation=conversation, title=title, kind=kind, **kwargs)

    def page(self, conversation, *, section="exchanges", **kwargs):
        return self.client.get(reverse("conversations-api:point-depth", kwargs={"pk": conversation.pk}), {"section": section, **kwargs})

    def directory(self, conversation, **kwargs):
        return self.client.get(reverse("conversations:history", kwargs={"pk": conversation.pk}), {"section": "exchanges", **kwargs})

    def test_collective_directory_lists_multiple_exchange_depths_not_structured_points(self):
        old = self.point(self.collective, "Premier échange")
        self.point(self.collective, "Information structurée", kind=ConversationPointKind.INFORMATION)
        new = self.point(self.collective, "Dernier échange")
        self.point(self.collective, "Brouillon", publish=False)
        self.client.force_login(self.viewer)
        detail = self.client.get(reverse("conversations:detail", kwargs={"pk": self.collective.pk}))
        self.assertContains(detail, reverse("conversations:history", kwargs={"pk": self.collective.pk}) + "?section=exchanges")
        listing = self.directory(self.collective)
        self.assertContains(listing, ">Échanges</h1>")
        self.assertContains(listing, 'aria-label="Rechercher dans la conversation"')
        for exchange in (old, new):
            url = reverse("conversations:exchange-detail", kwargs={"point_pk": exchange.pk})
            self.assertContains(listing, url)
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertNotContains(listing, "Information structurée")
        self.assertNotContains(listing, "Brouillon")
        self.assertNotContains(listing, 'data-conversation-thread')
        page = self.page(self.collective)
        self.assertEqual(page.status_code, 200)
        self.assertEqual([x["id"] for x in page.json()["results"]], [str(new.pk), str(old.pk)])
        self.assertEqual(page.json()["section"], "exchanges")
        self.assertEqual(self.page(self.collective, section="all").status_code, 200)

    def test_personal_direct_consent_uses_same_directory(self):
        request = create_contact_request(actor=self.owner, recipient=self.viewer, intent=ContactIntent.QUESTION, message="Une question")
        respond_to_contact_request(actor=self.viewer, contact_request=request, accept=True)
        direct = ensure_direct_conversation(actor=self.owner, target=self.viewer)
        exchange = self.point(direct, "Échange personnel")
        self.client.force_login(self.viewer)
        detail = self.client.get(reverse("conversations:detail", kwargs={"pk": direct.pk}))
        self.assertContains(detail, reverse("conversations:history", kwargs={"pk": direct.pk}) + "?section=exchanges")
        self.assertContains(detail, ">Échanges</a>")
        directory = self.directory(direct)
        self.assertContains(directory, ">Échanges</h1>")
        self.assertContains(directory, 'aria-label="Rechercher dans la conversation"')
        self.assertContains(directory, reverse("conversations:exchange-detail", kwargs={"point_pk": exchange.pk}))
        self.assertEqual([x["id"] for x in self.page(direct).json()["results"]], [str(exchange.pk)])
        self.client.force_login(self.stranger)
        self.assertEqual(self.page(direct).status_code, 404)
        self.assertEqual(self.directory(direct).status_code, 403)

    def test_cursor_scope_private_content_and_revocation(self):
        audience = create_audience_set(actor=self.owner, conversation=self.collective, label="Uniquement le peer")
        add_audience_rule(actor=self.owner, audience_set=audience, operation=ConversationAudienceRuleOperation.INCLUDE,
                          kind=ConversationAudienceRuleKind.EXPLICIT_PROFILE, profile=self.peer)
        hidden = self.point(self.collective, "Échange réservé", visibility_audience=audience)
        earlier = self.point(self.collective, "Échange précédent")
        newest = self.point(self.collective, "Échange privé des répondants", response_visibility="respondent_and_authorities")
        create_exchange_entry(actor=self.peer, point=newest, body="Observation confidentielle")
        self.client.force_login(self.viewer)
        listing = self.directory(self.collective)
        self.assertNotContains(listing, "Échange réservé")
        self.assertNotContains(listing, "Observation confidentielle")
        self.assertNotContains(listing, reverse("conversations:exchange-detail", kwargs={"point_pk": hidden.pk}))
        self.assertEqual(self.page(self.collective, q="Observation confidentielle").json()["results"], [])
        first = self.page(self.collective, limit=1)
        self.assertEqual(first.status_code, 200)
        cursor = first.json()["next_cursor"]
        self.assertIsNotNone(cursor)
        self.assertEqual(first.json()["results"][0]["id"], str(newest.pk))
        self.assertEqual([x["id"] for x in self.page(self.collective, limit=1, cursor=cursor).json()["results"]], [str(earlier.pk)])
        self.assertEqual(self.page(self.collective, section="all", limit=1, cursor=cursor).status_code, 400)
        self.client.force_login(self.peer)
        self.assertEqual(self.page(self.collective, limit=1, cursor=cursor).status_code, 400)
        remove_participation(actor=self.owner, participation=self.membership)
        self.client.force_login(self.viewer)
        self.assertEqual(self.page(self.collective, limit=1, cursor=cursor).status_code, 404)
        self.assertEqual(self.directory(self.collective).status_code, 403)
        self.assertEqual(self.client.get(reverse("conversations:exchange-detail", kwargs={"point_pk": newest.pk})).status_code, 404)

    def test_from_join_history_bound_is_preserved(self):
        self.collective.history_policy = ConversationHistoryPolicy.FROM_JOIN
        self.collective.save(update_fields=["history_policy", "updated_at"])
        old = self.point(self.collective, "Avant adhésion")
        activate_participation(actor=self.owner, conversation=self.collective, profile=self.stranger)
        new = self.point(self.collective, "Après adhésion")
        self.client.force_login(self.stranger)
        self.assertNotContains(self.directory(self.collective), reverse("conversations:exchange-detail", kwargs={"point_pk": old.pk}))
        self.assertEqual([x["id"] for x in self.page(self.collective).json()["results"]], [str(new.pk)])

    def test_web_directory_keeps_page_boundary_and_filter(self):
        exchanges = [self.point(self.collective, f"Échange document {i:02d}") for i in range(26)]
        self.client.force_login(self.viewer)
        first = self.directory(self.collective, q="Échange document")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(len(first.context["results"]), 25)
        self.assertIsNotNone(first.context["next_cursor"])
        self.assertContains(first, "Voir les échanges plus anciens")
        self.assertContains(first, "section=exchanges")
        self.assertNotContains(first, reverse("conversations:exchange-detail", kwargs={"point_pk": exchanges[0].pk}))
        second = self.directory(self.collective, q="Échange document", cursor=first.context["next_cursor"])
        self.assertEqual(second.status_code, 200)
        self.assertEqual([p.pk for p in second.context["results"]], [exchanges[0].pk])
        self.assertIsNone(second.context["next_cursor"])
        self.assertContains(second, reverse("conversations:exchange-detail", kwargs={"point_pk": exchanges[0].pk}))
        invalid = self.directory(self.collective, q="autre", cursor=first.context["next_cursor"])
        self.assertContains(invalid, "Cette recherche a changé.")
        self.assertEqual(invalid.context["results"], [])
