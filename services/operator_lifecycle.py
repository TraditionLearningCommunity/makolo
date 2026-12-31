"""Explicit owner handoff for already authorized operator case lifecycle."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from authorization.constants import PermissionCode
from authorization.selectors import has_direct_activity_permission
from journeys.models import JourneyStatus, RequestPurpose, RequestStatus
from journeys.service_authorization import CASE_SCOPE_VIEW_ALL, CASE_SCOPE_VIEW_ASSIGNED, service_case_scope
from journeys.services import approve_request, reject_request

from .models import IntakePolicy
from .services import confirm_service_journey, start_service_journey, fulfill_service_journey


def _direct(actor, journey, permission):
    return has_direct_activity_permission(actor, journey.activity, permission)


def _case_manager(actor, journey):
    return (
        service_case_scope(actor, journey) in {CASE_SCOPE_VIEW_ALL, CASE_SCOPE_VIEW_ASSIGNED}
        and _direct(actor, journey, PermissionCode.ACTIVITY_SERVICES_CASES_MANAGE)
    )


def pending_intake_reviews(journey):
    return journey.requests.filter(
        purpose=RequestPurpose.APPROVAL, status=RequestStatus.PENDING,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())).order_by("submitted_at", "pk")


def lifecycle_availability(actor, journey):
    service = getattr(journey.activity, "service_details", None)
    manager = service is not None and _case_manager(actor, journey)
    review_required = service is not None and service.intake_policy == IntakePolicy.REVIEW_REQUIRED
    return {
        "can_decide_intake": manager and review_required
        and journey.status == JourneyStatus.PENDING_APPROVAL
        and _direct(actor, journey, PermissionCode.ACTIVITY_REQUESTS_DECIDE),
        "can_confirm_service": manager and review_required and journey.status == JourneyStatus.APPROVED,
        "can_start_service": manager and journey.status == JourneyStatus.CONFIRMED
        and _direct(actor, journey, PermissionCode.ACTIVITY_SERVICES_STEPS_MANAGE),
        "can_fulfill_service": manager and journey.status == JourneyStatus.IN_PROGRESS,
    }


def execute_lifecycle_action(*, actor, journey, action, request_id=None, comment=""):
    if not _case_manager(actor, journey):
        raise PermissionDenied("Cette action exige un mandat Services actif.")
    permitted = lifecycle_availability(actor, journey)
    if action in {"approve", "reject"}:
        if len(comment) > 2000:
            raise ValidationError("Le commentaire de décision est limité à 2000 caractères.")
        if not permitted["can_decide_intake"]:
            raise ValidationError("La demande ne peut pas être décidée dans cet état ou cette portée.")
        if not request_id:
            raise ValidationError("Une demande d'Intake précise est requise.")
        try:
            request = get_object_or_404(pending_intake_reviews(journey), pk=request_id)
        except (ValueError, ValidationError) as exc:
            raise ValidationError("Identifiant de demande invalide.") from exc
        command = approve_request if action == "approve" else reject_request
        return command(request=request, actor=actor, comment=comment)
    if request_id:
        raise ValidationError("Cette action ne cible pas une demande d'Intake.")
    commands = {
        "confirm": ("can_confirm_service", confirm_service_journey),
        "start": ("can_start_service", start_service_journey),
        "fulfill": ("can_fulfill_service", fulfill_service_journey),
    }
    if action not in commands:
        raise ValidationError("Action Services inconnue.")
    gate, command = commands[action]
    if not permitted[gate]:
        raise ValidationError("Cette transition n'est pas disponible dans cet état ou cette portée.")
    return command(journey=journey, actor=actor)
