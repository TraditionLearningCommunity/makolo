"""Read the real pinned subscription population, never derive an entitlement."""
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db.models import Exists, OuterRef, Prefetch

from authorization.constants import PermissionCode
from authorization.services import can

from .authorization import subscriptions_visible_to_actor
from .contracts import PlanVersionStatus, SubscriptionItemStatus
from .models import PlanVersion
from .runtime_models import SubscriptionItem


def catalog_version_usage(*, actor, version_reference, item_status=""):
    """Narrow an already-authorized support population to one published version.

    Existing separate catalogue/support authorities are required simultaneously.
    A malformed, nonexistent or unpublished reference must never broaden scope.
    """
    if not any(can(actor, code) for code in (
        PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_VIEW,
        PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE,
    )) or not any(can(actor, code) for code in (
        PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW,
        PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE,
    )):
        raise PermissionDenied("Les autorités de catalogue et de support sont requises.")
    visible = subscriptions_visible_to_actor(actor)
    if not version_reference or item_status not in {"", *SubscriptionItemStatus.values}:
        return None, visible.none()
    try:
        version_id = UUID(version_reference)
    except (TypeError, ValueError, AttributeError):
        return None, visible.none()
    if str(version_id) != version_reference.lower():
        return None, visible.none()
    version = PlanVersion.objects.filter(pk=version_id,
        status__in=[PlanVersionStatus.PUBLISHED, PlanVersionStatus.RETIRED]).only(
            "id", "name", "version", "status",
    ).first()
    if version is None:
        return None, visible.none()
    matching = SubscriptionItem.objects.filter(plan_version_id=version.pk)
    if item_status:
        matching = matching.filter(status=item_status)
    # The matching items are retained historically. They are not a statement of
    # current entitlement, eligibility, payment or acquisition request.
    visible = visible.filter(Exists(matching.filter(subscription_id=OuterRef("pk"))))
    return version, visible.prefetch_related(Prefetch(
        "items", queryset=matching.only("id", "subscription_id", "plan_version_id",
            "status", "starts_at", "ends_at").order_by("-starts_at", "-pk"),
        to_attr="version_matches",
    ))
