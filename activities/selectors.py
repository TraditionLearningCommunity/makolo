from django.utils import timezone

from authorization.constants import PermissionCode
from authorization.services import activity_ids_with_permission

from .models import Activity, ActivityStatus, Occurrence, OccurrencePlaceRole


def activities_for_space(space):
    return Activity.objects.filter(space=space).select_related("space", "owner_profile", "created_by")


def activities_owned_by(profile):
    if not getattr(profile, "is_authenticated", False):
        return Activity.objects.none()
    return (
        Activity.objects.filter(owner_profile=profile)
        .exclude(status=ActivityStatus.ARCHIVED)
        .select_related("owner_profile", "created_by")
        .order_by("-created_at", "title")
    )


def manageable_activities(profile):
    queryset = Activity.objects.select_related("space", "owner_profile", "created_by")
    ids = activity_ids_with_permission(profile, PermissionCode.ACTIVITY_MANAGE)
    if ids is None:
        return queryset
    return queryset.filter(pk__in=ids)


def occurrences_for_activity(activity):
    return Occurrence.objects.filter(activity=activity).prefetch_related("place_links__place")


def future_occurrences(*, at=None):
    return Occurrence.objects.filter(start_at__gt=at or timezone.now()).select_related(
        "activity", "activity__space", "activity__owner_profile"
    )


def occurrence_with_places(pk):
    return (
        Occurrence.objects.select_related(
            "activity", "activity__space", "activity__owner_profile"
        )
        .prefetch_related("place_links__place")
        .get(pk=pk)
    )


def primary_place_for_occurrence(occurrence):
    """Return the canonical primary Place for one Occurrence, if any."""
    cached = getattr(occurrence, "_prefetched_objects_cache", {}).get("place_links")
    if cached is not None:
        link = next((row for row in cached if row.role == OccurrencePlaceRole.PRIMARY), None)
        return link.place if link else None
    link = (
        occurrence.place_links.select_related("place")
        .filter(role=OccurrencePlaceRole.PRIMARY)
        .order_by("position", "id")
        .first()
    )
    return link.place if link else None


def personal_operating_activities(profile, *, query="", state=""):
    """Activities personally carried or with explicit Activity-view authority.

    Ownership is a relationship, not an authority grant. Space Activities,
    beneficiary-only Journeys and platform-wide rights are not this collection.
    """
    from django.db.models import Q
    from authorization.constants import PermissionCode
    from authorization.selectors import activity_ids_with_direct_permission
    from .models import Activity

    if not getattr(profile, "is_authenticated", False):
        return Activity.objects.none()
    visible_ids = activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_VIEW)
    queryset = Activity.objects.filter(space__isnull=True, owner_profile__isnull=False).filter(
        Q(owner_profile=profile) | Q(pk__in=visible_ids)
    ).select_related("owner_profile")
    if query:
        queryset = queryset.filter(title__icontains=query)
    if state:
        queryset = queryset.filter(status=state)
    return queryset.order_by("-updated_at", "id")
