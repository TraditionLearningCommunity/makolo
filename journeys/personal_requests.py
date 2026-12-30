"""Owner scope for existing generic personal registration/reservation requests."""
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode
from authorization.selectors import activity_ids_with_direct_permission

from .models import JourneyRequest, JourneyStatus, RequestStatus, WorkflowKind


def personal_received_requests(profile):
    if not getattr(profile, "is_authenticated", False):
        return JourneyRequest.objects.none()
    allowed = activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_REQUESTS_VIEW)
    # First slice deliberately excludes other vertical/workflow owners and
    # Commerce/payment-linked Journeys rather than bypass their rules.
    return JourneyRequest.objects.filter(
        journey__activity_id__in=allowed,
        journey__activity__space__isnull=True,
        journey__activity__owner_profile__isnull=False,
        journey__activity__event_vertical__isnull=True,
        journey__activity__transport_service__isnull=True,
        journey__activity__service_details__isnull=True,
        journey__activity__funding_details__isnull=True,
        journey__activity__obtention_details__isnull=True,
        journey__workflow__in=[WorkflowKind.REGISTRATION, WorkflowKind.RESERVATION],
        journey__beneficiary__isnull=False,
        journey__beneficiary_space__isnull=True,
        journey__external_beneficiary__isnull=True,
        journey__commerce_orders__isnull=True,
        journey__ticket_order__isnull=True,
        journey__payment_obligations__isnull=True,
    ).select_related("journey__activity", "requester", "journey__beneficiary").order_by("-submitted_at", "id")


def personal_request_decide_ids(profile):
    return set(activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_REQUESTS_DECIDE))


def request_decision_pending(request, *, observed_at=None):
    observed_at = observed_at or timezone.now()
    return (
        request.status == RequestStatus.PENDING
        and request.journey.status in {JourneyStatus.SUBMITTED, JourneyStatus.PENDING_APPROVAL}
        and (request.expires_at is None or request.expires_at > observed_at)
    )


def personal_request_item(owner, *, decide_ids, observed_at=None):
    activity = owner.journey.activity
    decide = activity.pk in decide_ids and request_decision_pending(owner, observed_at=observed_at)
    return {
        "id": str(owner.pk),
        "status": owner.status,
        "status_label": owner.get_status_display(),
        "purpose": owner.purpose,
        "purpose_label": owner.get_purpose_display(),
        "message": owner.message.strip() or None,
        "submitted_at": owner.submitted_at.isoformat(),
        "expires_at": owner.expires_at.isoformat() if owner.expires_at else None,
        "activity": {"id": str(activity.pk), "title": activity.title},
        "requester_name": owner.requester.get_full_name().strip() or owner.requester.username,
        "beneficiary_name": owner.journey.beneficiary.get_full_name().strip() or owner.journey.beneficiary.username,
        "journey": {"id": str(owner.journey_id), "state": owner.journey.status},
        "capabilities": {"decide": decide},
        "links": {
            "detail": reverse("activities_api:personal-received-request", kwargs={"pk": owner.pk}),
            "web": reverse("journeys:personal-request-detail", kwargs={"pk": owner.pk}),
        },
    }
