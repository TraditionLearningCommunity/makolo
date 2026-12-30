"""Inbox API query budgets using synthetic owner-authorized data."""
from collections import Counter
from time import perf_counter

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from .core_models import ConversationContextKind
from .point_services import create_point
from .services import ensure_context_conversation
from .entry_services import send_entry


class ConversationInboxPerformanceTests(TestCase):
    def test_inbox_projection_queries_and_private_entries(self):
        user = get_user_model()
        viewer = user.objects.create_user(username="budget-viewer")
        owner = user.objects.create_user(username="budget-owner")
        outsider = user.objects.create_user(username="budget-outsider")
        for index in range(30):
            conversation = ensure_context_conversation(
                actor=owner, kind=ConversationContextKind.DIRECT,
                direct_profile_a=owner, direct_profile_b=viewer,
                purpose_key=f"budget-{index}", separation_reason="Synthetic benchmark",
                title_override=f"Budget {index:02}",
            )
            for ix in range(2):
                point = create_point(actor=owner, conversation=conversation, kind="exchange",
                                     title=f"Exchange {ix}", response_visibility="point_viewers")
                send_entry(actor=owner, point=point, body=f"Public {ix}", client_reference=f"entry-{index}-{ix}")
            private = create_point(actor=owner, conversation=conversation, kind="exchange",
                                   title="Restricted", response_visibility="authorities_only")
            send_entry(actor=owner, point=private, body="Private authority message", client_reference=f"private-{index}")
        self.client.force_login(viewer)
        url = reverse("conversations-api:list")
        query_counts = {}
        for limit in (10, 30):
            stats = Counter()
            sql_elapsed = 0.0
            def probe(execute, sql, params, many, context):
                nonlocal sql_elapsed
                started = perf_counter()
                try:
                    return execute(sql, params, many, context)
                finally:
                    sql_elapsed += perf_counter() - started
                    stats[sql] += 1
            start = perf_counter()
            with connection.execute_wrapper(probe):
                response = self.client.get(url, {"limit": limit})
            elapsed = perf_counter() - start
            self.assertEqual(response.status_code, 200)
            rows = response.json()["results"]
            self.assertEqual(len(rows), limit)
            for row in rows:
                # Direct parties own management; private authority entries are then visible.
                self.assertEqual(row["unread_count"], 3)
                self.assertEqual(row["last_message"]["body"], "Private authority message")
            query_counts[limit] = sum(stats.values())
            self.assertLess(query_counts[limit], 50)
            print(f"INBOX_PROBE limit={limit} queries={query_counts[limit]} total_s={elapsed:.6f} sql_s={sql_elapsed:.6f} response_bytes={len(response.content)}")
            for sql, count in stats.most_common(10):
                print("QUERY", count, sql[:220])
        self.assertLessEqual(query_counts[30] - query_counts[10], 4)
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(url).json()["results"], [])


class ConversationInboxAudienceTests(TestCase):
    def test_batch_matches_canonical_entry_selection_and_respects_audience(self):
        from django.utils import timezone
        from .audience_models import ConversationAudienceRuleKind, ConversationAudienceRuleOperation
        from .audience_services import add_audience_rule, create_audience_set
        from .entry_services import acknowledge_entries, delete_entry, entries_for
        from .exchange_list_projection import exchange_list_summaries
        from .point_services import point_visible_to

        user = get_user_model()
        viewer = user.objects.create_user(username="authority-viewer")
        owner = user.objects.create_user(username="authority-owner")
        unrelated = user.objects.create_user(username="authority-unrelated")
        conversations = [
            ensure_context_conversation(
                actor=owner, kind=ConversationContextKind.DIRECT,
                direct_profile_a=owner, direct_profile_b=viewer,
                purpose_key=f"equivalence-{index}", separation_reason="Synthetic equivalence",
            ) for index in range(2)
        ]
        for index, conversation in enumerate(conversations):
            first = create_point(actor=owner, conversation=conversation, kind="exchange")
            entry = send_entry(actor=owner, point=first, body="Read", client_reference=f"read-{index}")
            acknowledge_entries(actor=viewer, point=first, delivered_sequence=entry.sequence, read_sequence=entry.sequence)
            second = create_point(actor=owner, conversation=conversation, kind="exchange")
            send_entry(actor=owner, point=second, body="Unread", client_reference=f"unread-{index}")
            deleted = send_entry(actor=owner, point=second, body="Removed", client_reference=f"removed-{index}")
            delete_entry(actor=owner, entry=deleted)
            audience = create_audience_set(actor=owner, conversation=conversation, label=f"Private {index}")
            add_audience_rule(
                actor=owner, audience_set=audience,
                operation=ConversationAudienceRuleOperation.INCLUDE,
                kind=ConversationAudienceRuleKind.EXPLICIT_PROFILE, profile=owner,
            )
            hidden = create_point(actor=owner, conversation=conversation, kind="exchange", visibility_audience=audience)
            send_entry(actor=owner, point=hidden, body="Forbidden message", client_reference=f"forbidden-{index}")

        actual = exchange_list_summaries(viewer, conversations)
        for conversation in conversations:
            unread, latest = 0, None
            for point in conversation.points.filter(kind="exchange"):
                if not point_visible_to(viewer, point, at=timezone.now()):
                    continue
                rows = entries_for(viewer, point)
                receipt = point.entry_receipts.filter(profile=viewer).first()
                unread += rows.filter(moderation_state="visible", sequence__gt=receipt.read_sequence if receipt else 0).exclude(author=viewer).count()
                entry = rows.order_by("-created_at", "-pk").first()
                if entry and (latest is None or (entry.created_at, entry.pk) > (latest.created_at, latest.pk)):
                    latest = entry
            summary = actual[conversation.pk]
            self.assertEqual(unread, 1)
            self.assertEqual(summary["unread_count"], unread)
            self.assertEqual(summary["last_message"]["id"], str(latest.pk))
            self.assertTrue(summary["last_message"]["removed"])
            self.assertEqual(summary["last_message"]["body"], "")
        self.client.force_login(viewer)
        response = self.client.get(reverse("conversations-api:list"))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(b"Forbidden message", response.content)
        self.client.force_login(unrelated)
        self.assertEqual(self.client.get(reverse("conversations-api:list")).json()["results"], [])


