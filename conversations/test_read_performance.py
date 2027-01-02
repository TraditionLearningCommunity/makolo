"""Regression coverage for owner-scoped read shortlisting (SQLite and PostgreSQL)."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from .attention import ACTION_REASONS, attention_points_for_profile, point_attention_reason
from .audience_models import ConversationAudienceRuleKind, ConversationAudienceRuleOperation
from .audience_services import (
    add_audience_rule, conversation_candidates_for_profile, create_audience_set,
)
from .core_models import ConversationContextKind
from .point_models import ConversationPoint, ConversationPointKind, ConversationPointResponseMode
from .point_services import create_point, update_point_personal_state
from .presentation import _accessible_conversations, conversation_rows_for_profile
from .services import can_view_conversation, ensure_context_conversation


class ConversationReadShortlistTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.viewer = User.objects.create_user(username="read_viewer", email="read_viewer@example.test")
        cls.author = User.objects.create_user(username="read_author", email="read_author@example.test")
        cls.other = User.objects.create_user(username="read_other", email="read_other@example.test")
        cls.outsider = User.objects.create_user(username="read_outsider", email="read_outsider@example.test")
        cls.visible = ensure_context_conversation(
            actor=cls.author, kind=ConversationContextKind.DIRECT,
            direct_profile_a=cls.author, direct_profile_b=cls.viewer,
        )
        cls.unrelated = ensure_context_conversation(
            actor=cls.other, kind=ConversationContextKind.DIRECT,
            direct_profile_a=cls.other, direct_profile_b=cls.outsider,
        )
        cls.audience = create_audience_set(actor=cls.author, conversation=cls.visible, label="Expected")
        add_audience_rule(
            actor=cls.author, audience_set=cls.audience,
            operation=ConversationAudienceRuleOperation.INCLUDE,
            kind=ConversationAudienceRuleKind.ALL_CONVERSATION_VIEWERS,
        )
        cls.question = create_point(
            actor=cls.author, conversation=cls.visible,
            kind=ConversationPointKind.QUESTION, response_mode=ConversationPointResponseMode.FREE_TEXT,
            title="Question", body="Please respond", expected_action_audience=cls.audience,
        )
        cls.info = create_point(
            actor=cls.author, conversation=cls.visible,
            kind=ConversationPointKind.INFORMATION, title="Information", body="For reference",
        )
        create_point(
            actor=cls.other, conversation=cls.unrelated,
            kind=ConversationPointKind.QUESTION, title="Private question", body="Private",
            response_mode=ConversationPointResponseMode.FREE_TEXT,
        )

    def test_candidate_superset_and_authorized_limit(self):
        candidates = set(conversation_candidates_for_profile(self.viewer).values_list("pk", flat=True))
        self.assertIn(self.visible.pk, candidates)
        self.assertNotIn(self.unrelated.pk, candidates)
        self.assertTrue(can_view_conversation(self.viewer, self.visible))
        self.assertFalse(can_view_conversation(self.viewer, self.unrelated))
        self.assertEqual([row.pk for row in _accessible_conversations(self.viewer, limit=1)], [self.visible.pk])
        self.assertEqual([row.conversation.pk for row in conversation_rows_for_profile(self.viewer, limit=1)], [self.visible.pk])

    def test_attention_matches_unfiltered_canonical_evaluator(self):
        update_point_personal_state(actor=self.viewer, point=self.info, revisit=True)
        at = timezone.now()
        for only_actionable in (False, True):
            expected = {}
            for point in ConversationPoint.objects.all():
                reason = point_attention_reason(self.viewer, point, at=at)
                if reason and (not only_actionable or reason in ACTION_REASONS):
                    expected[point.pk] = reason
            actual = {item.point_id: item.reason for item in attention_points_for_profile(
                self.viewer, at=at, only_actionable=only_actionable,
            )}
            self.assertEqual(actual, expected)
            self.assertEqual(actual[self.question.pk], "respond")
            self.assertEqual(self.info.pk in actual, not only_actionable)

    def test_non_actionable_and_unrelated_points_do_not_enter_evaluator(self):
        with patch("conversations.attention.point_attention_reason", wraps=point_attention_reason) as evaluator:
            attention_points_for_profile(self.viewer, only_actionable=True)
        self.assertEqual({call.args[1].pk for call in evaluator.call_args_list}, {self.question.pk})

    def test_audience_exclusion_is_rechecked_on_next_read(self):
        self.assertIn(self.question.pk, {item.point_id for item in attention_points_for_profile(self.viewer)})
        add_audience_rule(
            actor=self.author, audience_set=self.audience,
            operation=ConversationAudienceRuleOperation.EXCLUDE,
            kind=ConversationAudienceRuleKind.EXPLICIT_PROFILE, profile=self.viewer,
        )
        self.assertNotIn(self.question.pk, {item.point_id for item in attention_points_for_profile(self.viewer)})
