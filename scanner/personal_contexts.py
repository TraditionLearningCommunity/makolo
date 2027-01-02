"""Find dates to control, without widening the Activity-view catalogue."""
from django.urls import reverse
from django.utils import timezone

from activities.models import Occurrence, OccurrenceStatus
from authorization.constants import PermissionCode
from authorization.selectors import activity_ids_with_direct_permission
from scanner.space_context import build_scanner_context


def personal_scanner_occurrences(profile):
    """Scheduled personally-operated dates with direct scanner authority.

    ScannerAssignment is responsibility context only, not a permission.
    Space and platform-wide contexts belong to their existing surfaces.
    """
    if not getattr(profile, "is_authenticated", False):
        return Occurrence.objects.none()
    ids = activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_ACCESS_SCAN)
    return (
        Occurrence.objects.filter(
            activity_id__in=ids,
            activity__space__isnull=True,
            activity__owner_profile__isnull=False,
            status=OccurrenceStatus.SCHEDULED,
        )
        .select_related("activity", "activity__space")
        .order_by("start_date", "start_time", "id")
    )


def personal_scanner_occurrence_item(profile, occurrence):
    """Use only the owner's allowed Scanner context; never transfer a right."""
    context = build_scanner_context(occurrence=occurrence, actor=profile, observed_at=timezone.now())
    if not context or "scan" not in context["capabilities"]:
        return None
    return {
        "identity": context["identity"],
        "activity": context["activity"],
        "occurrence": context["occurrence"],
        "timing": {
            "start_date": occurrence.start_date.isoformat() if occurrence.start_date else None,
            "start_time": occurrence.start_time.isoformat() if occurrence.start_time else None,
            "timing_kind": occurrence.timing_kind,
            "timezone": occurrence.timezone,
        },
        "assignment": context["control"]["assignment"],
        "capabilities": ["open_scanner"],
        "links": {
            "context": f"/api/v1/scanner/occurrences/{occurrence.pk}/context/",
            "web_scanner": reverse("core:participant-occurrence-scanner", kwargs={"pk": occurrence.pk}),
        },
    }


def personal_scanner_occurrence_items(profile, rows):
    items = (personal_scanner_occurrence_item(profile, row) for row in rows)
    return [item for item in items if item is not None]