class ConversationListGrantEquivalenceTests(TestCase):
    def test_live_sql_proof_is_subset_of_canonical_viewers_all_contexts(self):
        from activities.models import Activity
        from groups.models import Group
        from organizations.models import Organization
        from .audience_services import annotate_explicit_list_viewers, has_explicit_list_viewer_grant
        from .core_models import Conversation
        from .presentation import _accessible_conversations, _can_view_list_conversation
        from .services import activate_participation, can_view_conversation, remove_participation

        user = get_user_model()
        owner = user.objects.create_user(username="grant-owner", is_superuser=True)
        viewer = user.objects.create_user(username="grant-viewer")
        outsider = user.objects.create_user(username="grant-other")
        activity = Activity.objects.create(owner_profile=owner, created_by=owner, title="Synthetic owner activity")
        space = Organization.objects.create(name="Synthetic space", created_by=owner)
        group = Group.objects.create(name="Synthetic group", owner_profile=owner, created_by=owner)
        rows = [
            ensure_context_conversation(actor=owner, kind=ConversationContextKind.DIRECT,
                                        direct_profile_a=owner, direct_profile_b=viewer),
            ensure_context_conversation(actor=owner, kind=ConversationContextKind.ACTIVITY, activity=activity),
            ensure_context_conversation(actor=owner, kind=ConversationContextKind.SPACE, space=space),
            ensure_context_conversation(actor=owner, kind=ConversationContextKind.GROUP, group=group),
        ]
        # An incomplete Conversation is not an implicit grant, even to staff.
        rows.append(Conversation.objects.create(created_by=owner))
        participation = activate_participation(actor=owner, conversation=rows[1], profile=viewer)
        activate_participation(actor=owner, conversation=rows[2], profile=viewer)

        def compare():
            for profile in (owner, viewer, outsider):
                canonical = {row.pk for row in rows if can_view_conversation(profile, row)}
                projected = {row.pk for row in _accessible_conversations(profile, limit=None)}
                self.assertEqual(projected, canonical)
                annotated = annotate_explicit_list_viewers(Conversation.objects.filter(pk__in=[row.pk for row in rows]), profile)
                for row in annotated:
                    expected = row.pk in canonical
                    if has_explicit_list_viewer_grant(profile, row):
                        self.assertTrue(expected)
                    self.assertEqual(_can_view_list_conversation(profile, row), expected)
            foreign = annotate_explicit_list_viewers(Conversation.objects.filter(pk=rows[0].pk), viewer).get()
            self.assertFalse(has_explicit_list_viewer_grant(outsider, foreign))

        compare()
        remove_participation(actor=owner, participation=participation)
        compare()
        self.assertNotIn(rows[1].pk, {row.pk for row in _accessible_conversations(viewer, limit=None)})
        # Deliberately retain the previously loaded active Profile in memory.
        user.objects.filter(pk=viewer.pk).update(is_active=False)
        self.assertTrue(viewer.is_active)
        compare()
        self.assertEqual(list(_accessible_conversations(viewer, limit=None)), [])
