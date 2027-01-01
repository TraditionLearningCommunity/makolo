"""Shared draft-date transitions; caller must lock and authorize the Activity."""
from django.core.exceptions import PermissionDenied, ValidationError
from .models import Occurrence, OccurrenceStatus
from .services import cancel_occurrence, create_occurrence, reschedule_occurrence


def prepare_occurrence_draft(*, activity, action, occurrence_id=None, creation_id=None, **timing):
    if action not in {"create", "reschedule", "cancel"}:
        raise ValidationError("Action non prise en charge.")
    if action == "create":
        if creation_id is not None:
            existing = Occurrence.objects.select_for_update().filter(pk=creation_id).first()
            if existing is not None:
                if existing.activity_id != activity.pk or existing.schedule_id is not None:
                    raise PermissionDenied("Date inaccessible.")
                # A creation replay after an intervening edit is not a new date.
                # Same timing (including normalized end date/time) is a read-only replay.
                probe = Occurrence(activity=activity, **timing)
                probe.clean()
                if any(getattr(existing, key) != getattr(probe, key) for key in timing):
                    raise ValidationError("Cette référence a déjà été utilisée. Retrouvez la date existante.")
                return existing
        return create_occurrence(activity=activity, status=OccurrenceStatus.DRAFT,
                                 occurrence_id=creation_id, **timing)
    occurrence = Occurrence.objects.select_for_update().filter(
        pk=occurrence_id, activity=activity, schedule__isnull=True,
    ).first()
    if occurrence is None:
        raise PermissionDenied("Date inaccessible.")
    if action == "cancel" and occurrence.status == OccurrenceStatus.CANCELLED:
        return occurrence
    if occurrence.status != OccurrenceStatus.DRAFT:
        raise ValidationError("Seule une date en brouillon peut être modifiée ici.")
    if action == "cancel":
        return cancel_occurrence(occurrence=occurrence)
    return reschedule_occurrence(occurrence=occurrence, **timing)
