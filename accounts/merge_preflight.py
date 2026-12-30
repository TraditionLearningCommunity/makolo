"""Read-only account consolidation preflight.

For internal orchestration only. Counts can reveal private owner records, so
the inventory must not be serialized directly to end users. This is *not*
the definitive plan, a permission to move data, or a transfer mechanism.
"""
from collections import defaultdict
from hashlib import sha256
import json

from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from .merge_consents import _actor_id, _check_open, _eligible, _fingerprint, _locked_request
from .merge_inventory import account_merge_inventory
from .merge_personal_review import review_personal_declarations
from .merge_ownership_review import review_ownership_continuity

PREFLIGHT_VERSION = 4

# These are independent gates. Direct candidates do not prove owner-approved
# policies; an empty source database does not resolve indirect references.
EXECUTION_BLOCKERS = (
    "owner_transfer_policies",
    "indirect_reference_closure",
    "identity_and_security_policy",
    "final_plan_confirmation",
    "transactional_execution_and_reconciliation",
)


@transaction.atomic
def build_merge_preflight(*, actor, request_id):
    """Return an internal advisory inventory and limited exact-key review.

    The actor must belong to the open request, all accounts must be eligible,
    and each account must independently have consented to preparation in its
    current security state. No authority or ownership is transferred. A model
    without an approved disposition cannot be hidden behind zero matching
    rows. M2M declarations mirror the through table and are not counted again.
    """
    actor_id = _actor_id(actor)
    request, ids, users = _locked_request(actor_id, request_id)
    now = timezone.now()
    _check_open(request, now)
    participants = list(request.participants.select_for_update().order_by("user_id"))
    if not all(
        participant.consented_at is not None
        and participant.consent_revision > 0
        and _eligible(users[participant.user_id], now)
        and constant_time_compare(
            participant.consent_fingerprint,
            _fingerprint(request, ids, users[participant.user_id]),
        )
        for participant in participants
    ):
        raise ValidationError("Tous les comptes doivent confirmer la préparation.")

    inventory = account_merge_inventory()
    source_ids = [value for value in ids if value != request.target_id]
    direct = []
    counts_by_owner = defaultdict(int)
    blockers = set(EXECUTION_BLOCKERS)
    if inventory["unclassified"] or inventory["stale_candidates"]:
        blockers.add("unclassified_direct_references")
    if inventory["unclassified_indirect"] or inventory["stale_indirect_candidates"]:
        blockers.add("unclassified_indirect_references")

    for relation in inventory["relations"]:
        if relation["kind"] == "ManyToManyField":
            # The inventoried through model carries the concrete row(s).
            continue
        if relation["direction"] not in ("incoming", "self"):
            # A relation *from* User to another model would need a separate
            # field-level review, not a count of records owned by User.
            blockers.add("outgoing_reference_review")
            continue
        if not relation["managed"]:
            blockers.add("unmanaged_reference_review")
            continue
        model = apps.get_model(relation["model"])
        field = model._meta.get_field(relation["field"])
        count = model._base_manager.filter(
            **{f"{field.attname}__in": source_ids}
        ).count()
        entry = {
            "key": relation["key"],
            "owner": model._meta.app_label,
            "candidate": relation["candidate"],
            "source_reference_count": count,
        }
        direct.append(entry)
        counts_by_owner[entry["owner"]] += count

    personal_review = review_personal_declarations(source_ids=source_ids, target_id=request.target_id)
    if any(entry["status"] != "complete_for_exact_keys" for entry in personal_review):
        blockers.add("personal_collision_review_incomplete")

    ownership_review = review_ownership_continuity(
        source_ids=source_ids, target_id=request.target_id, at=now,
    )
    blockers.update(ownership_review["blockers"])

    advisory = {
        "version": PREFLIGHT_VERSION,
        "request_id": str(request.pk),
        "participant_count": len(ids),
        "source_count": len(source_ids),
        "direct": direct,
        "personal_collision_review": personal_review,
        "ownership_continuity_review": ownership_review,
        "references_by_owner": dict(sorted(counts_by_owner.items())),
        "indirect_review": inventory["indirect_review"],
        "indirect_candidates_by_category": inventory["indirect_candidates_by_category"],
        "unclassified_indirect": inventory["unclassified_indirect"],
        "stale_indirect_candidates": inventory["stale_indirect_candidates"],
        "unclassified": inventory["unclassified"],
        "stale_candidates": inventory["stale_candidates"],
        "blockers": sorted(blockers),
        "execution_available": False,
    }
    # A fingerprint of this advisory inventory helps detect changes in counts,
    # the registry and reviewed exact-key rows. It is deliberately *not* a final plan digest: neither
    # changes to row contents nor concurrent writes are comprehensively bound.
    advisory["inventory_fingerprint"] = sha256(
        json.dumps(advisory, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return advisory
