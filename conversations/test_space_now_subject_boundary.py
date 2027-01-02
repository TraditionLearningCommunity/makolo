"""Represented response is permitted, but not an expected Space subject."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from organizations.models import Organization

from .attention import attention_points_for_profile
from .audience_models import ConversationAudienceRuleKind, ConversationAudienceRuleOperation
from .audience_services import add_audience_rule, create_audience_set
from .core_models import ConversationContextKind
from .point_models import ConversationPointKind, ConversationPointResponseMode
from .point_services import create_point, point_expected_from, submit_point_response
from .services import ensure_context_conversation


class RepresentedConversationAttentionBoundaryTests(TestCase):
    def test_personal_audience_is_not_an_implicit_expected_space_subject(self):
        User = get_user_model()
        publisher = User.objects.create_user(username="now-conv-publisher")
        actor = User.objects.create_user(username="now-conv-representative")
        space = Organization.objects.create(name="Conversation scope", created_by=publisher)
        for person in (publisher, actor):
            grant_space_role(profile=person, space=space, role=SystemRoleCode.SPACE_OWNER)
        conversation = ensure_context_conversation(
            actor=publisher, kind=ConversationContextKind.SPACE, space=space,
        )
        audience = create_audience_set(actor=publisher, conversation=conversation, label="Destinataire personnel")
        add_audience_rule(
            actor=publisher, audience_set=audience,
            operation=ConversationAudienceRuleOperation.INCLUDE,
            kind=ConversationAudienceRuleKind.EXPLICIT_PROFILE, profile=actor,
        )
        point = create_point(
            actor=publisher, conversation=conversation,
            kind=ConversationPointKind.QUESTION,
            response_mode=ConversationPointResponseMode.FREE_TEXT,
            title="Votre réponse personnelle",
            visibility_audience=audience, response_audience=audience,
            expected_action_audience=audience,
        )
        self.assertTrue(point_expected_from(actor, point))
        self.assertIn(point.pk, {row.point_id for row in attention_points_for_profile(actor)})
        api = APIClient()
        api.force_authenticate(actor)
        now = api.get(f"/api/v1/organizations/workspaces/{space.slug}/now/")
        self.assertEqual(now.status_code, 200, now.data)
        self.assertNotIn(str(point.pk), str(now.data["items"]))
        # The owner permits represented contribution, but did not establish an
        # expected organizational subject. Its distinct response identity
        # must not clear the explicit Profile expectation.
        represented = submit_point_response(
            actor=actor, point=point, value="Réponse distincte de l’Espace", represented_space=space,
        )
        self.assertEqual(represented.represented_space, space)
        self.assertTrue(point_expected_from(actor, point))
        self.assertIn(point.pk, {row.point_id for row in attention_points_for_profile(actor)})
        personal = submit_point_response(actor=actor, point=point, value="Réponse personnelle")
        self.assertIsNone(personal.represented_space_id)
        self.assertNotIn(point.pk, {row.point_id for row in attention_points_for_profile(actor)})
