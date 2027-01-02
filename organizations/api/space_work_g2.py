"""MT4: owner-filtered Education and Services relationships for Métier.

A Programme/Prestation is an Activity. A Session is an Occurrence. A
registration or Services case is a Journey. No second source of truth.
Only entries already scoped to a selected authorized Activity may reach here.
"""
from uuid import UUID

from django.urls import reverse
from urllib.parse import urlencode

from journeys.models import (
    Journey, JourneyRequest, JourneyStatus, RequestStatus, WorkflowKind,
)
from journeys.service_authorization import (
    CASE_SCOPE_VIEW_ALL, CASE_SCOPE_VIEW_ASSIGNED, service_case_scope,
)
from services.selectors import service_journeys_visible_to

RELATED_LIMIT = 12
_OPERATOR_SCOPES = {CASE_SCOPE_VIEW_ALL, CASE_SCOPE_VIEW_ASSIGNED}


def journey_work_preview(journey):
    """PII-free reading facts; neither additional authority nor a transition.

    A Journey's lifecycle is not a Request, payment or Occurrence status.
    Keep unknown timestamps unknown, rather than using created_at/updated_at.
    """
    # This preview is reused by all Space archetypes, not just G2. The
    # canonical Journey workflow determines what is being described.
    status = journey.get_status_display().lower()
    if journey.workflow == WorkflowKind.SERVICE:
        work_label = "Dossier de prestation"
        state_label = f"Démarche de prestation : {status}"
    elif journey.workflow == WorkflowKind.REGISTRATION:
        work_label = WorkflowKind.REGISTRATION.label
        state_label = f"{work_label} : {status}"
    elif journey.workflow in WorkflowKind.values:
        work_label = journey.get_workflow_display()
        state_label = f"{work_label} : démarche {status}"
    else:
        work_label = "Démarche"
        state_label = f"{work_label} : {status}"
    milestone_by_state = {
        JourneyStatus.SUBMITTED: ("submitted_at", "Soumise le"),
        JourneyStatus.PENDING_APPROVAL: ("submitted_at", "Soumise le"),
        JourneyStatus.APPROVED: ("submitted_at", "Soumise le"),
        JourneyStatus.PENDING_PAYMENT: ("submitted_at", "Soumise le"),
        JourneyStatus.CONFIRMED: ("confirmed_at", "Confirmée le"),
        JourneyStatus.IN_PROGRESS: ("started_at", "Commencée le"),
        JourneyStatus.FULFILLED: ("fulfilled_at", "Réalisée le"),
        JourneyStatus.CANCELLED: ("cancelled_at", "Annulée le"),
    }
    milestone = None
    field_label = milestone_by_state.get(journey.status)
    if field_label is not None:
        field, label = field_label
        instant = getattr(journey, field)
        if instant is not None:
            milestone = {"field": field, "label": label, "at": instant}
    return {
        "work_label": work_label,
        "owner_state_label": state_label,
        "journey_milestone": milestone,
    }


def related_g2_work(*, profile, space, activity_id, responsibility, offset,
                    education_ids, service_ids):
    """Bounded, PII-free owner relationships after Work's Activity selection."""
    try:
        owner_id = UUID(str(activity_id))
    except (ValueError, TypeError, AttributeError):
        return None
    if space.archetype == "education":
        if owner_id not in education_ids:
            return {"items": [], "offset": offset, "limit": RELATED_LIMIT,
                    "has_more": False, "coverage_state": "partial"}
        rows = list(
            Journey.objects.filter(
                activity_id=owner_id, workflow=WorkflowKind.REGISTRATION,
            ).order_by("-created_at", "pk")[offset:offset + RELATED_LIMIT + 1]
        )
        request_by_journey = {}
        if rows:
            ids = [row.pk for row in rows[:RELATED_LIMIT]]
            for req in JourneyRequest.objects.filter(
                journey_id__in=ids, status=RequestStatus.PENDING,
            ).order_by("-created_at", "pk").values("journey_id", "pk"):
                request_by_journey.setdefault(req["journey_id"], req["pk"])
        items = []
        for journey in rows[:RELATED_LIMIT]:
            request_id = request_by_journey.get(journey.pk)
            items.append({
                "source": {"kind": "journey", "id": str(journey.pk)},
                "title": "Inscription",
                "state": journey.status,
                **journey_work_preview(journey),
                "request_owner": (
                    {"kind": "journey_request", "id": str(request_id)}
                    if request_id else None
                ),
            })
    elif space.archetype == "service_provider":
        if owner_id not in service_ids:
            return {"items": [], "offset": offset, "limit": RELATED_LIMIT,
                    "has_more": False, "coverage_state": "partial"}
        # This selector already applies active case assignments and the
        # CASES_VIEW_ALL scope; never use a generic Journey queryset.
        base = service_journeys_visible_to(profile).filter(
            activity_id=owner_id
        ).exclude(beneficiary=profile)
        # An activity's case can be visible to a delegated operator only; the
        # scope must still be checked for each selected case.
        rows = list(
            base.select_related("activity", "service_context")
            .order_by("-created_at", "pk")[offset:offset + RELATED_LIMIT + 1]
        )
        items = []
        for journey in rows[:RELATED_LIMIT]:
            if service_case_scope(profile, journey) not in _OPERATOR_SCOPES:
                continue
            items.append({
                "source": {"kind": "journey", "id": str(journey.pk)},
                "title": "Dossier de prestation",
                "state": journey.status,
                **journey_work_preview(journey),
                "has_service_context": hasattr(journey, "service_context"),
            })
    else:
        return None
    return {
        "items": items,
        "offset": offset,
        "limit": RELATED_LIMIT,
        "has_more": len(rows) > RELATED_LIMIT,
        "coverage_state": (
            "partial" if offset or len(rows) > RELATED_LIMIT
            else "established"
        ),
    }


def service_case_native_handoff(*, space, journey, responsibility):
    """No mutation implied: owner GET/POST re-checks scope on each call."""
    return (
        reverse(
            "organizations_api:workspace-service-case",
            kwargs={"slug": space.slug, "journey_id": journey.pk},
        ) + "?" + urlencode({"responsibility": responsibility})
    )
