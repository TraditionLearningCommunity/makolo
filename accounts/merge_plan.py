"""Bounded, internal, non-executable owner-backed merge plan.

Only invariant preservation is settled here. A proposal never effects deletion,
transfer, grant, source deactivation, or final confirmation.
"""
from hashlib import sha256
import json

from django.core.exceptions import PermissionDenied
from django.db import transaction

from groups.models import GroupSnapshot, GroupSnapshotMember
from sharing.models import PassportSnapshot

from .merge_preflight import build_merge_preflight
from .merge_consents import _actor_id, _uuid
from .models import AccountMergeRequest

PLAN_VERSION = 1
MAX_ROWS_PER_OWNER_RELATION = 256

# These three models' owner save contracts explicitly forbid rewriting their
# originals. This is not a blanket interpretation of "historical" candidates.
HISTORICAL_ORIGINALS = (
    ("groups.groupsnapshot.created_by", GroupSnapshot, "created_by_id"),
    ("groups.groupsnapshotmember.profile", GroupSnapshotMember, "profile_id"),
    ("sharing.passportsnapshot.profile", PassportSnapshot, "profile_id"),
)


def _historical_preservations(source_ids):
    result = []
    for relation, model, field in HISTORICAL_ORIGINALS:
        rows = list(model.objects.filter(**{f"{field}__in": source_ids})
                    .order_by("pk").values_list("pk", field)[:MAX_ROWS_PER_OWNER_RELATION + 1])
        if len(rows) > MAX_ROWS_PER_OWNER_RELATION:
            result.append({"relation": relation, "status": "owner_scope_cap_exceeded", "records": []})
            continue
        result.append({
            "relation": relation,
            "status": "observed_exact_original_references",
            "records": [
                {"record_id": str(record_id), "original_actor_id": str(actor_id),
                 "disposition": "retain_original_reference", "rewrite_authorized": False}
                for record_id, actor_id in rows
            ],
        })
    return result


def _personal_preservations(reviews):
    """Equal keys + explicit flags permit keeping the target row unchanged.

    Even then the source row's disposal, destination access and historical
    relationships are not decided here. Similar rows never authorize a move.
    """
    result = []
    for review in reviews:
        eligible = []
        if review["status"] == "complete_for_exact_keys":
            for entry in review["entries"]:
                if entry["finding"] == "target_same_key":
                    eligible.append({
                        "business_key": entry["business_key"],
                        "target_record_id": entry["target_rows"][0]["record_id"],
                        "source_record_ids": [row["record_id"] for row in entry["source_rows"]],
                        "disposition": "retain_existing_target_declaration_unchanged",
                        "source_disposition": "owner_review_required",
                        "target_access": "not_assessed",
                    })
        result.append({"relation": review["relation"], "status": review["status"], "records": eligible})
    return result


@transaction.atomic
def build_merge_dry_run_plan(*, actor, request_id):
    """Destination-only partial plan, after all independently current consents.

    The outer transaction retains the preflight locks. Owner models may still
    change independently: this fingerprint is an observation, not a binding
    final-plan confirmation or concurrency certificate. No payloads returned to
    users, no persisted plan and no business mutation.
    """
    actor_id = _actor_id(actor)
    request_id = _uuid(request_id)
    if not AccountMergeRequest.objects.filter(pk=request_id, target_id=actor_id).exists():
        raise PermissionDenied
    preflight = build_merge_preflight(actor=actor, request_id=request_id)
    row = AccountMergeRequest.objects.get(pk=request_id)
    if row.target_id != actor_id:
        raise PermissionDenied
    source_ids = list(row.participants.exclude(user_id=row.target_id).values_list("user_id", flat=True))
    originals = _historical_preservations(source_ids)
    blockers = set(preflight["blockers"])
    if any(part["status"] == "owner_scope_cap_exceeded" for part in originals):
        blockers.add("historical_original_scope_incomplete")
    plan = {
        "schema_version": PLAN_VERSION,
        "request_id": str(row.pk),
        "preflight_fingerprint": preflight["inventory_fingerprint"],
        "status": "partial_owner_review",
        "identity": {
            "retain_target_user_id": str(row.target_id),
            "target_identity_rewrite_authorized": False,
            "source_deactivation_authorized": False,
        },
        "immutable_originals": originals,
        "compatible_target_declarations": _personal_preservations(preflight["personal_collision_review"]),
        "unresolved_owner_decisions": sorted(blockers),
        "final_confirmation_available": False,
        "execution_available": False,
        "mutations": [],
    }
    plan["observation_fingerprint"] = sha256(json.dumps(
        plan, sort_keys=True, separators=(",", ":")
    ).encode()).hexdigest()
    return plan
