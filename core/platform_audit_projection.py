"""Read-only, owner-scoped history for existing Operations interventions."""
from urllib.parse import urlencode
from uuid import UUID

from django.core import signing
from django.db.models import Q
from django.http import Http404
from django.urls import reverse
from django.utils.dateparse import parse_datetime

from events.models import EventStatus, EventVisibility
from operations.permissions import user_can_access_operations
from operations.selectors import (
    get_operations_audit_logs,
    get_operations_events,
    get_operations_organizations,
)
from organizations.models import OrganizationVerificationStatus, SpaceLifecycle

PAGE_SIZE = 60
CURSOR_MAX_AGE = 3600

# The expanded history is deliberately limited to documented Operations
# lifecycle, verification and moderation actions, not every domain that
# happens to use the OperationsAuditLog persistence model.
TARGET_ACTIONS = {
    "organization": (
        "organization.lifecycle_changed",
        "platform.space_lifecycle_decision",
        "organization.verification_changed",
    ),
    "event": (
        "event.moderation.unlist",
        "event.moderation.private",
        "event.moderation.cancel",
        "event.moderation.restore_public",
    ),
}


class InvalidAuditCriteria(ValueError):
    """Unknown or expired journal criteria, not a claim about owner facts."""


def _target(actor, target_type, target_id):
    if target_type not in TARGET_ACTIONS:
        raise InvalidAuditCriteria
    try:
        target_id = UUID(target_id)
    except (ValueError, TypeError, AttributeError) as exc:
        raise InvalidAuditCriteria from exc

    # Reuse owner selectors; a historical reference never grants access to
    # an object. Only the authorized current name is retrieved.
    if target_type == "organization":
        label = (
            get_operations_organizations(actor)
            .filter(pk=target_id)
            .order_by()
            .values_list("name", flat=True)
            .first()
        )
        route = "platform_web:investigation-space"
    else:
        label = (
            get_operations_events(actor)
            .filter(pk=target_id)
            .order_by()
            .values_list("activity__title", flat=True)
            .first()
        )
        route = "platform_web:investigation-event"
    if label is None:
        raise Http404
    return str(target_id), label, reverse(route, args=[target_id])


def _cursor_salt(actor, target_type, target_id):
    # Bind the signed position to the requesting operator and exact target.
    return f"platform.audit.target.v1:{actor.pk}:{target_type}:{target_id}"


def _before_cursor(actor, target_type, target_id, token):
    try:
        data = signing.loads(
            token, salt=_cursor_salt(actor, target_type, target_id), max_age=CURSOR_MAX_AGE,
        )
        timestamp = parse_datetime(data["date"])
        pk = UUID(data["pk"])
        if timestamp is None or timestamp.tzinfo is None:
            raise ValueError
    except (signing.BadSignature, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise InvalidAuditCriteria from exc
    return Q(created_at__lt=timestamp) | Q(created_at=timestamp, pk__lt=pk)


def _next_url(actor, target_type, target_id, row):
    token = signing.dumps(
        {"date": row.created_at.isoformat(), "pk": str(row.pk)},
        salt=_cursor_salt(actor, target_type, target_id),
    )
    return reverse("platform_web:audit") + "?" + urlencode({
        "target_type": target_type,
        "target_id": target_id,
        "before": token,
    })


def _mapping(value):
    return value if isinstance(value, dict) else {}


def _present_target_row(row):
    """Disclose only fields necessary to read an admitted owner trace."""
    before, after = _mapping(row.before), _mapping(row.after)
    action = row.action
    fields = (
        [("Vérification", "verification_status", OrganizationVerificationStatus)]
        if action == "organization.verification_changed"
        else [("Situation", "lifecycle", SpaceLifecycle)]
        if row.target_type == "organization"
        else [("État", "status", EventStatus), ("Visibilité", "visibility", EventVisibility)]
    )
    changes = []
    for label, key, choices in fields:
        old_value, new_value = before.get(key), after.get(key)
        labels = dict(choices.choices)
        if isinstance(old_value, str) and isinstance(new_value, str) and old_value in labels and new_value in labels:
            if old_value != new_value:
                changes.append({"label": label, "before": labels[old_value], "after": labels[new_value]})
    reason = _mapping(row.metadata).get("reason")
    return {
        "action": action,
        "actor": row.actor,
        "target_type": row.target_type,
        "target_id": row.target_id,
        "summary": row.summary,
        "created_at": row.created_at,
        "after": {"lifecycle": after.get("lifecycle")},
        "metadata": {"reason": reason if isinstance(reason, str) else None},
        "changes": changes,
    }


def build_platform_audit_page(actor, *, target_type="", target_id="", before=""):
    # Defense in depth: the calling Platform view and owner selectors also
    # check authority. Do not even resolve a target when it is unavailable.
    if not user_can_access_operations(actor):
        raise Http404
    queryset = get_operations_audit_logs(actor).order_by("-created_at", "-pk")
    if not target_type and not target_id:
        if before:
            raise InvalidAuditCriteria
        # Existing bounded general journal: no new global search or expansion.
        rows = list(queryset[:PAGE_SIZE + 1])
        scope = {"audit_targeted": False}
    else:
        target_id, label, investigation_url = _target(actor, target_type, target_id)
        queryset = queryset.filter(
            target_type=target_type, target_id=target_id,
            action__in=TARGET_ACTIONS[target_type],
        ).only(
            "id", "actor__id", "actor__first_name", "actor__last_name", "actor__username",
            "action", "target_type", "target_id", "summary", "before", "after", "metadata", "created_at",
        )
        if before:
            queryset = queryset.filter(_before_cursor(actor, target_type, target_id, before))
        rows = list(queryset[:PAGE_SIZE + 1])
        scope = {
            "audit_targeted": True,
            "audit_target_name": label,
            "audit_target_kind": "organisation" if target_type == "organization" else "événement",
            "audit_investigation_url": investigation_url,
            "audit_restart_url": reverse("platform_web:audit") + "?" + urlencode({
                "target_type": target_type, "target_id": target_id,
            }),
            "audit_continued": bool(before),
        }
    more = len(rows) > PAGE_SIZE
    page = rows[:PAGE_SIZE]
    return {
        **scope,
        "audit_rows": [_present_target_row(row) for row in page] if scope["audit_targeted"] else page,
        "audit_page_count": len(page),
        "audit_page_newest": page[0].created_at if page else None,
        "audit_page_oldest": page[-1].created_at if page else None,
        "audit_more": more,
        "audit_next_url": _next_url(actor, target_type, target_id, page[-1])
        if more and scope["audit_targeted"] else None,
    }
