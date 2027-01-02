"""Owner-backed preparation and explicit publication of a generic Space Activity."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from authorization.constants import PermissionCode
from authorization.services import can
from organizations.services import space_is_operational
from presentations.product_language import vertical_for
from .models import Activity, ActivityStatus
from .services import update_activity_common

SUPPORTED_ARCHETYPES = {"generic", "community", "creative", "media", "education"}
DRAFT_ARCHETYPES = SUPPORTED_ARCHETYPES | {"commerce"}
DRAFT_FIELDS = {"title", "short_description", "description", "visibility"}


class StaleActivityDraft(ValidationError):
    """A previous preview no longer authorizes a later edit/publication."""


def _can_manage_generic_activity(actor, activity, space, archetypes):
    return (
        activity.space_id == space.pk and space.archetype in archetypes
        and space_is_operational(space)
        and can(actor, PermissionCode.ACTIVITY_MANAGE, activity=activity,
                include_platform=False, include_superuser=False)
        and vertical_for(activity) == "generic"
    )


def can_manage_space_generic_activity(actor, activity, space):
    """Generic date preparation includes a Programme; Commerce keeps separate draft scope."""
    return _can_manage_generic_activity(actor, activity, space, SUPPORTED_ARCHETYPES)


def can_manage_space_activity_draft(actor, activity, space):
    """Education and Commerce parents may be generic Activities, not specialized verticals."""
    return _can_manage_generic_activity(actor, activity, space, DRAFT_ARCHETYPES)


@transaction.atomic
def prepare_space_activity_draft(*, actor, space, activity_id, action, revision, **fields):
    activity = Activity.objects.select_for_update().filter(pk=activity_id, space=space).first()
    if activity is None or not can_manage_space_activity_draft(actor, activity, activity.space):
        raise PermissionDenied("Préparation de cette activité non autorisée.")
    if activity.status != ActivityStatus.DRAFT or revision != activity.updated_at.isoformat():
        raise StaleActivityDraft("Cette activité a changé. Retrouvez son état actuel avant de confirmer.")
    if action == "edit":
        if set(fields) != DRAFT_FIELDS:
            raise ValidationError("Seuls les champs du brouillon peuvent être modifiés.")
        return update_activity_common(activity=activity, **fields)
    if action != "publish" or fields:
        raise ValidationError("Action non prise en charge.")
    # The Activity owner permits a durable Activity without an Occurrence.
    # Specialties (Event, transport, service...) are excluded; their owners may
    # require dates/other validations. Publication does not schedule dates,
    # activate offers, create an Activity, or change visibility.
    return update_activity_common(activity=activity, status=ActivityStatus.PUBLISHED)


def space_activity_draft_item(activity):
    return {
        "id": str(activity.pk),
        "title": activity.title,
        "short_description": activity.short_description,
        "description": activity.description,
        "visibility": activity.visibility,
        "status": activity.status,
        "status_label": activity.get_status_display(),
        "revision": activity.updated_at.isoformat(),
        "editable": activity.status == ActivityStatus.DRAFT,
    }
