"""Retry-safe explicit personal draft creation; Activity remains the owner."""
from uuid import UUID, uuid5

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction

from subscriptions.entitlements import resolve_entitlement

from .models import Activity, ActivityStatus, ActivityVisibility
from .personal_publication import can_manage_personal_generic_activity
from .services import create_activity


_CREATION_NAMESPACE = UUID("79e10b3d-dd77-46a1-a711-e73f238a1159")


class PersonalCreationConflict(ValidationError):
    def __init__(self):
        super().__init__("Cette référence ne permet pas une nouvelle création. Retrouvez vos activités avant de continuer.")


@transaction.atomic
def create_referenced_personal_draft(
    *, actor, creation_id, title, short_description="", description="",
    visibility=ActivityVisibility.PRIVATE,
):
    fields = {
        "title": title.strip(),
        "short_description": short_description,
        "description": description,
        "visibility": visibility,
    }
    # The reference names a command in this Profile's own namespace, not
    # an arbitrary existing Activity primary key. A real Profile row serializes
    # simultaneous confirmations in the same namespace.
    owner = get_user_model().objects.select_for_update().filter(pk=actor.pk, is_active=True).first()
    if owner is None:
        raise PermissionDenied("Création personnelle non autorisée.")
    activity_id = uuid5(_CREATION_NAMESPACE, f"{owner.pk}:{creation_id}")
    if not resolve_entitlement(owner, "activities.create").allowed:
        raise ValidationError("La création d'Activity n'est pas disponible pour ce sujet.")

    existing = Activity.objects.select_for_update().filter(
        pk=activity_id, owner_profile=owner, space__isnull=True,
    ).first()
    if existing is not None:
        if (
            existing.created_by_id != owner.pk
            or existing.status != ActivityStatus.DRAFT
            or not can_manage_personal_generic_activity(owner, existing)
            or any(getattr(existing, key) != value for key, value in fields.items())
        ):
            raise PersonalCreationConflict()
        return existing, False

    # Unique PK enforces identity even in the exceptional case of a collision
    # with another domain or a concurrent writer. Never update that row, and
    # never return its identity or fields. Canonical create_activity runs in
    # its own savepoint and retains all eligibility, validation and role rules.
    try:
        activity = create_activity(
            created_by=owner, owner_profile=owner, activity_id=activity_id,
            status=ActivityStatus.DRAFT, **fields,
        )
    except (IntegrityError, ValidationError):
        if Activity.objects.filter(pk=activity_id).exists():
            raise PersonalCreationConflict()
        raise
    return activity, True
