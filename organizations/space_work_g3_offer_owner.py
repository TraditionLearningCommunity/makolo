"""MT5 scope adapter. Commerce owns the common form and writes."""
from django.core.exceptions import PermissionDenied
from django.http import Http404

from activities.models import Activity
from authorization.constants import PermissionCode
from authorization.selectors import has_direct_activity_permission
from commerce.models import Offer
from commerce.offer_authoring import OfferOwnerForm as SpaceOfferOwnerForm
from commerce.offer_authoring import initial_offer, write_offer

from .api.space_work_projection import build_space_work_projection


def offer_owner_scope(*, profile, space, responsibility, activity_id=None,
                      offer_id=None):
    """A permission AND a live Work selection are required; no Space membership grant."""
    if bool(activity_id) == bool(offer_id):
        raise Http404
    offer = None
    if offer_id:
        offer = (
            Offer.objects.filter(pk=offer_id, activity__space=space)
            .select_related("activity").first()
        )
        if offer is None:
            raise Http404
        activity = offer.activity
        source_kind, source_id = "offer", offer.pk
    else:
        activity = Activity.objects.filter(pk=activity_id, space=space).first()
        if activity is None:
            raise Http404
        source_kind, source_id = "activity", activity.pk

    if not has_direct_activity_permission(profile, activity, PermissionCode.ACTIVITY_COMMERCE_MANAGE):
        raise PermissionDenied("La gestion Commerce de cette Activity est nécessaire.")
    selection = build_space_work_projection(
        profile=profile, space=space, responsibility_key=responsibility,
        source_kind=source_kind, source_id=str(source_id),
    )
    if not (selection or {}).get("selection"):
        raise Http404
    return activity, offer


