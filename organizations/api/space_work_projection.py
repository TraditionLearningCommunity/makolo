from __future__ import annotations

from urllib.parse import urlencode

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Exists, OuterRef, Prefetch, Q
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity, ActivityStatus, Occurrence, OccurrenceStatus
from activities.selectors import primary_place_for_occurrence
from authorization.constants import PermissionCode
from authorization.models import AuthorityScope
from authorization.selectors import (
    activity_ids_with_direct_permission,
    current_mandates,
    has_direct_space_permission,
)
from commerce.models import CommerceOrder, CommerceOrderStatus, Offer, OfferStatus
from capacity.selectors import capacity_availability_many
from journeys.collaboration_models import JourneyBlocker, JourneyBlockerStatus
from journeys.models import (
    Journey, JourneyRequest, JourneyStatus, RequestStatus, WorkflowKind,
)
from journeys.selectors import generic_space_reservations_for_manager
from journeys.service_authorization import (
    CASE_SCOPE_VIEW_ALL,
    CASE_SCOPE_VIEW_ASSIGNED,
    service_case_scope,
)
from organizations.space_product import (
    operating_preset_for_space, visible_operational_footprint_for_space,
)
from organizations.space_work_composition import compose_space_work_business_world
from organizations.space_work_g2_creation import g2_creation_available
from organizations.api.space_work_g2 import (
    journey_work_preview, related_g2_work, service_case_native_handoff,
)
from organizations.api.space_work_g3 import g3_owner_depth
from organizations.space_work_media import attach_space_work_recognition_media
from organizations.space_work_presentation import (
    ordered_work_section_keys,
    work_presentation_for_space,
)
from requirements.contracts import RequirementAssessmentState
from services.models import ServiceRequirementAssessment
from services.selectors import service_journeys_visible_to
from subscriptions.entitlements import resolve_entitlement
from operations.occurrence_live import occurrence_live_available, occurrence_live_phase
from transport.models import TransportRoute, Vehicle


PREVIEW_LIMIT = 20
G1_RELATED_LIMIT = 12


def g1_occurrence_is_selectable(occurrence, *, now=None, today=None):
    """Keep Activity related links aligned with the Work owner selection.

    An elapsed but still scheduled Occurrence can remain related without
    inventing an active phase or returning a broken N2 link.
    """
    now = now or timezone.now()
    today = today or timezone.localdate()
    if occurrence.status in {
        OccurrenceStatus.DRAFT, OccurrenceStatus.COMPLETED,
        OccurrenceStatus.CANCELLED,
    }:
        return True
    if occurrence.status != OccurrenceStatus.SCHEDULED:
        return False
    return (
        occurrence.is_ongoing
        or (occurrence.start_at is not None and occurrence.start_at > now)
        or (
            occurrence.start_at is None and occurrence.start_date
            and occurrence.start_date > today
        )
    )


def _g1_activity_realizations(activity_id, *, offset, now, today):
    """Bounded, owner-attached relation; no other Activity or person is read."""
    rows = list(
        Occurrence.objects.filter(activity_id=activity_id)
        .select_related("activity")
        .order_by("start_date", "start_time", "pk")[offset:offset + G1_RELATED_LIMIT + 1]
    )
    return {
        "items": [
            {
                "source": {"kind": "occurrence", "id": str(occurrence.pk)},
                "title": occurrence.label or occurrence.activity.title,
                "state": occurrence.status,
                "timing": {
                    "start_date": occurrence.start_date,
                    "start_time": occurrence.start_time,
                    "timezone": occurrence.timezone,
                },
                "openable": g1_occurrence_is_selectable(
                    occurrence, now=now, today=today,
                ),
            }
            for occurrence in rows[:G1_RELATED_LIMIT]
        ],
        "has_more": len(rows) > G1_RELATED_LIMIT,
        "offset": offset,
        "limit": G1_RELATED_LIMIT,
        "coverage_state": (
            "partial" if offset or len(rows) > G1_RELATED_LIMIT
            else "established"
        ),
    }


def _space_has_activity_portfolio_access(profile, space):
    return (
        has_direct_space_permission(profile, space, PermissionCode.SPACE_ACTIVITIES_VIEW)
        or has_direct_space_permission(profile, space, PermissionCode.SPACE_ACTIVITIES_MANAGE)
    )


def _mandated_activity_ids(profile, space):
    """Only work-relevant authority may disclose Activity work details.

    Scanner, marketing or other narrow Activity Mandates are not a grant to
    read an Activity portfolio. Owner-specific read rights remain scoped to
    their actual Activity, and downstream selectors recheck sensitive rows.
    """
    work_permissions = (
        PermissionCode.ACTIVITY_VIEW,
        PermissionCode.ACTIVITY_MANAGE,
        PermissionCode.ACTIVITY_OPERATIONS_VIEW,
        PermissionCode.ACTIVITY_COMMERCE_VIEW,
        PermissionCode.ACTIVITY_REQUESTS_VIEW,
        PermissionCode.ACTIVITY_SERVICES_CASES_VIEW_ALL,
        PermissionCode.ACTIVITY_SERVICES_CASES_VIEW_ASSIGNED,
    )
    return set(
        current_mandates()
        .filter(
            profile=profile,
            scope_type=AuthorityScope.ACTIVITY,
            activity__space=space,
            role__role_permissions__permission__code__in=work_permissions,
            role__role_permissions__permission__is_active=True,
        )
        .exclude(activity_id=None)
        .values_list("activity_id", flat=True)
        .distinct()
    )


def _visible_activity_ids(profile, space):
    if _space_has_activity_portfolio_access(profile, space):
        return set(space.activities.values_list("pk", flat=True))
    return _mandated_activity_ids(profile, space)


