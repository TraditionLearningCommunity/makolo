"""Internal bounded observation of existing mandates, never a grant policy."""
import json

from django.utils import timezone
from django.utils.crypto import salted_hmac

from authorization.models import AuthorityScope, Mandate, MandateStatus

MAX_MANDATES = 256
SCOPE_FIELDS = ("space_id", "group_id", "activity_id", "dossier_id", "project_id")


def _key(row):
    return (row.role_id, row.scope_type, *(getattr(row, field) for field in SCOPE_FIELDS))


def _state(row, at):
    if row.status == MandateStatus.REVOKED or row.revoked_at is not None:
        return "revoked"
    if row.valid_until is not None and row.valid_until <= at:
        return "expired"
    if row.is_current(at):
        return "current"
    return "not_current"


def review_existing_mandates(*, source_ids, target_id, at=None):
    """Internal facts following current unanimous preparation consents.

    This is not a compatibility, permission or identity-equivalence decision.
    No ownership or profile/role/permission metadata is disclosed to a client.
    """
    at = at or timezone.now()
    mandates = list(Mandate.objects.filter(profile_id__in=[*source_ids, target_id])
                    .select_related("role").only(
                        "id", "profile", "role", "scope_type", *SCOPE_FIELDS,
                        "status", "valid_from", "valid_until", "revoked_at", "updated_at",
                        "role__is_active", "role__updated_at",
                    ).order_by("pk")[:MAX_MANDATES + 1])
    complete = len(mandates) <= MAX_MANDATES
    if not complete:
        return {"scope_complete": False, "records": [], "observations": []}

    states = {row.pk: _state(row, at) for row in mandates}
    targets = {_key(row): row for row in mandates
               if row.profile_id == target_id and states[row.pk] == "current"}
    records = []
    observations = []
    for row in mandates:
        state = states[row.pk]
        observations.append((row.pk, row.profile_id, _key(row), row.status,
                             row.valid_from, row.valid_until, row.revoked_at,
                             row.updated_at, row.role.is_active, row.role.updated_at, state))
        if row.profile_id == target_id:
            continue
        counterpart = targets.get(_key(row))
        if state in ("expired", "revoked"):
            disposition = "retain_history_no_reactivation"
        elif state != "current":
            disposition = "suspend_noncurrent_owner_review"
        elif row.scope_type == AuthorityScope.PLATFORM:
            disposition = "suspend_platform_owner_review"
        elif counterpart is not None:
            disposition = "retain_existing_target_mandate_unchanged"
        else:
            disposition = "suspend_owner_policy_review"
        records.append({
            "source_mandate_id": str(row.pk),
            "source_state": state,
            "current_target_counterpart": str(counterpart.pk) if counterpart is not None else None,
            "disposition": disposition,
            "source_transfer_authorized": False,
        })
    return {"scope_complete": True, "records": records, "observations": observations}


def mandate_plan_observation(*, source_ids, target_id):
    """Only an opaque snapshot and completeness leave the internal review."""
    review = review_existing_mandates(source_ids=source_ids, target_id=target_id)
    return {
        "scope_complete": review["scope_complete"],
        "opaque_revision": salted_hmac(
            "makolo.merge.mandate-owner-observation.v1",
            json.dumps(review, default=str, sort_keys=True, separators=(",", ":")),
            algorithm="sha256",
        ).hexdigest(),
    }
