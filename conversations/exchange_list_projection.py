"""Inbox facts derived from canonical Entry visibility and read watermarks."""
from django.core.exceptions import PermissionDenied
from django.db.models import BigIntegerField, Count, F, OuterRef, Q, Subquery, Value, Window
from django.db.models.functions import Coalesce, RowNumber
from django.utils import timezone

from .core_models import ConversationUserState
from .entry_models import ConversationEntryReceipt
from .entry_services import entry_read_scope
from .point_models import ConversationPoint, PointExchangeEntry


def exchange_list_summaries(profile, conversations, *, read_caches=None):
    """Batch only list facts: eligible point IDs, unread counts and latest entry.

    Authorization is evaluated using the same canonical scope as Entry detail.
    No raw message stream, participants, or full authors are loaded.
    """
    conversations = {conversation.pk: conversation for conversation in conversations}
    if not conversations:
        return {}
    at = timezone.now()
    visibility_cache, audience_cache, history_cache, manage_cache = (
        read_caches if read_caches is not None else ({}, {}, {}, {})
    )
    all_ids, own_ids = [], []
    points = ConversationPoint.objects.filter(
        conversation_id__in=conversations, kind="exchange",
    ).select_related("visibility_audience")
    for point in points.iterator(chunk_size=200):
        point.conversation = conversations[point.conversation_id]
        try:
            scope = entry_read_scope(
                profile, point, at=at, visibility_cache=visibility_cache,
                audience_cache=audience_cache, history_cache=history_cache,
                manage_cache=manage_cache,
            )
        except PermissionDenied:
            continue
        if scope == "all":
            all_ids.append(point.pk)
        elif scope == "own":
            own_ids.append(point.pk)

    eligible = PointExchangeEntry.objects.filter(
        Q(point_id__in=all_ids) | Q(point_id__in=own_ids, author=profile)
    )
    watermarks = ConversationEntryReceipt.objects.filter(
        point_id=OuterRef("point_id"), profile=profile,
    ).values("read_sequence")[:1]
    unread = dict(
        eligible.filter(moderation_state="visible").exclude(author=profile)
        .annotate(watermark=Coalesce(Subquery(watermarks), Value(0), output_field=BigIntegerField()))
        .filter(sequence__gt=F("watermark")).order_by()
        .values("point__conversation_id").annotate(count=Count("pk"))
        .values_list("point__conversation_id", "count")
    )
    latest = {
        entry["point__conversation_id"]: entry
        for entry in eligible.annotate(
            list_rank=Window(
                expression=RowNumber(), partition_by=[F("point__conversation_id")],
                order_by=[F("created_at").desc(), F("pk").desc()],
            )
        ).filter(list_rank=1).order_by().values(
            "point__conversation_id", "pk", "point_id", "body",
            "moderation_state", "created_at", "author_id",
        )
    }
    missing = [pk for pk, conversation in conversations.items()
               if getattr(conversation, "m9c_profile_states", None) is None]
    states = {
        state.conversation_id: state for state in
        ConversationUserState.objects.filter(profile=profile, conversation_id__in=missing)
    }
    summaries = {}
    for pk, conversation in conversations.items():
        prefetched = getattr(conversation, "m9c_profile_states", None)
        state = (prefetched[0] if prefetched else None) if prefetched is not None else states.get(pk)
        entry = latest.get(pk)
        summaries[pk] = {
            "unread_count": unread.get(pk, 0),
            "last_message": ({
                "id": str(entry["pk"]), "point_id": str(entry["point_id"]),
                "body": entry["body"][:160] if entry["moderation_state"] == "visible" else "",
                "removed": entry["moderation_state"] != "visible",
                "created_at": entry["created_at"], "own": entry["author_id"] == profile.pk,
            } if entry else None),
            "personal_state": {"pinned": bool(state and state.pinned_at), "muted": bool(state and state.muted_at)},
            "group_discussion": conversation.context.kind != "direct",
        }
    return summaries


def exchange_list_summary(profile, conversation):
    return exchange_list_summaries(profile, [conversation])[conversation.pk]