def _activity_capability_sets(profile):
    return {
        "manage": set(activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_MANAGE)),
        "operations": set(activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_OPERATIONS_VIEW)),
        "commerce": set(activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_COMMERCE_VIEW)),
        "requests": set(activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_REQUESTS_VIEW)),
        "service_cases": set(
            activity_ids_with_direct_permission(
                profile, PermissionCode.ACTIVITY_SERVICES_CASES_VIEW_ALL
            )
        )
        | set(
            activity_ids_with_direct_permission(
                profile, PermissionCode.ACTIVITY_SERVICES_CASES_VIEW_ASSIGNED
            )
        ),
    }


def _capabilities_for_activity(activity_id, caps):
    result = ["view"]
    if activity_id in caps["manage"]:
        result.append("manage")
    if activity_id in caps["operations"]:
        result.append("open_operations")
    if activity_id in caps["commerce"]:
        result.append("open_commerce")
    if activity_id in caps["requests"]:
        result.append("open_requests")
    if activity_id in caps["service_cases"]:
        result.append("open_service_cases")
    return result


def _activity_section(status):
    if status == ActivityStatus.DRAFT:
        return "preparation"
    if status == ActivityStatus.PUBLISHED:
        return "activities"
    if status in {ActivityStatus.COMPLETED, ActivityStatus.CANCELLED, ActivityStatus.ARCHIVED}:
        return "completed"
    return None


def space_activity_work_inspection_sections(*, profile, space, activity_ids):
    """Bounded Work owner handoffs, not Analytics-derived authority."""
    candidates = set(activity_ids)
    if not candidates:
        return {}
    if not _space_has_activity_portfolio_access(profile, space):
        candidates &= _mandated_activity_ids(profile, space)
    return {
        str(pk): section
        for pk, status in Activity.objects.filter(space=space, pk__in=candidates)
        .values_list("pk", "status")
        if (section := _activity_section(status)) is not None
    }


def _activity_item(activity, caps):
    return {
        "key": f"activity:{activity.pk}",
        "source": {"kind": "activity", "id": str(activity.pk)},
        "kind": "activity",
        "title": activity.title,
        "summary": activity.short_description or None,
        "timing": {},
        "state": activity.status,
        "context": {},
        "links": {"detail": f"/api/v1/activities/{activity.pk}/"},
        "capabilities": _capabilities_for_activity(activity.pk, caps),
    }


def _occurrence_item(occurrence, caps):
    is_departure = hasattr(occurrence, "transport_departure")
    operation_visible = occurrence.activity_id in caps["operations"]
    # Match the Operations owner phase: pre-arrival is already actionable.
    current_day_of = operation_visible and occurrence_live_phase(occurrence) in {
        "arrival", "live",
    }
    place = primary_place_for_occurrence(occurrence)
    links = {
        "detail": f"/api/v1/occurrences/{occurrence.pk}/",
        "activity": f"/api/v1/activities/{occurrence.activity_id}/",
    }
    capabilities = _capabilities_for_activity(occurrence.activity_id, caps)
    if current_day_of:
        links.update(
            {
                "day_of": f"/api/v1/operations/occurrences/{occurrence.pk}/day-of/",
                **({"live": f"/api/v1/operations/occurrences/{occurrence.pk}/live/"}
                   if occurrence_live_available(occurrence) else {}),
            }
        )
        capabilities.append("open_day_of")
    return {
        "key": f"occurrence:{occurrence.pk}",
        "source": {"kind": "occurrence", "id": str(occurrence.pk)},
        "kind": "departure" if is_departure else "occurrence",
        "title": occurrence.label or occurrence.activity.title,
        "summary": occurrence.activity.short_description or None,
        "timing": {
            "kind": occurrence.timing_kind,
            "start_date": occurrence.start_date,
            "start_time": occurrence.start_time,
            "end_date": occurrence.end_date,
            "end_time": occurrence.end_time,
            "timezone": occurrence.timezone,
        },
        "state": occurrence.status,
        "context": {
            "owner_state_label": occurrence.get_status_display(),
            "place": {"id": str(place.pk), "name": place.name} if place else None,
            "activity": {
                "id": str(occurrence.activity_id),
                "title": occurrence.activity.title,
            }
        },
        "links": links,
        "capabilities": capabilities,
    }


def _source_selection_url(space_slug, kind, identity, *, responsibility="all"):
    """Owner-scoped read, never a capability or a navigation permission."""
    return (
        reverse("organizations_api:workspace-work", kwargs={"slug": space_slug})
        + "?" + urlencode({
            "kind": kind, "id": str(identity), "responsibility": responsibility,
        })
    )


def _attach_work_handoffs(*, sections, space_slug, responsibility, offset=0,
                          section_key=None):
    """Attach owner openings only after filtering by permission and scope.

    An entry can offer several N3 handoffs, never an inferred mutation. Every
    target rechecks its own current authorization on opening or execution.
    """
    work_url = reverse("organizations_api:workspace-work", kwargs={"slug": space_slug})
    for key, section in sections.items():
        if section["has_more"]:
            section["links"]["continuation"] = (
                work_url + "?" + urlencode({
                    "section": key,
                    "offset": offset + PREVIEW_LIMIT if section_key else PREVIEW_LIMIT,
                    "responsibility": responsibility,
                })
            )
        for item in section["items"]:
            source = item["source"]
            item["entry_identity"] = item["key"]
            item["owner_reference"] = dict(source)
            # Only the displayed owner identity is established. Related
            # owners and local snapshot freshness have independent contracts.
            item["knowledge_context"] = {
                "knowledge_state": "known",
                "provenance": [dict(source)],
                "coverage_state": section["coverage_state"],
            }
            links = item["links"]
            capabilities = set(item.get("capabilities") or ())
            handoffs = list(item.get("owner_handoffs") or ())
            if "view" in capabilities:
                selected = _source_selection_url(
                    space_slug, source["kind"], source["id"],
                    responsibility=responsibility,
                )
                links["selection"] = selected
                handoffs.insert(0, {
                    "intent": "inspect", "label": "Consulter",
                    "owner": dict(source), "channel": "space_work",
                    "url": selected,
                })
            if "open_service_case" in capabilities and links.get("detail"):
                handoffs.append({
                    "intent": "open_service_case", "label": "Ouvrir le dossier",
                    "owner": dict(source), "channel": "web",
                    "url": links["detail"],
                })
            if "open_day_of" in capabilities and links.get("day_of"):
                handoffs.append({
                    "intent": "open_day_of", "label": "Ouvrir Jour J",
                    "owner": dict(source), "channel": "api",
                    "url": links["day_of"],
                })
            item["owner_handoffs"] = handoffs


