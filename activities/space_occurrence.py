"""Canonical Activity owner: scoped draft dates, not a vertical editor."""
from uuid import UUID, uuid5
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from authorization.constants import PermissionCode
from authorization.services import can
from presentations.product_language import vertical_for
from organizations.services import space_is_operational
from .models import Activity, ActivityStatus, OccurrenceStatus
from .occurrence_preparation import prepare_occurrence_draft

SUPPORTED_ARCHETYPES = {"generic", "community", "creative", "media"}
_NAMESPACE = UUID("e05be085-673d-4bc9-817e-b62475ab5d47")


def can_prepare_space_occurrences(actor, activity, space):
    return (
        activity.space_id == space.pk and activity.status == ActivityStatus.DRAFT
        and space.archetype in SUPPORTED_ARCHETYPES and space_is_operational(space)
        and can(actor, PermissionCode.ACTIVITY_MANAGE, activity=activity,
                include_platform=False, include_superuser=False)
        and vertical_for(activity) == "generic"
    )


@transaction.atomic
def prepare_space_occurrence(*, actor, space, activity_id, action,
                             occurrence_id=None, creation_ref=None, **timing):
    activity = Activity.objects.select_for_update().filter(pk=activity_id, space=space).first()
    if activity is None or not can_prepare_space_occurrences(actor, activity, space):
        raise PermissionDenied("Préparation de cette date non autorisée.")
    from organizations.services import require_space_operational
    require_space_operational(space)
    creation_id = None
    if action == "create":
        try:
            ref = UUID(str(creation_ref))
        except (ValueError, TypeError):
            raise ValidationError("Référence de création obligatoire.")
        creation_id = uuid5(_NAMESPACE, f"{actor.pk}:{space.pk}:{activity.pk}:{ref}")
    return prepare_occurrence_draft(activity=activity, action=action,
                                   occurrence_id=occurrence_id, creation_id=creation_id, **timing)


def space_occurrence_draft_item(occurrence):
    return {
        "id": str(occurrence.pk), "activity_id": str(occurrence.activity_id),
        "state": occurrence.status, "state_label": occurrence.get_status_display(),
        "timing_kind": occurrence.timing_kind,
        "start_date": occurrence.start_date.isoformat() if occurrence.start_date else None,
        "start_time": occurrence.start_time.isoformat() if occurrence.start_time else None,
        "end_date": occurrence.end_date.isoformat() if occurrence.end_date else None,
        "end_time": occurrence.end_time.isoformat() if occurrence.end_time else None,
        "timezone": occurrence.timezone,
        "editable": occurrence.status == OccurrenceStatus.DRAFT,
    }
