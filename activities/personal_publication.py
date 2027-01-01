"""Explicit publication of a generic personal Activity through its owner."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from authorization.constants import PermissionCode
from authorization.services import can
from presentations.product_language import vertical_for

from .models import Activity, ActivityStatus
from .services import update_activity_common


class StalePersonalActivityDraft(ValidationError):
    """The preview no longer authorizes publication."""


def can_manage_personal_generic_activity(actor, activity):
    return (
        activity.is_personal
        and can(
            actor, PermissionCode.ACTIVITY_MANAGE, activity=activity,
            include_platform=False, include_superuser=False,
        )
        and vertical_for(activity) == "generic"
    )


@transaction.atomic
def publish_personal_activity_draft(*, actor, activity_id, revision):
    activity = Activity.objects.select_for_update().filter(
        pk=activity_id, space__isnull=True, owner_profile__isnull=False,
    ).first()
    if activity is None or not can_manage_personal_generic_activity(actor, activity):
        raise PermissionDenied("Publication de cette activité non autorisée.")
    if activity.status != ActivityStatus.DRAFT or revision != activity.updated_at.isoformat():
        raise StalePersonalActivityDraft(
            "Cette activité a changé. Retrouvez son état actuel avant de confirmer."
        )

    # As for the generic Space owner, publication may describe a durable
    # Activity without a dated realization. It never schedules dates, activates
    # offers, changes visibility, or creates a new Activity.
    return update_activity_common(activity=activity, status=ActivityStatus.PUBLISHED)
