from __future__ import annotations

from urllib.parse import urlencode

from django.db.models import Q
from django.urls import reverse

from core.participant_activity_context import participant_state_context_for_activities
from presentations.participant_state import resolve_participant_activity_state
from presentations.product_language import vocabulary_for
from groups.selectors import (
    eligible_activity_ids_for_profile,
    filter_queryset_by_activity_group_eligibility,
)
from opportunities.models import OpportunityZoneRole
from opportunities.selectors import open_opportunities, upcoming_opportunities
from services.models import OpportunityPolicy
from services.views import public_services

from .candidate_capabilities import family_can_satisfy_filters, requested_filter_keys
from .candidate_identity import opportunity_candidate_key, service_activity_candidate_key
from .representation import resolve_activity_representation, resolve_opportunity_representation


# Match the bounded Occurrence search envelope. Common Discovery pagination now
# owns page sizing, so a page-sized family cap would truncate logical results
# before composition and make page 2 inconsistent.
DISCOVERY_FAMILY_CANDIDATE_LIMIT = 500
OPPORTUNITY_CONTEXT_LIMIT = 2  # distinguish an exact unique match from ambiguity


def _opportunity_text_filter(text):
    return (
        Q(current_revision__title__icontains=text)
        | Q(current_revision__summary__icontains=text)
        | Q(current_revision__issuer_name__icontains=text)
        | Q(current_revision__application_instructions__icontains=text)
    )


def _matching_opportunities(text):
    """Only immediately actionable Opportunities may contextualize Service intake."""
    if not text:
        return []
    return list(open_opportunities().filter(_opportunity_text_filter(text))[:OPPORTUNITY_CONTEXT_LIMIT])


def _opportunity_discovery_row(opportunity, *, temporal_state):
    key = opportunity_candidate_key(opportunity)
    revision = opportunity.current_revision
    state_label = "Ouverte" if temporal_state == "open" else "À venir"
    return {
        "candidate_family": key.family,
        "candidate_key": str(key),
        "opportunity_id": str(opportunity.pk),
        "revision_id": str(revision.pk),
        "temporal_state": temporal_state,
        "opens_at": revision.opens_at.isoformat() if revision.opens_at else None,
        "deadline_at": revision.deadline_at.isoformat() if revision.deadline_at else None,
        "title": revision.title,
        "summary": revision.summary,
        "issuer_name": revision.issuer_name,
        "kind_label": opportunity.get_kind_display(),
        "url": reverse("opportunities:detail", kwargs={"pk": opportunity.pk}),
        "cta_label": "Voir l’opportunité",
        "state_label": state_label,
        "representation": resolve_opportunity_representation(state_label=state_label),
    }


def public_opportunity_discovery_item(opportunity_id, *, now=None):
    opportunity = open_opportunities(at=now).filter(pk=opportunity_id).first()
    if opportunity is not None:
        return _opportunity_discovery_row(opportunity, temporal_state="open")
    opportunity = upcoming_opportunities(at=now).filter(pk=opportunity_id).first()
    if opportunity is not None:
        return _opportunity_discovery_row(opportunity, temporal_state="upcoming")
    return None


def public_opportunity_discovery_items(
    params,
    *,
    requested_params=None,
    constraints=(),
    now=None,
):
    """Project Opportunity directly without fabricating Activity or Occurrence.

    Opportunity is the durable candidate identity; ``revision_id`` records the
    published facts observed for this projection. Closed Opportunities are not
    promoted as viable candidates. Upcoming Opportunities remain informative
    and never imply that an application can start now.
    """

    if (params.get("vertical") or "").strip():
        return []
    text = (params.get("q") or "").strip()
    requested = requested_filter_keys(
        requested_params=params if requested_params is None else requested_params,
        constraints=constraints,
    )
    if not family_can_satisfy_filters("opportunity", requested):
        return []

    rows = []
    seen = set()
    query = _opportunity_text_filter(text) if text else Q()
    place = (params.get("place") or params.get("city") or "").strip()
    if place:
        # A location criterion refers only to explicitly published location
        # zones. An eligibility zone is not where an Opportunity takes place.
        query &= Q(
            current_revision__zones__role=OpportunityZoneRole.LOCATION,
            current_revision__zones__zone__is_active=True,
        ) & (
            Q(current_revision__zones__zone__name__iexact=place)
            | Q(current_revision__zones__zone__locality__iexact=place)
            | Q(current_revision__zones__zone__administrative_area__iexact=place)
        )
    sources = (
        ("open", open_opportunities(at=now).filter(query).distinct()),
        ("upcoming", upcoming_opportunities(at=now).filter(query).distinct()),
    )
    for temporal_state, queryset in sources:
        for opportunity in queryset[:DISCOVERY_FAMILY_CANDIDATE_LIMIT]:
            key = opportunity_candidate_key(opportunity)
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                _opportunity_discovery_row(
                    opportunity,
                    temporal_state=temporal_state,
                )
            )
            if len(rows) >= DISCOVERY_FAMILY_CANDIDATE_LIMIT:
                return rows
    return rows


