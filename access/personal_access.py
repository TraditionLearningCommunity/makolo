"""Owner-authorized Access continuity for personal Activities."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from accounts.profile_visibility import ProfileVisibilityResolver
from authorization.constants import PermissionCode
from authorization.selectors import activity_ids_with_direct_permission, has_direct_activity_permission

from .models import Access, AccessStatus
from .services import revoke_access


def personal_managed_accesses(profile):
    allowed = activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_ACCESS_VIEW)
    return Access.objects.filter(
        activity_id__in=allowed,
        activity__space__isnull=True,
        activity__owner_profile__isnull=False,
    ).select_related("activity", "occurrence", "beneficiary", "beneficiary__profile", "external_beneficiary").order_by("-created_at", "id")


def personal_access_manage_ids(profile):
    return set(activity_ids_with_direct_permission(profile, PermissionCode.ACTIVITY_ACCESS_MANAGE))


def _revocable_now(access, *, at=None):
    at = at or timezone.now()
    return (
        access.status in {AccessStatus.PENDING, AccessStatus.VALID}
        and (access.valid_until is None or access.valid_until > at)
    )


def _revocation_version(actor, access):
    # Bind the observation to the authenticated Profile and the personal
    # authority context, not to a presumed human identity.
    observation = "|".join((
        str(actor.pk), "personal", str(access.activity_id), str(access.pk),
        access.updated_at.isoformat(),
    ))
    return salted_hmac("makolo.access.personal-revocation.v1", observation,
                       algorithm="sha256").hexdigest()


def _holder_label(access, *, actor, holder_labels=None):
    holder = access.beneficiary
    if holder is None:
        return access.external_beneficiary.display_name
    if holder_labels is not None and holder.pk in holder_labels:
        return holder_labels[holder.pk]
    name = holder.get_full_name().strip()
    extension = getattr(holder, "profile", None)
    # Access authority identifies the holder of the right; it does not make
    # an otherwise private Profile name visible. The handle is the existing
    # minimum identity of this already-authorized Access relationship.
    allowed = actor is not None and (
        holder.pk == actor.pk or (
            name and extension and extension.public_profile
            and ProfileVisibilityResolver(owner=holder, viewer=actor).field("name")
        )
    )
    label = name if allowed and name else holder.username
    if holder_labels is not None:
        holder_labels[holder.pk] = label
    return label


def personal_managed_access_item(access, *, actor=None, manage_ids=(), at=None, holder_labels=None):
    """Project the right, not credentials, payment, eligibility or the holder's other data."""
    item = {
        "id": str(access.pk),
        "status": access.status,
        "status_label": access.get_status_display(),
        "activity": {"id": str(access.activity_id), "title": access.activity.title},
        "occurrence": (
            {
                "id": str(access.occurrence_id),
                "start_at": access.occurrence.start_at.isoformat() if access.occurrence.start_at else None,
                "date": access.occurrence.start_date.isoformat() if access.occurrence.start_date else None,
                "time": access.occurrence.start_time.isoformat() if access.occurrence.start_time else None,
                "timezone": access.occurrence.timezone,
                "label": access.occurrence.label,
            }
            if access.occurrence_id else None
        ),
        "holder_name": _holder_label(access, actor=actor, holder_labels=holder_labels),
        "valid_from": access.valid_from.isoformat() if access.valid_from else None,
        "valid_until": access.valid_until.isoformat() if access.valid_until else None,
        "single_use": access.single_use,
    }

    if actor is not None and access.activity_id in manage_ids and _revocable_now(access, at=at):
        item["revocation"] = {
            "expected_version": _revocation_version(actor, access),
            "api_url": reverse("activities_api:personal-access-revoke", kwargs={"pk": access.pk}),
            "web_url": reverse("activities:personal-access-revoke", kwargs={"pk": access.pk}),
        }
    return item


@transaction.atomic
def revoke_personal_managed_access(*, actor, access_id, expected_version):
    """Revalidate the personal owner scope and observed right under the Access lock.

    This is a contextual handoff to the canonical Access transition, not a
    separate rights engine or a refund/capacity operation.
    """
    access = personal_managed_accesses(actor).select_for_update(of=("self",)).order_by().get(pk=access_id)
    if not has_direct_activity_permission(actor, access.activity, PermissionCode.ACTIVITY_ACCESS_VIEW):
        raise Access.DoesNotExist
    if not has_direct_activity_permission(actor, access.activity, PermissionCode.ACTIVITY_ACCESS_MANAGE):
        raise PermissionDenied("Révocation non autorisée.")
    if not _revocable_now(access) or not constant_time_compare(
        _revocation_version(actor, access), expected_version,
    ):
        raise ValidationError("Cet accès a changé ou ne peut plus être révoqué. Consultez son état actuel.")
    return revoke_access(access=access, actor=actor)
