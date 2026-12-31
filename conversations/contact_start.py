"""One owner-backed preparation and execution for Web and API contact starts."""
from django.contrib.auth import get_user_model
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


def pending_contact_requests(*, actor, limit=50):
    return ContactRequest.objects.filter(
        recipient=actor, status=ContactRequestStatus.PENDING, sender__is_active=True,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
             ).select_related("sender").order_by("-created_at", "id")[:limit]


def pending_sent_contact_requests(*, actor, limit=50):
    return ContactRequest.objects.filter(
        sender=actor, status=ContactRequestStatus.PENDING, recipient__is_active=True,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
             ).select_related("recipient").order_by("-created_at", "id")[:limit]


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
