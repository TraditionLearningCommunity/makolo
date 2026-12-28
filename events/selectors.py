from django.db.models import Prefetch, Q
from django.utils import timezone

from activities.models import Occurrence, OccurrencePlace
from authorization.constants import PermissionCode
from authorization.services import activity_ids_with_permission
from organizations.models import SpaceLifecycle

from .models import Event, EventStatus, EventVisibility


def get_events():
    place_links = OccurrencePlace.objects.select_related("place").order_by("position", "role", "id")
    occurrences = Occurrence.objects.prefetch_related(Prefetch("place_links", queryset=place_links)).order_by("start_at", "id")
    return Event.objects.select_related(
        "activity",
        "activity__space",
        "activity__owner_profile",
        "activity__created_by",
        "category",
        "venue",
        "venue__place",
    ).prefetch_related(Prefetch("activity__occurrences", queryset=occurrences))


def _space_is_operational_filter() -> Q:
    return Q(activity__space__isnull=True) | Q(
        activity__space__lifecycle=SpaceLifecycle.ACTIVE
    )


def _legacy_creator_filter(user) -> Q:
    return Q(
        activity__space__isnull=True,
        activity__owner_profile__isnull=True,
        activity__created_by=user,
    )


def get_public_discoverable_events(*, upcoming_only: bool = True):
    queryset = get_events().filter(
        activity__status=EventStatus.PUBLISHED,
        activity__visibility=EventVisibility.PUBLIC,
    ).filter(_space_is_operational_filter())
    if upcoming_only:
        queryset = queryset.filter(activity__occurrences__end_at__gt=timezone.now())
    return queryset.prefetch_related(
        "ticket_types__offer",
        "ticket_types__capacity_pool",
    ).distinct()


def get_events_available_for_ticket_purchase():
    return get_events().filter(
        activity__status=EventStatus.PUBLISHED,
        activity__visibility__in=[EventVisibility.PUBLIC, EventVisibility.UNLISTED],
    ).filter(_space_is_operational_filter()).distinct()


def get_events_visible_to(user, *, for_detail: bool = False):
    queryset = get_events()
    public_visibilities = [EventVisibility.PUBLIC]
    if for_detail:
        public_visibilities.append(EventVisibility.UNLISTED)
    public_filter = Q(
        activity__status=EventStatus.PUBLISHED,
        activity__visibility__in=public_visibilities,
    ) & _space_is_operational_filter()
    from groups.selectors import filter_queryset_by_activity_group_eligibility
    eligible_public = filter_queryset_by_activity_group_eligibility(queryset.filter(public_filter), user)
    if not getattr(user, "is_authenticated", False):
        return eligible_public.distinct()
    public_filter = Q(pk__in=eligible_public.values("pk"))

    activity_ids = activity_ids_with_permission(user, PermissionCode.ACTIVITY_VIEW)
    if activity_ids is None:
        return queryset
    contextual_filter = Q(activity_id__in=activity_ids) if activity_ids else Q(pk__isnull=True)
    participant_filter = Q(pk__isnull=True)
    if for_detail:
        participant_filter = Q(activity__journeys__beneficiary=user) | Q(
            activity__access_rights__beneficiary=user
        )
    # Participant history can remain reachable after completion/cancellation;
    # this does not grant management authority and remains scoped to self.
    return queryset.filter(
        public_filter | contextual_filter | _legacy_creator_filter(user) | participant_filter
    ).distinct()


def get_manageable_events(user):
    queryset = get_events()
    if not getattr(user, "is_authenticated", False):
        return queryset.none()
    activity_ids = activity_ids_with_permission(user, PermissionCode.ACTIVITY_MANAGE)
    if activity_ids is None:
        return queryset
    contextual_filter = Q(activity_id__in=activity_ids) if activity_ids else Q(pk__isnull=True)
    return queryset.filter(contextual_filter | _legacy_creator_filter(user)).distinct()
