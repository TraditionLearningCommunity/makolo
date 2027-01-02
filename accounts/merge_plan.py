"""Bounded, internal, non-executable owner-backed merge plan.

Only invariant preservation is settled here. A proposal never effects deletion,
transfer, grant, source deactivation, or final confirmation.
"""
import json

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils.crypto import constant_time_compare, salted_hmac

from funding.models import FundingContribution
from groups.models import GroupSnapshot, GroupSnapshotMember
from payments.models import FinancialAllocationLine
from personal_assets.models import PersonalAssetVersion
from recognition.models import RecognitionLedgerEntry
from sharing.models import PassportSnapshot
from trust.credential_models import Credential

from .merge_preflight import build_merge_preflight
from .merge_consents import _actor_id, _uuid
from .models import AccountMergeRequest, AccountMergeReviewCheckpoint
from .merge_identity_review import identity_plan_observation
from .merge_identity_declarations import identity_declaration_plan_observation
from .merge_identity_evidence import identity_evidence_plan_observation
from .merge_relation_review import relation_plan_observation
from .merge_bookmark_choices import bookmark_disposition_plan_observation
from .merge_group_transfer import group_transfer_plan_observation
from .merge_mandate_review import mandate_plan_observation
from .merge_interest_choices import private_interest_plan_observation
from .merge_open_to_choices import private_open_to_plan_observation

PLAN_VERSION = 14
MAX_ROWS_PER_OWNER_RELATION = 256

# These owner save contracts explicitly forbid rewriting their
# originals. This is not a blanket interpretation of "historical" candidates.
HISTORICAL_ORIGINALS = (
    ("groups.groupsnapshot.created_by", GroupSnapshot, "created_by_id"),
    ("groups.groupsnapshotmember.profile", GroupSnapshotMember, "profile_id"),
    ("sharing.passportsnapshot.profile", PassportSnapshot, "profile_id"),
    ("trust.credential.subject_profile", Credential, "subject_profile_id"),
    ("trust.credential.issuer_profile", Credential, "issuer_profile_id"),
    ("trust.credential.issued_by", Credential, "issued_by_id"),
    ("trust.credential.revoked_by", Credential, "revoked_by_id"),
    # The F3 allocation line is an immutable audited fact; a retained
    # beneficiary reference is not a new right or a transferable balance.
    ("payments.financialallocationline.beneficiary_profile", FinancialAllocationLine, "beneficiary_profile_id"),
    # Funding's original contributor is immutable. An observed obligation
    # link does not establish a payment, entitlement or new payer identity.
    ("funding.fundingcontribution.contributor_profile", FundingContribution, "contributor_profile_id"),
    # A library version is immutable. Keep its original author without
    # asserting continuity of the controller, subject, or associated uses.
    ("personal_assets.personalassetversion.created_by", PersonalAssetVersion, "created_by_id"),
    # Recognition records the actor of an append-only ledger entry. That
    # provenance is not its wallet's beneficiary/controller or a credit right.
    ("recognition.recognitionledgerentry.actor_profile", RecognitionLedgerEntry, "actor_profile_id"),
)


def _historical_preservations(source_ids):
    result = []
    for relation, model, field in HISTORICAL_ORIGINALS:
        # Credential lifecycle is owner-controlled; bind only its opaque
        # state revision, without title, statement or private identifiers
        # beyond the exact internal reference being preserved.
        if model is Credential:
            fields = ("pk", field, "status", "revoked_at", "updated_at")
        elif model is FundingContribution:
            # The owner may link the obligation once. Observe only that
            # reference, never its payload, amount, title or client reference.
            fields = ("pk", field, "payment_obligation_id")
        else:
            fields = ("pk", field)
        rows = list(model.objects.filter(**{f"{field}__in": source_ids})
                    .order_by("pk").values_list(*fields)[:MAX_ROWS_PER_OWNER_RELATION + 1])
        if len(rows) > MAX_ROWS_PER_OWNER_RELATION:
            result.append({"relation": relation, "status": "owner_scope_cap_exceeded", "records": []})
            continue
        entry = {
            "relation": relation,
            "status": "observed_exact_original_references",
            "records": [
                {"record_id": str(record_id), "original_actor_id": str(actor_id),
                 "disposition": "retain_original_reference", "rewrite_authorized": False}
                for record_id, actor_id, *_ in rows
            ],
        }
        if model is Credential:
            entry["opaque_owner_revision"] = salted_hmac(
                "makolo.merge.credential-original-observation.v1",
                json.dumps(rows, default=str, separators=(",", ":")),
                algorithm="sha256",
            ).hexdigest()
        elif model is FundingContribution:
            entry["opaque_owner_revision"] = salted_hmac(
                "makolo.merge.funding-original-observation.v1",
                json.dumps(rows, default=str, separators=(",", ":")),
                algorithm="sha256",
            ).hexdigest()
        result.append(entry)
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
    return _build_current_observation(actor=actor, request_id=request_id, destination_only=True)