def _offer_item(offer, caps, *, space_slug):
    return {
        "key": f"offer:{offer.pk}",
        "source": {"kind": "offer", "id": str(offer.pk)},
        "kind": "offer",
        "title": offer.name,
        "summary": offer.description or None,
        "timing": {
            "available_from": offer.available_from,
            "available_until": offer.available_until,
        },
        "state": offer.status,
        "context": {
            "owner_state_label": offer.get_status_display(),
            "pricing": {
                "unit_price": str(offer.unit_price),
                "currency": offer.currency,
            },
            "activity": {
                "id": str(offer.activity_id),
                "title": offer.activity.title,
            }
        },
        "links": {
            "activity": f"/api/v1/activities/{offer.activity_id}/",
            "selection": _source_selection_url(space_slug, "offer", offer.pk),
        },
        "capabilities": _capabilities_for_activity(offer.activity_id, caps),
    }


def _journey_item(journey, caps, *, operator_case_url=None, space_slug=None):
    item = {
        "key": f"journey:{journey.pk}",
        "source": {"kind": "journey", "id": str(journey.pk)},
        "kind": "service_case" if journey.workflow == WorkflowKind.SERVICE else "journey",
        "title": journey.activity.title,
        "summary": None,
        "timing": {
            "expires_at": journey.expires_at,
            "started_at": journey.started_at,
            "fulfilled_at": journey.fulfilled_at,
        },
        "state": journey.status,
        "context": {
            "activity": {
                "id": str(journey.activity_id),
                "title": journey.activity.title,
            },
            "workflow": journey.workflow,
            **journey_work_preview(journey),
        },
        "links": {
            "activity": f"/api/v1/activities/{journey.activity_id}/",
            **({"detail": operator_case_url} if operator_case_url else {}),
            **({
                "selection": _source_selection_url(space_slug, "journey", journey.pk),
            } if space_slug else {}),
        },
        "capabilities": _capabilities_for_activity(journey.activity_id, caps)
        + (["open_service_case"] if operator_case_url else []),
    }
    # A continuity facet is present only because this owner is a real,
    # progressive journey.  It is not a transversal Business Entry state.
    item["continuity_facet"] = {
        "identity": f"journey:{journey.pk}",
        "blockers": [
            {"source": "journey_blocker", "id": str(blocker.pk)}
            for blocker in journey.work_active_blockers
        ],
        # Never imply an executable transition without a verified owner action.
        "next": [],
    }
    return item


def _order_item(order, caps, *, space_slug):
    return {
        "key": f"commerce_order:{order.pk}",
        "source": {"kind": "commerce_order", "id": str(order.pk)},
        "kind": "order",
        "title": order.reference,
        "summary": None,
        "timing": {
            "expires_at": order.expires_at,
            "confirmed_at": order.confirmed_at,
        },
        "state": order.status,
        "context": {
            "owner_state_label": order.get_status_display(),
            "activity": {
                "id": str(order.journey.activity_id),
                "title": order.journey.activity.title,
            }
        },
        "links": {
            "activity": f"/api/v1/activities/{order.journey.activity_id}/",
            "detail": reverse(
                "organizations_api:workspace-commerce-order-detail",
                kwargs={"slug": space_slug, "order_id": order.pk},
            ),
        },
        "capabilities": _capabilities_for_activity(order.journey.activity_id, caps),
    }


def _route_item(route, *, space_slug):
    return {
        "key": f"transport_route:{route.pk}",
        "source": {"kind": "transport_route", "id": str(route.pk)},
        "kind": "route",
        "title": route.name,
        "summary": None,
        "timing": {},
        "state": "active" if route.active else "inactive",
        "context": {
            "owner_state_label": (
                "Route active" if route.active else "Route inactive"
            ),
            "stops": [
                {"id": str(stop.place_id), "name": stop.place.name,
                 "position": stop.position, "boarding_allowed": stop.boarding_allowed,
                 "alighting_allowed": stop.alighting_allowed}
                for stop in route.stops.all()
            ],
        },
        "links": {"selection": _source_selection_url(space_slug, "transport_route", route.pk)},
        "capabilities": ["view"],
    }


def _vehicle_item(vehicle, *, space_slug):
    return {
        "key": f"vehicle:{vehicle.pk}",
        "source": {"kind": "vehicle", "id": str(vehicle.pk)},
        "kind": "vehicle",
        "title": vehicle.label,
        "summary": None,
        "timing": {},
        "state": "active" if vehicle.active else "inactive",
        "context": {
            "passenger_capacity": vehicle.passenger_capacity,
            "owner_state_label": (
                "Véhicule actif" if vehicle.active else "Véhicule inactif"
            ),
        },
        "links": {"selection": _source_selection_url(space_slug, "vehicle", vehicle.pk)},
        "capabilities": ["view"],
    }


def _empty_section(*, identity, role, representation, empty_message):
    return {
        "identity": identity,
        "representation": representation,
        "role": role,
        "coverage_state": "established",
        "items": [],
        "has_more": False,
        "links": {},
        "empty_message": empty_message,
    }


