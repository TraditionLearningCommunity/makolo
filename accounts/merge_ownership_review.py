"""Read-only ownership-continuity checks for a proposed source cohort.

The contract explicitly preserves the last Space owner, and active personal
Groups must be transferred or archived by their owner before account
deactivation. This module detects risks, not a policy or a transfer procedure.
It does not call deletion, revoke_mandate, grant, or transfer services.
"""
from django.db.models import Count, Q

from authorization.services import current_space_owner_mandates
from groups.models import Group, GroupStatus

# Bounded advisory evaluation; not a limit on real business ownership.
MAX_SCOPES = 256


def review_ownership_continuity(*, source_ids, target_id, at):
    """Review removal of every source, not each source independently.

    The caller has confirmed consent to preparation and locked the participant
    records. Neither the counts nor the absence of a finding authorize account
    deactivation or an ownership change. Actual mutation needs owner approval,
    transactional revalidation and all remaining account-merge gates.
    """
    current = current_space_owner_mandates(at=at)
    scopes = list(
        current.filter(profile_id__in=source_ids)
        .exclude(space_id=None)
        .order_by("space_id")
        .values_list("space_id", flat=True)
        .distinct()[:MAX_SCOPES + 1]
    )
    if len(scopes) > MAX_SCOPES:
        spaces = {"status": "scope_cap_exceeded", "entries": []}
    else:
        source = Q(profile_id__in=source_ids)
        remaining = ~source
        rows = (
            current.filter(space_id__in=scopes)
            .values("space_id")
            .annotate(
                source_owner_profiles=Count("profile_id", filter=source, distinct=True),
                remaining_owner_profiles=Count("profile_id", filter=remaining, distinct=True),
                remaining_active_profiles=Count(
                    "profile_id",
                    filter=remaining & Q(profile__is_active=True),
                    distinct=True,
                ),
                target_owner=Count(
                    "profile_id",
                    filter=Q(profile_id=target_id),
                    distinct=True,
                ),
            )
            .order_by("space_id")
        )
        entries = []
        for row in rows:
            entries.append({
                "space_id": str(row["space_id"]),
                "source_owner_profiles": row["source_owner_profiles"],
                "remaining_owner_profiles": row["remaining_owner_profiles"],
                "remaining_active_profiles": row["remaining_active_profiles"],
                "target_is_current_owner": bool(row["target_owner"]),
                # A current mandate may still be linked to an inactive
                # account. Keep the canonical ownership and operational
                # findings separate, without changing the authorization rule.
                "last_owner_risk": row["remaining_owner_profiles"] == 0,
                "remaining_active_owner_unavailable": row["remaining_active_profiles"] == 0,
            })
        spaces = {
            "status": "complete_for_observed_current_mandates",
            "entries": entries,
        }

    # Existing Accounts deletion safeguard get_account_deletion_blockers and
    # Authorization _assert_owner_can_be_removed use exactly this active
    # personal Group condition. Only the logical owner's identity is recorded.
    group_rows = list(
        Group.objects.filter(owner_profile_id__in=source_ids, status=GroupStatus.ACTIVE)
        .order_by("pk")
        .values("pk", "owner_profile_id")[:MAX_SCOPES + 1]
    )
    if len(group_rows) > MAX_SCOPES:
        groups = {"status": "scope_cap_exceeded", "entries": []}
    else:
        groups = {
            "status": "complete_for_observed_active_personal_groups",
            "entries": [
                {
                    "group_id": str(row["pk"]),
                    "source_owner_id": str(row["owner_profile_id"]),
                    "owner_decision_required": "transfer_or_archive_before_source_deactivation",
                }
                for row in group_rows
            ],
        }

    blockers = set()
    if spaces["status"] == "scope_cap_exceeded" or groups["status"] == "scope_cap_exceeded":
        blockers.add("ownership_continuity_review_incomplete")
    if any(row["last_owner_risk"] for row in spaces["entries"]):
        blockers.add("source_cohort_last_space_owner")
    if any(
        row["remaining_active_owner_unavailable"] and not row["last_owner_risk"]
        for row in spaces["entries"]
    ):
        blockers.add("remaining_space_owner_inactive_review")
    if groups["entries"]:
        blockers.add("source_active_personal_group")

    return {
        "scenario": "source_cohort_removed_without_owner_transfer",
        "space_ownership": spaces,
        "personal_group_ownership": groups,
        "blockers": sorted(blockers),
        "owner_transfer_authorized": False,
    }
