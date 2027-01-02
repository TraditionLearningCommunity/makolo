from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from uuid import uuid4

from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from conversations.audience_models import ConversationAudienceRuleKind, ConversationAudienceRuleOperation
from conversations.audience_services import add_audience_rule, create_audience_set
from conversations.core_models import ConversationContextKind
from conversations.point_models import ConversationPointKind, ConversationPointResponseMode
from conversations.point_services import create_point
from conversations.services import ensure_context_conversation
from core.home_views import _web_now_item
from core.api.personal_projections import _action_links
from preparation.contextual_actions import (
    ContextualAction, ContextualActionIdentity, ContextualActionPriority,
    ContextualActionability,
)
from organizations.models import Organization


class NowConversationFocusTests(TestCase):
    def test_two_owner_points_in_one_conversation_preserve_exact_handoffs(self):
        user = get_user_model()
        publisher = user.objects.create_user(username="now-focus-publisher")
        reader = user.objects.create_user(username="now-focus-reader")
        space = Organization.objects.create(name="Now focus", created_by=publisher)
        for profile in (publisher, reader):
            grant_space_role(profile=profile, space=space, role=SystemRoleCode.SPACE_OWNER)
        conversation = ensure_context_conversation(
            actor=publisher, kind=ConversationContextKind.SPACE, space=space,
        )
        audience = create_audience_set(actor=publisher, conversation=conversation, label="Lecteur")
        add_audience_rule(
            actor=publisher, audience_set=audience,
            operation=ConversationAudienceRuleOperation.INCLUDE,
            kind=ConversationAudienceRuleKind.EXPLICIT_PROFILE, profile=reader,
        )
        shared = dict(actor=publisher, conversation=conversation,
                      visibility_audience=audience, expected_action_audience=audience)
        question = create_point(
            **shared, kind=ConversationPointKind.QUESTION, title="Choisir une date",
            response_mode=ConversationPointResponseMode.FREE_TEXT, response_audience=audience,
        )
        information = create_point(
            **shared, kind=ConversationPointKind.INFORMATION, title="Lire la consigne",
            requires_acknowledgement=True,
        )
        self.client.force_login(reader)
        response = self.client.get(reverse("personal-projections:now"))
        self.assertEqual(response.status_code, 200)
        items = {row["summary"]: row for row in response.json()["data"]["items"]
                 if row["source"] == {"kind": "conversation", "id": str(conversation.pk)}}
        self.assertEqual(set(items), {question.title, information.title})
        self.assertNotEqual(items[question.title]["id"], items[information.title]["id"])
        detail = reverse("conversations-api:detail", kwargs={"pk": conversation.pk})
        web = reverse("conversations:detail", kwargs={"pk": conversation.pk})
        for point, capability, endpoint in (
            (question, "respond", "point-respond"),
            (information, "acknowledge", "point-acknowledge"),
        ):
            row = items[point.title]
            self.assertEqual(row["links"]["detail"], f"{detail}?focus_point={point.pk}")
            self.assertEqual(row["links"][capability], reverse(
                f"conversations-api:{endpoint}", kwargs={"point_pk": point.pk},
            ))
            self.assertEqual(row["capabilities"], [capability])
            self.assertEqual(row["business_actions"][0]["interaction_depth"], "focused")
            self.assertEqual(_web_now_item(row).url, f"{web}?focus={point.pk}#point-{point.pk}")
            self.assertEqual(self.client.get(row["links"]["detail"]).status_code, 200)
            self.assertEqual(self.client.get(row["links"]["web"]).status_code, 200)


class NowConversationFocusLinkTests(SimpleTestCase):
    def test_legacy_conversation_without_point_stays_generic(self):
        identifier = str(uuid4())
        action = ContextualAction(
            identity=ContextualActionIdentity(
                source_domain="conversations", source_key="conversation",
                action_key="revisit", context_type="conversation", context_id=identifier,
            ),
            kind="conversation.attention", reason_codes=("conversation.revisit",),
            priority=ContextualActionPriority.P3_PROGRESS,
            actionability=ContextualActionability.ACTIONABLE,
            label="Consulter", summary="Conversation", observed_at=timezone.now(),
        )
        self.assertEqual(_action_links(action), {
            "detail": reverse("conversations-api:detail", kwargs={"pk": identifier}),
        })
