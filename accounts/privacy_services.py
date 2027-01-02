from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone

from authorization.services import has_platform_authority
from operations.services import audit_action

from .models import PrivacyRequest, PrivacyRequestTopic


def require_privacy_operator(actor):
    if not actor.is_active or not has_platform_authority(actor):
        raise PermissionDenied("Autorité Platform requise.")


@transaction.atomic
def submit_privacy_request(*, submission_id, topic, contact_email, message, requester=None):
    if topic not in PrivacyRequestTopic.values:
        raise ValidationError("Objet de la demande invalide.")
    validate_email(contact_email)
    if len(contact_email) > 254 or len(message) > 2000:
        raise ValidationError("La demande dépasse la longueur autorisée.")
    defaults = {
        "topic": topic,
        "contact_email": contact_email.strip(),
        "message": message.strip(),
        "requester": requester,
    }
    row, created = PrivacyRequest.objects.get_or_create(pk=submission_id, defaults=defaults)
    if not created and (
        row.topic != topic
        or row.contact_email != defaults["contact_email"]
        or row.message != defaults["message"]
        or row.requester_id != getattr(requester, "pk", None)
    ):
        raise ValidationError("Ce formulaire a déjà été transmis. Ouvrez une nouvelle demande.")
    return row


@transaction.atomic
def close_privacy_request(*, actor, request_id, resolution, confirmed):
    require_privacy_operator(actor)
    if confirmed is not True:
        raise ValidationError("Confirmez la suite donnée et la réponse communiquée.")
    row = PrivacyRequest.objects.select_for_update().get(pk=request_id)
    require_privacy_operator(actor)
    if row.closed_at is not None:
        raise ValidationError("Cette demande est déjà close.")
    resolution = resolution.strip()
    if not 5 <= len(resolution) <= 2000:
        raise ValidationError("Indiquez la suite donnée à la demande.")
    row.closed_at = timezone.now()
    row.closed_by = actor
    row.resolution = resolution
    row.save(update_fields=["closed_at", "closed_by", "resolution"])
    audit_action(
        actor=actor, action="accounts.privacy_request.closed",
        target_type="accounts.PrivacyRequest", target_id=row.pk,
        summary="Demande relative aux données close.",
        before={"closed": False}, after={"closed": True},
    )
    return row