def _build_current_observation(*, actor, request_id, destination_only=False):
    """Internal preparation observation after member/consent validation.

    Never serialize the result. Unlike the public destination-only review,
    this helper is also used by a participant's private acknowledgement.
    Caller must retain the transaction and its owner/preflight locks.
    """
    request_id = _uuid(request_id)
    preflight = build_merge_preflight(actor=actor, request_id=request_id)
    row = AccountMergeRequest.objects.get(pk=request_id)
    if destination_only and row.target_id != _actor_id(actor):
        raise PermissionDenied
    # Preflight has locked all participating users/request/participants and
    # confirmed current security state. Keep private owner revisions opaque.
    participants = list(row.participants.select_related("user").order_by("user_id"))
    source_ids = [p.user_id for p in participants if p.user_id != row.target_id]
    consent_epoch = salted_hmac(
        "makolo.merge.plan-consent-epoch.v2",
        json.dumps([(p.user_id, p.consented_at, p.consent_revision, p.consent_fingerprint)
                    for p in participants], default=str, separators=(",", ":")),
        algorithm="sha256",
    ).hexdigest()
    identity = identity_plan_observation(participants=participants)
    declaration_revision = identity_declaration_plan_observation(request=row, participants=participants)
    evidence_revision = identity_evidence_plan_observation(request=row, participants=participants)
    relation_revision = relation_plan_observation(request=row, participants=participants)
    bookmark_revision = bookmark_disposition_plan_observation(request=row, participants=participants)
    group_transfer_revision = group_transfer_plan_observation(request=row, participants=participants)
    interest_revision = private_interest_plan_observation(request=row, participants=participants)
    open_to_revision = private_open_to_plan_observation(request=row, participants=participants)
    mandate_revision = mandate_plan_observation(source_ids=source_ids, target_id=row.target_id)
    originals = _historical_preservations(source_ids)
    blockers = set(preflight["blockers"])
    if any(part["status"] == "owner_scope_cap_exceeded" for part in originals):
        blockers.add("historical_original_scope_incomplete")
    if not identity["individual_claim_scope_complete"]:
        blockers.add("identity_claim_scope_incomplete")
    if not interest_revision["scope_complete"]:
        blockers.add("private_interest_choice_scope_incomplete")
    if not open_to_revision["scope_complete"]:
        blockers.add("private_open_to_choice_scope_incomplete")
    if not mandate_revision["scope_complete"]:
        blockers.add("mandate_owner_scope_incomplete")
    if not evidence_revision["scope_complete"]:
        blockers.add("identity_evidence_scope_incomplete")
    if not bookmark_revision["scope_complete"]:
        blockers.add("bookmark_disposition_scope_incomplete")
    if not group_transfer_revision["scope_complete"]:
        blockers.add("group_transfer_scope_incomplete")
    plan = {
        "schema_version": PLAN_VERSION,
        "request_id": str(row.pk),
        "preflight_fingerprint": preflight["inventory_fingerprint"],
        "opaque_consent_epoch": consent_epoch,
        "private_interest_proposals": interest_revision,
        "private_open_to_proposals": open_to_revision,
        "mandate_owner_observation": mandate_revision,
        "identity_declaration_observation": declaration_revision,
        "identity_evidence_observation": evidence_revision,
        "relation_review_observation": relation_revision,
        "bookmark_disposition_observation": bookmark_revision,
        "group_transfer_observation": group_transfer_revision,
        "status": "partial_owner_review",
        "identity": {
            "retain_target_user_id": str(row.target_id),
            "target_identity_rewrite_authorized": False,
            "source_deactivation_authorized": False,
            **identity,
        },
        "immutable_originals": originals,
        "compatible_target_declarations": _personal_preservations(preflight["personal_collision_review"]),
        "unresolved_owner_decisions": sorted(blockers),
        "final_confirmation_available": False,
        "execution_available": False,
        "mutations": [],
    }
    plan["observation_fingerprint"] = salted_hmac(
        "makolo.merge.plan-observation.v14",
        json.dumps(plan, sort_keys=True, separators=(",", ":")),
        algorithm="sha256",
    ).hexdigest()
    return plan



@transaction.atomic
def record_merge_review_checkpoint(*, actor, request_id):
    """Durable advisory review by destination, not agreement to execute.

    Persist only a keyed digest and monotone version, never the private plan,
    source choices, identity claims or a final confirmation. The request lock
    held by build_merge_dry_run_plan serializes competing review submissions.
    """
    plan = build_merge_dry_run_plan(actor=actor, request_id=request_id)
    latest = AccountMergeReviewCheckpoint.objects.filter(
        request_id=plan["request_id"],
    ).order_by("-sequence").first()
    digest = plan["observation_fingerprint"]
    if latest and latest.schema_version == PLAN_VERSION and constant_time_compare(
        latest.observation_fingerprint, digest
    ):
        return latest
    return AccountMergeReviewCheckpoint.objects.create(
        request_id=plan["request_id"], sequence=latest.sequence + 1 if latest else 1,
        schema_version=PLAN_VERSION, observation_fingerprint=digest,
    )
