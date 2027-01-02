from django.urls import reverse

from authorization.constants import PermissionCode
from authorization.selectors import activity_ids_with_direct_permission

from .models import ActivityStatus
from commerce.personal_offer_authoring import can_prepare_personal_offers
from access.personal_grant import grant_scope_available, personal_grant_scope_ids


def personal_activity_manage_ids(profile):
    return set(activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_MANAGE))


def personal_activity_item(activity, *, profile, manage_ids, offer_ids=None, grant_ids=None):
    can_edit = activity.status == ActivityStatus.DRAFT and activity.pk in manage_ids
    offer_link = can_prepare_personal_offers(profile, activity) if offer_ids is None else activity.pk in offer_ids
    grant_link = grant_scope_available(activity, personal_grant_scope_ids(profile) if grant_ids is None else grant_ids)
    return {
        "kind": "activity",
        "id": str(activity.pk),
        "title": activity.title,
        "short_description": activity.short_description,
        "description": activity.description,
        "owner_profile_id": str(activity.owner_profile_id),
        "relationship": "owner" if activity.owner_profile_id == profile.pk else "activity_mandate",
        "state": activity.status,
        "state_label": activity.get_status_display(),
        "visibility": activity.visibility,
        "capabilities": ["edit_draft"] if can_edit else [],
        "links": {
            "offers": reverse("activities_api:personal-offers", kwargs={"activity_id": activity.pk}) if offer_link else None,
            "web_offers": reverse("activities:personal-offers", kwargs={"activity_id": activity.pk}) if offer_link else None,
            "grant_access": reverse("activities_api:personal-access-grant", kwargs={"activity_id": activity.pk}) if grant_link else None,
            "web_grant_access": reverse("activities:personal-access-grant", kwargs={"activity_id": activity.pk}) if grant_link else None,
            "detail": reverse("activities_api:detail", kwargs={"pk": activity.pk}),
            "draft": reverse("activities_api:personal-draft", kwargs={"pk": activity.pk}) if can_edit else None,
            "web_draft": reverse("activities:personal-draft", kwargs={"pk": activity.pk}) if can_edit else None,
        },
    }
