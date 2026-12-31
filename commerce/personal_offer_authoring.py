"""Personal generic draft adapter over Commerce owner authoring."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404

from activities.models import Activity, ActivityStatus
from authorization.constants import PermissionCode
from authorization.selectors import has_direct_activity_permission, activity_ids_with_direct_permission
from presentations.product_language import vertical_for
from .models import Offer, OfferStatus
from .offer_authoring import write_offer


def can_prepare_personal_offers(actor, activity):
    return (
        activity.is_personal and activity.status == ActivityStatus.DRAFT
        and has_direct_activity_permission(actor, activity, PermissionCode.ACTIVITY_VIEW)
        and has_direct_activity_permission(actor, activity, PermissionCode.ACTIVITY_COMMERCE_MANAGE)
        and vertical_for(activity) == "generic"
    )


def personal_offer_activity_ids(actor, activities):
    """Batch projected link authorization for bounded catalogue pages."""
    ids = set(activity_ids_with_direct_permission(actor, PermissionCode.ACTIVITY_VIEW))
    ids.intersection_update(activity_ids_with_direct_permission(actor, PermissionCode.ACTIVITY_COMMERCE_MANAGE))
    ids.intersection_update(row.pk for row in activities)
    if not ids:
        return set()
    return set(Activity.objects.filter(
        pk__in=ids, space__isnull=True, owner_profile__isnull=False, status=ActivityStatus.DRAFT,
        transport_service__isnull=True, event_vertical__isnull=True,
        service_details__isnull=True, funding_details__isnull=True, obtention_details__isnull=True,
    ).values_list("pk", flat=True))


def personal_offer_rows(activity):
    return Offer.objects.filter(
        activity=activity, status=OfferStatus.DRAFT,
        occurrence__isnull=True, capacity_pool__isnull=True,
    )


def personal_offer_scope(*, actor, activity_id, offer_id=None, lock=False):
    activities = Activity.objects.filter(
        pk=activity_id, space__isnull=True, owner_profile__isnull=False,
        status=ActivityStatus.DRAFT,
    )
    if lock:
        activities = activities.select_for_update()
    activity = activities.first()
    if activity is None or not can_prepare_personal_offers(actor, activity):
        raise Http404
    offer = None
    if offer_id is not None:
        rows = personal_offer_rows(activity).filter(pk=offer_id)
        if lock:
            rows = rows.select_for_update()
        offer = rows.first()
        if offer is None:
            raise Http404
    return activity, offer


@transaction.atomic
def write_personal_offer(*, actor, activity_id, offer_id=None, cleaned):
    activity, offer = personal_offer_scope(
        actor=actor, activity_id=activity_id, offer_id=offer_id, lock=True,
    )
    if cleaned.get("status") not in (None, "", OfferStatus.DRAFT):
        raise ValidationError("Seule une offre en brouillon est préparée ici.")
    return write_offer(activity=activity, offer=offer, cleaned=cleaned)
