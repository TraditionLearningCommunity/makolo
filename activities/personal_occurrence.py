"""Owner-backed preparation of concrete dates for personal generic drafts."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.urls import reverse

from authorization.constants import PermissionCode
from authorization.services import can
from presentations.product_language import vertical_for
from .models import Activity, ActivityStatus, Occurrence, OccurrenceStatus
from .services import cancel_occurrence, create_occurrence, reschedule_occurrence


def can_prepare_personal_occurrences(actor, activity):
    return (
        activity.is_personal and activity.status == ActivityStatus.DRAFT
        and can(actor, PermissionCode.ACTIVITY_MANAGE, activity=activity,
                include_platform=False, include_superuser=False)
        and vertical_for(activity) == "generic"
    )


@transaction.atomic
def prepare_personal_occurrence(*, actor, activity_id, action, occurrence_id=None, **timing):
    # This is deliberately not the Event, transport or other vertical editor.
    activity = Activity.objects.select_for_update().filter(pk=activity_id).first()
    if activity is None or not can_prepare_personal_occurrences(actor, activity):
        raise PermissionDenied("Préparation de cette date non autorisée.")
    if action not in {"create", "reschedule", "cancel"}:
        raise ValidationError("Action non prise en charge.")
    if action == "create":
        return create_occurrence(activity=activity, status=OccurrenceStatus.DRAFT, **timing)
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


def personal_occurrence_draft_item(occurrence):
    return {
        "id": str(occurrence.pk),
        "activity_id": str(occurrence.activity_id),
        "state": occurrence.status,
        "state_label": occurrence.get_status_display(),
        "timing_kind": occurrence.timing_kind,
        "start_date": occurrence.start_date.isoformat() if occurrence.start_date else None,
        "start_time": occurrence.start_time.isoformat() if occurrence.start_time else None,
        "end_date": occurrence.end_date.isoformat() if occurrence.end_date else None,
        "end_time": occurrence.end_time.isoformat() if occurrence.end_time else None,
        "timezone": occurrence.timezone,
        "links": {
            "detail": reverse("occurrences_api:detail", kwargs={"pk": occurrence.pk}),
            "draft": reverse("activities_api:personal-occurrence-draft", kwargs={"activity_id": occurrence.activity_id, "pk": occurrence.pk}) if occurrence.status == OccurrenceStatus.DRAFT else None,
            "cancel": reverse("activities_api:personal-occurrence-cancel", kwargs={"activity_id": occurrence.activity_id, "pk": occurrence.pk}) if occurrence.status == OccurrenceStatus.DRAFT else None,
        },
    }
