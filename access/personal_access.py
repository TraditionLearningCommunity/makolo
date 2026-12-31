"""Owner-authorized reading of existing Access records for personal Activities."""
from authorization.constants import PermissionCode
from authorization.selectors import activity_ids_with_direct_permission

from .models import Access


def personal_managed_accesses(profile):
    allowed = activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_ACCESS_VIEW)
    return Access.objects.filter(
        activity_id__in=allowed,
        activity__space__isnull=True,
        activity__owner_profile__isnull=False,
    ).select_related("activity", "occurrence", "beneficiary", "external_beneficiary").order_by("-created_at", "id")


def personal_managed_access_item(access):
    """Project the right, not credentials, payment, eligibility or the holder's other data."""
    holder = access.beneficiary
    return {
        "id": str(access.pk),
        "status": access.status,
        "status_label": access.get_status_display(),
        "activity": {"id": str(access.activity_id), "title": access.activity.title},
        "occurrence": (
            {"id": str(access.occurrence_id), "start_at": access.occurrence.start_at.isoformat()
             if access.occurrence.start_at else None}
            if access.occurrence_id else None
        ),
        "holder_name": (
            holder.get_full_name().strip() or holder.username
            if holder is not None else access.external_beneficiary.display_name
        ),
        "valid_from": access.valid_from.isoformat() if access.valid_from else None,
        "valid_until": access.valid_until.isoformat() if access.valid_until else None,
        "single_use": access.single_use,
    }
