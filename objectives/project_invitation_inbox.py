"""Bounded, owner-scoped reads of pending Project invitation inboxes."""
from datetime import datetime
from uuid import UUID

from django.core import signing
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from .models import ProjectInvitation, ProjectInvitationStatus


_PAGE_SIZE = 100  # Preserve the historical first response size.
_CURSOR_SALT = "objectives-project-invitation-inbox-v1"


def _decode_cursor(raw, *, profile):
    if not isinstance(raw, str) or not raw or len(raw) > 4096:
        raise ValidationError("Cette lecture a changé. Revenez aux premières invitations.")
    try:
        data = signing.loads(raw, salt=_CURSOR_SALT, max_age=7 * 86400)
        if not isinstance(data, dict) or data.get("version") != 1 or data.get("viewer") != str(profile.pk):
            raise ValueError("cursor scope")
        ceiling = datetime.fromisoformat(data["ceiling"])
        last_date = datetime.fromisoformat(data["date"])
        last_pk = UUID(data["id"])
        if timezone.is_naive(ceiling) or timezone.is_naive(last_date) or last_date > ceiling:
            raise ValueError("cursor ordering")
    except (signing.BadSignature, KeyError, ValueError, TypeError, OverflowError) as exc:
        raise ValidationError("Cette lecture a changé. Revenez aux premières invitations.") from exc
    return ceiling, last_date, last_pk


def pending_project_invitation_page(profile, *, cursor=None):
    """Stable continuation, never an authorization or an immutable snapshot.

    Every page reapplies the current invitee and PENDING state constraints.
    The ceiling prevents newer invitations from reshuffling this read; they
    are discovered by refreshing its first page. Removing an earlier row
    cannot shift an offset and make a still-pending later invitation invisible.
    """
    if not getattr(profile, "is_authenticated", False):
        raise ValidationError("Invitations indisponibles.")
    rows = ProjectInvitation.objects.filter(
        invitee=profile, status=ProjectInvitationStatus.PENDING,
    )
    if cursor is None:
        ceiling = timezone.now()
    else:
        ceiling, last_date, last_pk = _decode_cursor(cursor, profile=profile)
        rows = rows.filter(Q(created_at__lt=last_date) | Q(created_at=last_date, pk__gt=last_pk))
    received = list(
        rows.filter(created_at__lte=ceiling)
        .select_related("project", "role", "invited_by")
        .order_by("-created_at", "pk")[:_PAGE_SIZE + 1]
    )
    page = received[:_PAGE_SIZE]
    next_cursor = None
    if len(received) > _PAGE_SIZE:
        marker = page[-1]
        next_cursor = signing.dumps({
            "version": 1, "viewer": str(profile.pk), "ceiling": ceiling.isoformat(),
            "date": marker.created_at.isoformat(), "id": str(marker.pk),
        }, salt=_CURSOR_SALT, compress=True)
    return {"results": page, "next_cursor": next_cursor, "has_more": next_cursor is not None}