def _empty_sections(*, space, include_offers=False, include_transport=False, include_requests=False):
    grammar = work_presentation_for_space(space)
    roles = {
        "preparation": "continuity",
        "upcoming": "continuity",
        "active": "continuity",
        "blocked": "continuity",
        "completed": "history",
        "activities": "structure",
        "offers": "structure",
        "routes": "structure",
        "vehicles": "structure",
        "requests": "continuity",
    }
    fallback_labels = {
        "preparation": "À préparer",
        "upcoming": "À venir",
        "active": "En cours",
        "blocked": "Bloqués",
        "completed": "Terminés",
        "activities": operating_preset_for_space(space).primary_business_label,
        "offers": "Offres",
        "routes": "Routes",
        "vehicles": "Véhicules",
        "requests": "Demandes",
    }
    keys = ["preparation", "upcoming", "active", "blocked", "completed", "activities"]
    if include_requests:
        keys.append("requests")
    if include_offers:
        keys.append("offers")
    if include_transport:
        keys.extend(("routes", "vehicles"))

    sections = {}
    for key in ordered_work_section_keys(space, keys):
        label = grammar.label_for(key, fallback_labels[key])
        sections[key] = _empty_section(
            identity=key,
            role=roles[key],
            representation=label,
            empty_message=grammar.empty_message_for(key, label),
        )
    return sections


def _append(section, item):
    if not section.get("_enabled", True):
        return
    seen = section.get("_seen", 0)
    section["_seen"] = seen + 1
    if seen < section.get("_offset", 0):
        return
    if len(section["items"]) < PREVIEW_LIMIT:
        section["items"].append(item)
    else:
        section["has_more"] = True


def _activity_scope_from_responsibility(profile, space, responsibility_key):
    if not responsibility_key or responsibility_key == "all":
        return None
    prefix = "mandate:"
    if not responsibility_key.startswith(prefix):
        return set()
    mandate_id = responsibility_key[len(prefix) :]
    try:
        mandate = (
            current_mandates()
            .filter(profile=profile, pk=mandate_id)
            .filter(
                Q(scope_type=AuthorityScope.SPACE, space=space)
                | Q(scope_type=AuthorityScope.ACTIVITY, activity__space=space)
            )
            .first()
        )
    except (DjangoValidationError, ValueError):
        return set()
    if mandate is None:
        return set()
    if mandate.scope_type == AuthorityScope.ACTIVITY:
        return {mandate.activity_id}
    return None


def space_activity_work_scope_available(*, profile, space, responsibility_key=None):
    """Destination availability only; the Work owner still projects every row.

    Do not fetch an entire portfolio merely to offer a navigation action.
    A valid narrow Activity lens intersects the current Work-read scope.
    Direct portfolio readers may legitimately open an empty collection.
    """
    lens_ids = _activity_scope_from_responsibility(
        profile, space, responsibility_key,
    )
    if lens_ids == set():
        return False
    if _space_has_activity_portfolio_access(profile, space):
        return True
    allowed = _mandated_activity_ids(profile, space)
    return bool(allowed if lens_ids is None else allowed & lens_ids)


def _work_blockers():
    # Work only displays active blocker identities. Use a dedicated projection
    # attribute so the complete owner relation remains unchanged elsewhere.
    return Prefetch(
        "blockers",
        queryset=JourneyBlocker.objects.filter(
            status=JourneyBlockerStatus.ACTIVE,
        ).only("id", "journey_id"),
        to_attr="work_active_blockers",
    )


def _journey_section(journey):
    if journey.work_active_blockers:
        return "blocked"
    if journey.status in {
        JourneyStatus.DRAFT,
        JourneyStatus.SUBMITTED,
        JourneyStatus.PENDING_APPROVAL,
        JourneyStatus.PENDING_PAYMENT,
    }:
        return "preparation"
    if journey.status in {
        JourneyStatus.APPROVED,
        JourneyStatus.CONFIRMED,
        JourneyStatus.IN_PROGRESS,
    }:
        return "active"
    if journey.status in {
        JourneyStatus.FULFILLED,
        JourneyStatus.REJECTED,
        JourneyStatus.CANCELLED,
        JourneyStatus.EXPIRED,
    }:
        return "completed"
    return None


def _selected(queryset, kind, source_kind, source_id):
    """Restrict an owner read to one identity before applying preview limits."""
    if not source_kind and not source_id:
        return queryset
    if source_kind != kind or not source_id:
        return queryset.none()
    try:
        return queryset.filter(pk=source_id)
    except (ValueError, DjangoValidationError):
        return queryset.none()


