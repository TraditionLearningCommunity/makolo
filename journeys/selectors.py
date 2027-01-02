from django.db.models import F, Q, Window
from django.db.models.functions import RowNumber

from authorization.constants import PermissionCode
from authorization.selectors import activity_ids_with_direct_permission
from authorization.services import activity_ids_with_permission

from .models import Journey, JourneyStatus, WorkflowKind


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


def generic_space_reservations_for_manager(profile, *, space, activity_ids):
    """PII-free Work selection boundary for encountered generic reservations.

    The caller's Space/lens allowlist is intersected with current, direct
    Activity Requests authority. No Platform, personal or vertical owner
    is made visible here, and no authority to decide is inferred.
    """
    if space.archetype not in {"generic", "community"}:
        return Journey.objects.none()
    allowed = set(activity_ids) & set(activity_ids_with_direct_permission(
        profile, PermissionCode.ACTIVITY_REQUESTS_VIEW,
    ))
    if not allowed:
        return Journey.objects.none()
    return Journey.objects.filter(
        activity__space=space,
        activity_id__in=allowed,
        activity__event_vertical__isnull=True,
        activity__transport_service__isnull=True,
        activity__service_details__isnull=True,
        activity__funding_details__isnull=True,
        activity__obtention_details__isnull=True,
        workflow=WorkflowKind.RESERVATION,
        beneficiary__isnull=False,
        beneficiary_space__isnull=True,
        external_beneficiary__isnull=True,
        service_context__isnull=True,
        obtention_context__isnull=True,
        commerce_orders__isnull=True,
        ticket_order__isnull=True,
        payment_obligations__isnull=True,
    ).filter(
        Q(status__in=[
            JourneyStatus.SUBMITTED, JourneyStatus.PENDING_APPROVAL,
            JourneyStatus.APPROVED, JourneyStatus.CONFIRMED,
            JourneyStatus.FULFILLED,
        ])
        | Q(
            status__in=[
                JourneyStatus.REJECTED, JourneyStatus.CANCELLED,
                JourneyStatus.EXPIRED,
            ],
            submitted_at__isnull=False,
        )
    ).exclude(
        steps__payment_obligations__isnull=False,
    ).distinct()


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
