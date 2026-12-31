"""Personal context of the existing Services operator surfaces; no new authority."""
from django.db.models import Q

from authorization.constants import PermissionCode
from authorization.selectors import activity_ids_with_direct_permission
from journeys.collaboration_models import JourneyAssignmentStatus
from journeys.models import WorkflowKind, Journey

from .models import ServiceDetails


def personal_service_operator_scope(actor):
    configure = activity_ids_with_direct_permission(actor, PermissionCode.ACTIVITY_SERVICES_CONFIGURE)
    view_all = activity_ids_with_direct_permission(actor, PermissionCode.ACTIVITY_SERVICES_CASES_VIEW_ALL)
    view_assigned = activity_ids_with_direct_permission(actor, PermissionCode.ACTIVITY_SERVICES_CASES_VIEW_ASSIGNED)
    configurable = ServiceDetails.objects.filter(
        activity_id__in=configure, activity__space__isnull=True,
        activity__owner_profile__isnull=False,
    ).select_related("activity").order_by("activity__title", "pk")
    cases = Journey.objects.filter(
        workflow=WorkflowKind.SERVICE, activity__space__isnull=True,
        activity__owner_profile__isnull=False, service_context__isnull=False,
    ).exclude(beneficiary=actor).filter(
        Q(activity_id__in=view_all) | Q(
            activity_id__in=view_assigned, assignments__profile=actor,
            assignments__status=JourneyAssignmentStatus.ACTIVE,
        )
    ).distinct().order_by("-created_at", "id")
    return configurable, cases


def has_personal_service_operator_scope(actor):
    if not getattr(actor, "is_authenticated", False):
        return False
    configurable, cases = personal_service_operator_scope(actor)
    return configurable.exists() or cases.exists()