def build_space_work_projection(
    *, profile, space, responsibility_key=None, source_kind=None, source_id=None,
    section_key=None, offset=0, related_offset=0,
    related_work_offset=0,
    g3_offset=0, g3_secondary_offset=0,
):
    visible_ids = _visible_activity_ids(profile, space)
    lens_ids = _activity_scope_from_responsibility(
        profile, space, responsibility_key
    )
    if lens_ids == set():
        return None
    if lens_ids is not None:
        visible_ids &= lens_ids

    preset = operating_preset_for_space(space)
    caps = _activity_capability_sets(profile)
    direct_portfolio = _space_has_activity_portfolio_access(profile, space)
    transport_visible = (
        direct_portfolio
        and lens_ids is None
        and "transport" in visible_operational_footprint_for_space(space, profile).signals
    )
    commerce_visible = bool(visible_ids & caps["commerce"])
    education_ids = visible_ids & caps["requests"]
    # Archetype changes presentation, never the availability of an authorized
    # domain. A mixed Space may handle registrations and service cases alike.
    education_visible = bool(education_ids)
    service_ids = visible_ids & caps["service_cases"]
    service_visible = bool(service_ids)
    sections = _empty_sections(
        space=space,
        include_offers=commerce_visible,
        include_transport=transport_visible,
        include_requests=education_visible or service_visible,
    )
    if section_key and section_key not in sections:
        return None
    for key, section in sections.items():
        section["_enabled"] = not section_key or key == section_key
        section["_offset"] = offset if section_key else 0
    now = timezone.now()
    today = timezone.localdate()

    activities = Activity.objects.filter(space=space, pk__in=visible_ids).order_by("title", "pk")
    activities = _selected(activities, "activity", source_kind, source_id)
    for activity in activities:
        target = _activity_section(activity.status)
        if target is not None:
            _append(sections[target], _activity_item(activity, caps))

    next_occurrence_by_activity = {}
    capacity_pools_for_preview = {}
    capacity_preview_rows = []
    occurrences = (
        Occurrence.objects.filter(activity__space=space, activity_id__in=visible_ids)
        .select_related(
            "activity", "transport_departure__vehicle",
            "transport_departure__passenger_capacity_pool",
            "activity__transport_service__route",
        )
        .prefetch_related("place_links__place")
        .order_by("start_date", "start_time", "pk")
    )
    occurrences = _selected(occurrences, "occurrence", source_kind, source_id)
    for occurrence in occurrences:
        if occurrence.status == OccurrenceStatus.DRAFT:
            target = "preparation"
        elif occurrence.status == OccurrenceStatus.COMPLETED:
            target = "completed"
        elif occurrence.status == OccurrenceStatus.CANCELLED:
            target = "completed"
        elif occurrence.status == OccurrenceStatus.SCHEDULED and occurrence.is_ongoing:
            target = "active"
        elif occurrence.status == OccurrenceStatus.SCHEDULED and (
            (occurrence.start_at is not None and occurrence.start_at > now)
            or (occurrence.start_at is None and occurrence.start_date and occurrence.start_date > today)
        ):
            target = "upcoming"
        else:
            continue
        if (
            space.archetype in {
                "generic", "community", "education", "service_provider",
                "creative", "media",
            }
            and target == "upcoming"
            and str(occurrence.activity_id) not in next_occurrence_by_activity
        ):
            # Source order is chronological. This is a real, permitted
            # Occurrence, not a synthetic Activity lifecycle or readiness.
            next_occurrence_by_activity[str(occurrence.activity_id)] = {
                "id": str(occurrence.pk),
                "label": occurrence.label or occurrence.activity.title,
                "start_date": occurrence.start_date,
                "start_time": occurrence.start_time,
                "timezone": occurrence.timezone,
            }
        item = _occurrence_item(occurrence, caps)
        if (
            hasattr(occurrence, "transport_departure")
            and occurrence.activity_id in caps["operations"]
        ):
            departure = occurrence.transport_departure
            route = occurrence.activity.transport_service.route
            item["context"]["transport"] = {
                "departure_id": str(departure.pk),
                "route": {"id": str(route.pk), "name": route.name},
                "vehicle": (
                    {"id": str(departure.vehicle_id), "label": departure.vehicle.label}
                    if departure.vehicle_id else None
                ),
            }
            if section_key is None or target == section_key:
                capacity_pools_for_preview[
                    departure.passenger_capacity_pool_id
                ] = departure.passenger_capacity_pool
                capacity_preview_rows.append(
                    (item, departure.passenger_capacity_pool_id)
                )
        _append(sections[target], item)

    commerce_activity_ids = visible_ids & caps["commerce"]
    offers = (
        Offer.objects.filter(activity_id__in=commerce_activity_ids)
        .select_related("activity", "capacity_pool")
        .order_by("activity_id", "name", "pk")
    )
    for offer in _selected(offers, "offer", source_kind, source_id):
        if offer.status == OfferStatus.DRAFT:
            target = "preparation"
        elif offer.status in {OfferStatus.ACTIVE, OfferStatus.INACTIVE}:
            target = "offers"
        elif offer.status == OfferStatus.ARCHIVED:
            target = "completed"
        else:
            continue
        item = _offer_item(offer, caps, space_slug=space.slug)
        if offer.capacity_pool_id:
            capacity_pools_for_preview[offer.capacity_pool_id] = offer.capacity_pool
            capacity_preview_rows.append((item, offer.capacity_pool_id))
        _append(sections[target], item)

    if has_direct_space_permission(profile, space, PermissionCode.ORDERS_VIEW):
        orders = (
            CommerceOrder.objects.filter(
                payee_space=space,
                journey__activity_id__in=visible_ids,
            )
            .select_related("journey__activity")
            .order_by("-created_at", "pk")
        )
        orders = _selected(orders, "commerce_order", source_kind, source_id)
        for order in orders:
            if order.status == CommerceOrderStatus.DRAFT:
                target = "preparation"
            elif order.status in {CommerceOrderStatus.PENDING, CommerceOrderStatus.CONFIRMED}:
                target = "active"
            elif order.status in {
                CommerceOrderStatus.CANCELLED,
                CommerceOrderStatus.EXPIRED,
                CommerceOrderStatus.REFUNDED,
            }:
                target = "completed"
            else:
                continue
            _append(sections[target], _order_item(order, caps, space_slug=space.slug))

    if education_ids:
        # The original registration selection remains unchanged. A standalone
        # generic reservation is a distinct Journey owner already covered by
        # Activity Requests authority, not a Commerce/Transport/Service row.
        reservations = generic_space_reservations_for_manager(
            profile, space=space, activity_ids=education_ids,
        )
        current_request = JourneyRequest.objects.filter(
            journey_id=OuterRef("pk"), status=RequestStatus.PENDING,
        ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        journeys = (
            Journey.objects.filter(activity_id__in=education_ids)
            .filter(
                Q(workflow=WorkflowKind.REGISTRATION)
                | Q(pk__in=reservations.order_by().values("pk"))
            )
            .annotate(work_has_current_request=Exists(current_request))
            .select_related("activity")
            .prefetch_related(_work_blockers())
            .order_by("-created_at", "pk")
        )
        for journey in _selected(journeys, "journey", source_kind, source_id):
            if (
                education_visible
                and journey.status in {
                    JourneyStatus.SUBMITTED,
                    JourneyStatus.PENDING_APPROVAL,
                }
                and (
                    journey.workflow == WorkflowKind.REGISTRATION
                    or journey.work_has_current_request
                )
            ):
                target = "requests"
            else:
                target = _journey_section(journey)
            if target:
                _append(sections[target], _journey_item(
                    journey, caps, space_slug=space.slug,
                ))

    # A Journey awaiting approval is not proof that a decision Request exists.
    # Link to the canonical JourneyRequest owner only when that exact owner is
    # currently present. The owner endpoint rechecks permission and expiry.
    request_rows = [
        item for section in sections.values() for item in section["items"]
        if (
            item["source"]["kind"] == "journey"
            and item["context"].get("workflow") in {
                WorkflowKind.REGISTRATION, WorkflowKind.RESERVATION,
            }
        )
    ]
    if request_rows:
        request_journey_ids = [row["source"]["id"] for row in request_rows]
        owner_requests = (
            JourneyRequest.objects.filter(
                journey_id__in=request_journey_ids,
                journey__activity_id__in=education_ids,
                status=RequestStatus.PENDING,
            ).filter(
                Q(journey__workflow=WorkflowKind.REGISTRATION)
                | (
                    Q(
                        journey__workflow=WorkflowKind.RESERVATION,
                        journey__status__in=[
                            JourneyStatus.SUBMITTED, JourneyStatus.PENDING_APPROVAL,
                        ],
                    )
                    & (Q(expires_at__isnull=True) | Q(expires_at__gt=now))
                )
            )
            .order_by("-created_at", "pk")
            .values("journey_id", "pk")
        )
        request_by_journey = {}
        for request in owner_requests:
            request_by_journey.setdefault(
                str(request["journey_id"]), request["pk"]
            )
        for row in request_rows:
            request_id = request_by_journey.get(row["source"]["id"])
            if request_id:
                row["links"]["request_detail"] = (
                    reverse(
                        "organizations_api:workspace-request-detail",
                        kwargs={"slug": space.slug, "request_id": request_id},
                    ) + "?" + urlencode({
                        "responsibility": responsibility_key or "all",
                    })
                )
                row["capabilities"].append("open_request")
                row.setdefault("owner_handoffs", []).append({
                    "intent": "open_request", "label": "Examiner la demande",
                    "owner": {"kind": "journey_request", "id": str(request_id)},
                    "channel": "api", "url": row["links"]["request_detail"],
                })

    if service_ids:
        journeys = (
            service_journeys_visible_to(profile)
            .filter(activity_id__in=service_ids)
            .select_related("activity", "service_context")
            .prefetch_related(_work_blockers())
        )
        for journey in _selected(journeys, "journey", source_kind, source_id):
            if (
                service_visible
                and journey.status in {
                    JourneyStatus.SUBMITTED,
                    JourneyStatus.PENDING_APPROVAL,
                }
            ):
                target = "requests"
            else:
                target = _journey_section(journey)
            if target:
                case_scope = service_case_scope(profile, journey)
                operator_case_url = (
                    reverse("services:operator-case", kwargs={"pk": journey.pk})
                    if (
                        case_scope in {CASE_SCOPE_VIEW_ALL, CASE_SCOPE_VIEW_ASSIGNED}
                        and hasattr(journey, "service_context")
                    )
                    else None
                )
                item = _journey_item(
                    journey, caps, operator_case_url=operator_case_url,
                    space_slug=space.slug,
                )
                if operator_case_url:
                    item["context"]["service_outcome"] = (
                        journey.service_context.current_outcome
                    )
                _append(sections[target], item)

    if transport_visible:
        routes = TransportRoute.objects.filter(space=space).prefetch_related("stops__place").order_by("name", "pk")
        for route in _selected(routes, "transport_route", source_kind, source_id):
            _append(sections["routes"], _route_item(route, space_slug=space.slug))
        vehicles = Vehicle.objects.filter(space=space).order_by("label", "pk")
        for vehicle in _selected(vehicles, "vehicle", source_kind, source_id):
            _append(sections["vehicles"], _vehicle_item(vehicle, space_slug=space.slug))

    # One owner-selector read for the displayed CapacityPool facts; never
    # infer actual vehicle occupancy or payment fulfilment from availability.
    displayed_keys = {
        item["key"] for section in sections.values()
        for item in section["items"]
    }
    if capacity_preview_rows:
        relevant = [
            (item, pool_id) for item, pool_id in capacity_preview_rows
            if item["key"] in displayed_keys
        ]
        if relevant:
            pool_ids = {pool_id for _item, pool_id in relevant}
            snapshots = capacity_availability_many(
                [capacity_pools_for_preview[pk] for pk in pool_ids], now=now
            )
            for item, pool_id in relevant:
                snapshot = snapshots[pool_id]
                item["context"]["capacity"] = {
                    "total": snapshot.total,
                    "available": snapshot.available,
                    "unlimited": snapshot.unlimited,
                    "sold_out": snapshot.sold_out,
                    "pool_active": capacity_pools_for_preview[pool_id].is_active,
                    "basis": "capacity_pool",
                }

    # Only authorized operator case previews receive owner assessment counts.
    # Never serialize evidence, notes, beneficiary or inferred Readiness here.
    operator_rows = [
        item
        for section in sections.values()
        for item in section["items"]
        if (
            item["kind"] == "service_case"
            and "open_service_case" in item["capabilities"]
        )
    ]
    if operator_rows:
        case_ids = [row["source"]["id"] for row in operator_rows]
        assessments = (
            ServiceRequirementAssessment.objects
            .filter(context__journey_id__in=case_ids)
            .values("context__journey_id")
            .annotate(
                total=Count("pk"),
                satisfied=Count(
                    "pk", filter=Q(status=RequirementAssessmentState.SATISFIED)
                ),
                awaiting=Count(
                    "pk", filter=Q(status__in=(
                        RequirementAssessmentState.UNASSESSED,
                        RequirementAssessmentState.PENDING,
                    ))
                ),
                unsatisfied=Count(
                    "pk", filter=Q(status=RequirementAssessmentState.UNSATISFIED)
                ),
                not_applicable=Count(
                    "pk", filter=Q(status=RequirementAssessmentState.NOT_APPLICABLE)
                ),
            )
        )
        by_case = {
            str(row["context__journey_id"]): row for row in assessments
        }
        for item in operator_rows:
            summary = by_case.get(item["source"]["id"])
            if summary is not None:
                item["context"]["conditions"] = {
                    "total": summary["total"],
                    "satisfied": summary["satisfied"],
                    "awaiting": summary["awaiting"],
                    "unsatisfied": summary["unsatisfied"],
                    "not_applicable": summary["not_applicable"],
                    # Owner assessments are facts, not a global ready/block flag.
                    "basis": "service_requirement_assessment",
                }

    # Keep the lasting Activity recognizable through its next known realization
    # without creating an "ongoing" state for a merely published Activity.
    if space.archetype in {
        "generic", "community", "education", "service_provider",
        "creative", "media",
    }:
        for item in sections["activities"]["items"]:
            activity_id = item["source"]["id"]
            next_occurrence = next_occurrence_by_activity.get(
                activity_id
            )
            if next_occurrence is not None:
                item["context"]["next_occurrence"] = next_occurrence

    footprint = (
        list(visible_operational_footprint_for_space(space, profile).signals)
        if direct_portfolio
        else []
    )
    # A selected owner or paged section is not the complete Space world.
    limited_coverage = (
        not direct_portfolio or lens_ids is not None
        or bool(source_kind or source_id or section_key or offset)
    )
    # A capped preview is not a complete view of the owner collection.
    # 'established' means the visible projection has no missing continuation.
    preview_partial = any(section["has_more"] for section in sections.values())
    for section in sections.values():
        section["coverage_state"] = (
            "partial" if limited_coverage or section["has_more"]
            else "established"
        )
        section.pop("_enabled", None)
        section.pop("_offset", None)
        section.pop("_seen", None)
    if section_key:
        sections = {section_key: sections[section_key]}

    _attach_work_handoffs(
        sections=sections, space_slug=space.slug,
        responsibility=responsibility_key or "all", offset=offset,
        section_key=section_key,
    )

    # Published recognition only: the public delivery owner must authorize
    # the very same media use. No asset or private storage URL is exposed.
    attach_space_work_recognition_media(
        profile=profile, space=space, sections=sections,
    )

    # Non-persistent Business World for each implemented composition group.
    # It only references items already filtered by owner selectors.
    business_world = compose_space_work_business_world(
        archetype=space.archetype,
        label=preset.primary_business_label,
        sections=sections,
        limited=not direct_portfolio or lens_ids is not None,
        is_root=not (source_kind or source_id or section_key or offset),
        today=today,
    )
    reading_order = (
        [
            key
            for group in business_world["reading_groups"]
            for key in group["section_keys"]
        ]
        if business_world else list(sections)
    )

    selection = (
        next(
            (item for section in sections.values() for item in section["items"]),
            None,
        ) if source_kind or source_id else None
    )
    # A selected owner must be visible and authorized. A scoped read with no
    # matching owner is not an empty Space dashboard (and must not return 200).
    if (source_kind or source_id) and selection is None:
        return None
    if (
        selection is not None
        and space.archetype in {"generic", "community"}
        and source_kind == "activity"
        and selection["source"] == {"kind": "activity", "id": str(source_id)}
    ):
        # The selection was filtered by Space and Mandate above; its Activity
        # is the only owner read here. This is not a global Occurrence list.
        selection["related_occurrences"] = _g1_activity_realizations(
            source_id, offset=related_offset, now=now, today=today,
        )

    if selection is not None and space.archetype in {"education", "service_provider"}:
        selected_source = selection.get("source") or {}
        selected_kind = selected_source.get("kind")
        if (
            source_kind == "activity"
            and selected_kind == "activity"
            and selected_source.get("id") == str(source_id)
        ):
            selection["related_occurrences"] = _g1_activity_realizations(
                source_id, offset=related_offset, now=now, today=today,
            )
            selection["related_work"] = related_g2_work(
                profile=profile, space=space, activity_id=source_id,
                responsibility=responsibility_key or "all",
                offset=related_work_offset,
                education_ids=education_ids, service_ids=service_ids,
            )
        elif (
            space.archetype == "service_provider"
            and source_kind == "journey"
            and selected_kind == "journey"
            and "open_service_case" in selection.get("capabilities", ())
        ):
            case = Journey.objects.filter(
                pk=source_id, activity_id__in=service_ids,
                workflow=WorkflowKind.SERVICE,
            ).first()
            if case is not None:
                url = service_case_native_handoff(
                    space=space, journey=case,
                    responsibility=responsibility_key or "all",
                )
                selection["links"]["service_case_native"] = url
                selection["owner_handoffs"].append({
                    "intent": "open_service_case_native",
                    "label": "Suivre le dossier",
                    "owner": {"kind": "journey", "id": str(case.pk)},
                    "channel": "api", "url": url,
                })

    if (
        selection is not None
        and space.archetype in {"creative", "media"}
        and source_kind == "activity"
        and selection.get("source") == {"kind": "activity", "id": str(source_id)}
    ):
        # MT6: Activity is the work/production; real Occurrences are its
        # presentations or editions. Selection was checked for the active
        # owner and responsibility before any relationship is expanded.
        selection["related_occurrences"] = _g1_activity_realizations(
            source_id, offset=related_offset, now=now, today=today,
        )
        activity = Activity.objects.filter(
            pk=source_id, space=space, pk__in=visible_ids,
        ).first()
        if activity is not None:
            # A source-specific GET excludes all Occurrences from the main
            # section scan; fetch the single real upcoming owner date here.
            # Do not infer an Activity lifecycle from this date.
            next_owner_date = (
                Occurrence.objects.filter(
                    activity=activity, status=OccurrenceStatus.SCHEDULED,
                ).filter(
                    Q(start_at__gt=now) |
                    Q(start_at__isnull=True, start_date__gt=today)
                ).order_by("start_date", "start_time", "pk").first()
            )
            if next_owner_date is not None:
                selection.setdefault("context", {})["next_occurrence"] = {
                    "id": str(next_owner_date.pk),
                    "label": next_owner_date.label or activity.title,
                    "start_date": next_owner_date.start_date,
                    "start_time": next_owner_date.start_time,
                    "timezone": next_owner_date.timezone,
                }
            selection["g4_detail"] = {
                "description": activity.description or None,
                "language": (
                    "Création" if space.archetype == "creative" else "Production"
                ),
                "related_label": (
                    "Présentations et réalisations"
                    if space.archetype == "creative" else "Éditions et réalisations"
                ),
            }

    if (selection is not None and source_kind == "activity"
            and selection.get("source") == {"kind": "activity", "id": str(source_id)}
            and "manage" in selection.get("capabilities", ())):
        from activities.space_occurrence import can_prepare_space_occurrences
        from activities.space_activity_draft import can_manage_space_activity_draft
        draft_owner = Activity.objects.filter(pk=source_id, space=space).first()
        if draft_owner is not None and can_prepare_space_occurrences(profile, draft_owner, space):
            date_url = reverse("organizations_api:workspace-work-occurrences",
                               kwargs={"slug": space.slug, "activity_id": draft_owner.pk})
            selection["owner_handoffs"].append({
                "intent": "prepare_occurrences",
                "label": "Préparer les sessions" if space.archetype == "education" else "Préparer les dates",
                "owner": dict(selection["source"]), "channel": "api", "url": date_url,
            })
        if (
            draft_owner is not None and draft_owner.status == ActivityStatus.DRAFT
            and can_manage_space_activity_draft(profile, draft_owner, space)
        ):
            edit_url = reverse("organizations_api:workspace-work-activity-draft",
                               kwargs={"slug": space.slug, "activity_id": draft_owner.pk})
            selection["owner_handoffs"].append({
                "intent": "edit_activity_draft", "label": "Modifier le brouillon",
                "owner": dict(selection["source"]), "channel": "api", "url": edit_url,
            })
    if selection is not None and space.archetype in {"commerce", "transport_operator"}:
        # Work has already verified the selected source and the viewer's
        # responsibility. The owner expansion never widens that selection.
        depth = g3_owner_depth(
            space=space, selection=selection, profile=profile,
            visible_ids=visible_ids, operations_ids=caps["operations"],
            offset=g3_offset, secondary_offset=g3_secondary_offset,
        )
        if depth is not None:
            selection["owner_depth"] = depth

    return {
        "space": {
            "id": str(space.pk),
            "slug": space.slug,
            "name": space.name,
        },
        "archetype": space.archetype,
        "primary_business_label": preset.primary_business_label,
        "presentation": {
            "empty_message": work_presentation_for_space(space).surface_empty_message,
            "section_order": reading_order,
            **({
                "question": business_world["question"],
                "calm_message": business_world["calm_message"],
                "reading_groups": business_world["reading_groups"],
                **({"today_departures": business_world["today_departures"]}
                   if "today_departures" in business_world else {}),
                "next_occurrence_label": (
                    "Prochaine action"
                    if space.archetype == "community"
                    else "Prochaine session" if space.archetype == "education"
                    else "Prochaine réalisation" if space.archetype == "service_provider"
                    else "Prochaine présentation" if space.archetype == "creative"
                    else "Prochaine édition" if space.archetype == "media"
                    else "Prochaine date"
                ),
            } if business_world else {}),
        },
        **({"business_world": business_world} if business_world else {}),
        "authority": {
            "scope": "space" if direct_portfolio else "activity_limited",
            "limited_to_activities": not direct_portfolio,
        },
        "responsibility": responsibility_key or "all",
        "operational_footprint": {"signals": footprint},
        "composition_state": (
            "partial" if limited_coverage or preview_partial else "established"
        ),
        "coverage_state": (
            "partial" if limited_coverage or preview_partial else "established"
        ),
        "sections": sections,
        "page": {"offset": offset if section_key else 0, "limit": PREVIEW_LIMIT},
        "selection": selection,
        "links": {
            "workspace": f"/api/v1/organizations/workspaces/{space.slug}/",
        },
        "capabilities": {
            # A permission alone cannot advertise a creation that the
            # owning Space's subscription explicitly disallows.
            "create_activity": (
                has_direct_space_permission(
                    profile, space, PermissionCode.SPACE_ACTIVITIES_MANAGE
                )
                and resolve_entitlement(space, "activities.create").allowed
            ),
            "create_g2": g2_creation_available(profile, space),
            "create_transport": (
                space.archetype == "transport_operator"
                and has_direct_space_permission(
                    profile, space, PermissionCode.SPACE_ACTIVITIES_MANAGE
                )
            ),
        },
    }
