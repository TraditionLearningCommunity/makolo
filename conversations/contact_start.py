"""One owner-backed preparation and execution for Web and API contact starts."""
from datetime import datetime
from uuid import UUID

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .contact_models import ContactIntent, ContactRequest, ContactRequestStatus
from .contact_services import (
    can_start_direct_conversation, contact_policy_for, create_contact_request,
    ensure_direct_conversation, respond_to_contact_request,
)
from .participant_services import search_profile_contact_candidates


def select_contact_target(*, actor, identifier):
    if not isinstance(identifier, str):
        return None, None
    identifier = identifier.strip().lstrip("@")
    if not 2 <= len(identifier) <= 80:
        return None, None
    selected = next((candidate for candidate in search_profile_contact_candidates(
        actor=actor, query=identifier,
    ) if candidate["identifier"].casefold() == identifier.casefold()), None)
    if selected is None:
        return None, None
    target = get_user_model().objects.filter(
        username__iexact=selected["identifier"], is_active=True,
    ).first()
    return target, selected


def contact_intents(target):
    if not target:
        return []
    policy = contact_policy_for(target, persist=False)
    return [(value, label) for value, label in ContactIntent.choices
            if value != ContactIntent.OTHER or policy.allow_other_requests]


def prepare_contact_start(*, actor, query="", identifier=""):
    target, selected = select_contact_target(actor=actor, identifier=identifier)
    return {
        "candidates": search_profile_contact_candidates(actor=actor, query=query),
        "selected": selected if target else None,
        "can_open": bool(target and can_start_direct_conversation(actor, target)),
        "contact_intents": contact_intents(target),
        "pending_intents": pending_intents_for_contact(actor=actor, target=target),
    }


@transaction.atomic
def execute_contact_start(*, actor, identifier, action, intent="", message="", reference=""):
    target, _ = select_contact_target(actor=actor, identifier=identifier)
    if target is None:
        raise ValidationError("Choisissez un destinataire disponible.")
    if action == "open":
        conversation = ensure_direct_conversation(actor=actor, target=target)
        return {"kind": "conversation", "conversation_id": str(conversation.pk)}
    if (action != "request" or not isinstance(intent, str)
            or intent not in ContactIntent.values or not isinstance(message, str)
            or not 1 <= len(message.strip()) <= 500 or not isinstance(reference, str)
            or not 1 <= len(reference.strip()) <= 80):
        raise ValidationError("Choisissez une intention et écrivez votre demande de contact.")
    contact = create_contact_request(
        actor=actor, recipient=target, intent=intent, message=message.strip(),
        client_reference=reference.strip(),
    )
    if contact.intent != intent or contact.message != message.strip():
        raise ValidationError("Cette référence correspond à une autre demande.")
    return {"kind": "contact_request", "id": str(contact.pk), "status": contact.status}


def _pending_contacts(*, actor, direction):
    if direction not in {"received", "sent"}:
        raise ValidationError("Direction de contact invalide.")
    if not getattr(actor, "is_authenticated", False) or not actor.is_active:
        return ContactRequest.objects.none()
    owner, other = ("recipient", "sender") if direction == "received" else ("sender", "recipient")
    return ContactRequest.objects.filter(
        **{owner: actor, f"{other}__is_active": True},
        status=ContactRequestStatus.PENDING,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
             ).select_related(other).order_by("-created_at", "id")


def pending_contact_requests(*, actor, limit=50):
    return _pending_contacts(actor=actor, direction="received")[:limit]


def pending_sent_contact_requests(*, actor, limit=50):
    return _pending_contacts(actor=actor, direction="sent")[:limit]


_CONTACT_CURSOR_SALT = "conversation-personal-pending-contact-v1"


class ContactCursorInvalid(ValidationError):
    """Invalid or obsolete owner-bound pending-contact continuation."""


def page_pending_contacts(*, actor, direction, cursor=None, limit=50):
    """Traverse the existing pending collection, not a new contact history.

    Scope and order are bound to the viewer and direction; status, expiration,
    and the counterpart's current activity are re-evaluated on every request.
    New requests after the first page belong to a new traversal.
    """
    if direction not in {"received", "sent"} or type(limit) is not int or not 1 <= limit <= 100:
        raise ValidationError("Recherche de contacts invalide.")
    scope = {"version": 1, "viewer": str(actor.pk), "direction": direction, "limit": limit}
    snapshot = timezone.now()
    queryset = _pending_contacts(actor=actor, direction=direction)
    if cursor:
        if not isinstance(cursor, str) or len(cursor) > 4096:
            raise ContactCursorInvalid("Cette suite de demandes est indisponible.")
        try:
            value = signing.loads(cursor, salt=_CONTACT_CURSOR_SALT, max_age=7 * 86400)
            if not isinstance(value, dict) or any(value.get(k) != v for k, v in scope.items()):
                raise ValueError("contact scope")
            snapshot = datetime.fromisoformat(value["snapshot"])
            date = datetime.fromisoformat(value["date"])
            pk = UUID(value["contact"])
            if timezone.is_naive(snapshot) or timezone.is_naive(date) or date > snapshot:
                raise ValueError("contact order")
        except (signing.BadSignature, ValueError, TypeError, KeyError, OverflowError) as exc:
            raise ContactCursorInvalid("Cette suite de demandes est indisponible.") from exc
        queryset = queryset.filter(Q(created_at__lt=date) | Q(created_at=date, pk__gt=pk))
    rows = list(queryset.filter(created_at__lte=snapshot)[:limit + 1])
    next_cursor = None
    if len(rows) > limit:
        rows = rows[:limit]
        last = rows[-1]
        next_cursor = signing.dumps({
            **scope, "snapshot": snapshot.isoformat(), "date": last.created_at.isoformat(),
            "contact": str(last.pk),
        }, salt=_CONTACT_CURSOR_SALT)
    if direction == "received" and rows:
        # The owner command permits a decline even after a block but cannot
        # open a direct dialogue without the current contact authorization.
        from social.models import ActionNetworkBlock
        counterparts = {row.sender_id for row in rows}
        blocks = ActionNetworkBlock.objects.filter(
            Q(blocker_profile=actor, blocked_profile_id__in=counterparts)
            | Q(blocked_profile=actor, blocker_profile_id__in=counterparts)
        ).values_list("blocker_profile_id", "blocked_profile_id")
        unavailable = {blocked if blocker == actor.pk else blocker for blocker, blocked in blocks}
        for row in rows:
            row.can_accept = row.sender_id not in unavailable
    return {"rows": rows, "next_cursor": next_cursor}


def pending_intents_for_contact(*, actor, target):
    """Only already pending intents, not a new authorization decision."""
    if target is None:
        return []
    intents = set(_pending_contacts(actor=actor, direction="sent").filter(
        recipient=target,
    ).values_list("intent", flat=True))
    return [(value, label) for value, label in ContactIntent.choices if value in intents]


@transaction.atomic
def decide_contact_start(*, actor, contact, decision):
    if decision not in {"accept", "decline"}:
        raise ValidationError("Choisissez Accepter ou Refuser.")
    if not actor.is_active:
        raise PermissionDenied("Ce contact n’est plus disponible.")
    result = respond_to_contact_request(
        actor=actor, contact_request=contact, accept=decision == "accept",
    )
    receipt = {"kind": "contact_request", "id": str(result.pk), "status": result.status}
    if decision == "accept" and result.status == ContactRequestStatus.ACCEPTED:
        conversation = ensure_direct_conversation(actor=actor, target=result.sender)
        receipt["conversation_id"] = str(conversation.pk)
    return receipt
