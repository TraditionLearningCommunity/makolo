from django.db.models import F, Q, Window
from django.db.models.functions import RowNumber

from authorization.constants import PermissionCode
from authorization.services import activity_ids_with_permission

from .models import Journey, JourneyStatus


def journeys_for_profile(profile):
    if not getattr(profile, "is_authenticated", False):
        return Journey.objects.none()
    return (
        Journey.objects.filter(Q(beneficiary=profile) | Q(initiated_by=profile))
        .select_related("activity", "occurrence", "beneficiary", "initiated_by")
        .distinct()
    )


def journey_with_requests(journey_id):
    return (
        Journey.objects.select_related("activity", "occurrence", "beneficiary", "initiated_by")
        .prefetch_related("requests__requester", "requests__decided_by")
        .get(pk=journey_id)
    )


def journeys_for_activity_manager(profile, activity=None):
    queryset = Journey.objects.select_related("activity", "occurrence", "beneficiary", "initiated_by")
    if activity is not None:
        allowed = activity_ids_with_permission(profile, PermissionCode.ACTIVITY_REQUESTS_VIEW)
        if allowed is not None and activity.pk not in allowed:
            return queryset.none()
        return queryset.filter(activity=activity)
    allowed = activity_ids_with_permission(profile, PermissionCode.ACTIVITY_REQUESTS_VIEW)
    if allowed is None:
        return queryset
    return queryset.filter(activity_id__in=allowed)


def pending_approval_journeys(profile=None, activity=None):
    queryset = Journey.objects.filter(status=JourneyStatus.PENDING_APPROVAL).select_related(
        "activity", "occurrence", "beneficiary", "initiated_by"
    )
    if profile is not None:
        allowed = activity_ids_with_permission(profile, PermissionCode.ACTIVITY_REQUESTS_VIEW)
        if allowed is not None:
            queryset = queryset.filter(activity_id__in=allowed)
    if activity is not None:
        queryset = queryset.filter(activity=activity)
    return queryset


def journey_for_ticket_order(order):
    if not getattr(order, "journey_id", None):
        return None
    return (
        Journey.objects.select_related("activity", "occurrence", "beneficiary", "initiated_by")
        .prefetch_related("requests")
        .filter(pk=order.journey_id)
        .first()
    )


def now_artifact_previews_for_beneficiary(profile, journey_ids):
    """Now's existing three newest available, non-restricted artifacts per Journey.

    The beneficiary predicate and status/sensitivity rules apply before the
    window. Each file is still authorized by the owner service when requested.
    This is an overview selector, not an export or storage permission.
    """
    from .collaboration_models import (
        JourneyArtifact,
        JourneyArtifactSensitivity,
        JourneyArtifactStatus,
    )

    if not journey_ids or not getattr(profile, "is_authenticated", False):
        return JourneyArtifact.objects.none()
    return (
        JourneyArtifact.objects.filter(
            journey_id__in=journey_ids,
            journey__beneficiary=profile,
            status__in=[
                JourneyArtifactStatus.DRAFT,
                JourneyArtifactStatus.SUBMITTED,
                JourneyArtifactStatus.IN_REVIEW,
                JourneyArtifactStatus.ACCEPTED,
                JourneyArtifactStatus.REJECTED,
            ],
        )
        .exclude(sensitivity=JourneyArtifactSensitivity.RESTRICTED)
        .exclude(file="")
        .annotate(
            preview_row=Window(
                expression=RowNumber(),
                partition_by=[F("journey_id")],
                order_by=[F("uploaded_at").desc(), F("created_at").desc(), F("pk").asc()],
            )
        )
        .filter(preview_row__lte=3)
        .only("id", "journey_id", "file", "mime_type", "title")
        .order_by("journey_id", "-uploaded_at", "-created_at", "id")
    )