def _service_discovery_row(
    service,
    *,
    profile=None,
    participant_context=None,
    contextual_opportunity=None,
):
    activity = service.activity
    key = service_activity_candidate_key(activity)
    start_url = reverse("services:start", kwargs={"pk": service.pk})
    if contextual_opportunity is not None:
        start_url = f"{start_url}?{urlencode({'opportunity': contextual_opportunity.pk})}"
    vocabulary = vocabulary_for(activity=activity)
    participant = resolve_participant_activity_state(
        profile=profile,
        activity=activity,
        occurrence=None,
        context=participant_context,
        acquisition_label=vocabulary.primary_action,
        acquisition_url=start_url,
        detail_url=start_url,
    )
    return {
        "candidate_family": key.family,
        "candidate_key": str(key),
        "activity_id": str(activity.pk),
        "service_id": str(service.pk),
        "vertical": "service",
        "vertical_label": vocabulary.activity_noun,
        "title": activity.title,
        "summary": activity.short_description or activity.description[:220],
        "space_name": activity.operator_display_name,
        "service_kind": service.get_service_kind_display(),
        "opportunity_title": (
            contextual_opportunity.current_revision.title
            if contextual_opportunity is not None
            else ""
        ),
        "participant": participant,
        "cta_label": participant.primary_action,
        "cta_url": participant.primary_url,
        "url": start_url,
        "representation": resolve_activity_representation(activity=activity),
    }



def _service_discovery_queryset():
    """Preserve owner admission; preload relationships read by vertical_for.

    The Service candidate is already admitted by public_services(). This is
    strictly a query optimization, never a replacement for owner/group gates.
    """
    return public_services().select_related(
        "activity__event_vertical",
        "activity__transport_service",
        "activity__funding_details",
        "activity__obtention_details",
    )


def public_service_discovery_item(activity_id, *, profile=None):
    # The owner owns public admission. Never reproduce a looser Service
    # status/visibility filter in Discovery (Space lifecycle and Profile
    # publication choices are checked by public_services).
    service = _service_discovery_queryset().filter(activity_id=activity_id).first()
    if service is None:
        return None
    if service.activity_id not in eligible_activity_ids_for_profile(
        profile,
        [service.activity_id],
    ):
        return None
    participant_context = participant_state_context_for_activities(
        profile,
        [service.activity],
    )
    return _service_discovery_row(
        service,
        profile=profile,
        participant_context=participant_context,
    )


def public_service_discovery_items(
    params,
    *,
    profile=None,
    requested_params=None,
    constraints=(),
):
    """Project public Service Activities into Discover without domain copies.

    Candidate capabilities are evaluated against constraints actually requested
    by the user/interpreter. Technical defaults in a later search mapping must
    not silently remove Service candidates.

    Opportunity remains contextual data for Service intake only when it is open
    now. The Opportunity itself keeps an independent Discovery identity.
    """

    vertical = (params.get("vertical") or "").strip().lower()
    if vertical not in {"", "service"}:
        return []

    requested = requested_filter_keys(
        requested_params=params if requested_params is None else requested_params,
        constraints=constraints,
    )
    if not family_can_satisfy_filters("service_activity", requested):
        return []

    text = (params.get("q") or "").strip()
    services = _service_discovery_queryset()
    opportunities = _matching_opportunities(text)
    opportunity = opportunities[0] if len(opportunities) == 1 else None

    if text:
        activity_match = (
            Q(activity__title__icontains=text)
            | Q(activity__short_description__icontains=text)
            | Q(activity__description__icontains=text)
            | Q(activity__space__name__icontains=text)
            | Q(activity__owner_profile__first_name__icontains=text)
            | Q(activity__owner_profile__last_name__icontains=text)
            | Q(activity__owner_profile__username__icontains=text)
        )
        if opportunity is None:
            services = services.filter(activity_match)
        else:
            services = services.filter(activity_match | ~Q(opportunity_policy=OpportunityPolicy.NONE))

    services = filter_queryset_by_activity_group_eligibility(
        services,
        profile,
    )
    service_rows = list(
        services.distinct()[:DISCOVERY_FAMILY_CANDIDATE_LIMIT]
    )
    participant_context = participant_state_context_for_activities(
        profile,
        [service.activity for service in service_rows],
    )

    rows = []
    seen = set()
    for service in service_rows:
        activity = service.activity
        key = service_activity_candidate_key(activity)
        if key in seen:
            continue
        seen.add(key)
        contextual_opportunity = (
            opportunity
            if opportunity is not None
            and service.opportunity_policy != OpportunityPolicy.NONE
            else None
        )
        rows.append(
            _service_discovery_row(
                service,
                profile=profile,
                participant_context=participant_context,
                contextual_opportunity=contextual_opportunity,
            )
        )
    return rows
