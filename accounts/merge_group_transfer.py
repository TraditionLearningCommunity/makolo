"""Explicit bilateral personal Group transmission via the ordinary Group owner."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import AuthorityScope, Mandate, MandateStatus, RolePermission
from groups.community_services import can_view_community_group
from groups.models import Group, GroupStatus, GroupMembership, GroupMembershipStatus, GroupDiscoverability
from groups.services import transfer_personal_group_ownership

from .merge_consents import _uuid, locked_participant_preparation_scope, locked_source_preparation_scope
from .merge_identity_declarations import _scope
from .merge_interest_choices import _token
from .merge_ownership_handoff import _direct
from .models import (
    AccountMergeGroupTransferProposal, AccountMergeGroupTransferAcceptance, AccountMergeGroupTransferReceipt,
)

MAX_GROUPS = 256
MAX_AUTHORITY_ROWS = 256


def _group(group_id, *, lock=False):
    query = Group.objects.filter(pk=group_id, space__isnull=True)
    if lock:
        query = query.select_for_update(of=("self",))
    return query.first()


def _mandates(group, owner, *, lock=False):
    query = Mandate.objects.filter(group=group, profile=owner, scope_type=AuthorityScope.GROUP
                                  ).select_related("role").order_by("pk")
    if lock:
        query = query.select_for_update(of=("self", "role"))
    rows = list(query[:MAX_AUTHORITY_ROWS+1])
    if len(rows) > MAX_AUTHORITY_ROWS:
        raise ValidationError("Cette responsabilité doit être examinée séparément.")
    return rows


def _owner_mandate(rows, at):
    return next((m for m in rows if m.role.is_system and m.role.code == SystemRoleCode.GROUP_OWNER
                 and m.is_current(at)), None)


def _mandate_revision(rows, at, *, lock=False):
    links = RolePermission.objects.filter(role_id__in={m.role_id for m in rows}).select_related("permission").order_by("pk")
    if lock:
        links = links.select_for_update(of=("self", "permission"))
    links = list(links[:MAX_AUTHORITY_ROWS+1])
    if len(links) > MAX_AUTHORITY_ROWS:
        raise ValidationError("Cette responsabilité doit être examinée séparément.")
    return [[(m.pk, m.role_id, m.role.updated_at, m.role.is_active, m.status, m.valid_from,
              m.valid_until, m.revoked_at, m.updated_at, m.is_current(at)) for m in rows],
            [(link.pk, link.permission_id, link.permission.is_active, link.permission.updated_at) for link in links]]


def _source_state(request, source, participants, group, *, lock=False):
    if group is None or group.owner_profile_id != source.user_id or group.status != GroupStatus.ACTIVE:
        return None
    at = timezone.now()
    rows = _mandates(group, source.user, lock=lock)
    authority_revision = _mandate_revision(rows, at, lock=lock)
    owner_mandate = _owner_mandate(rows, at)
    if owner_mandate is None or not _direct(source.user, PermissionCode.GROUP_OWNERSHIP_MANAGE, group=group, at=at):
        return None
    if not can_view_community_group(source.user, group):
        return None
    fingerprint = _token("makolo.merge.group-transfer.source.v1", [
        _scope(request, source, participants), group.pk, group.owner_profile_id,
        group.status, group.name, group.visibility, group.discoverability, group.updated_at,
        authority_revision,
    ])
    latest = source.group_transfer_proposals.filter(group_id=group.pk).order_by("-sequence").first()
    current = bool(latest and constant_time_compare(latest.scope_fingerprint, fingerprint))
    revision = _token("makolo.merge.group-transfer.proposal.v1", [fingerprint, latest.pk if latest else None])
    return fingerprint, latest, current, revision, owner_mandate


def _target_state(request, participants, target, proposal, *, lock=False):
    source = next((p for p in participants if p.pk == proposal.participant_id and p.user_id != request.target_id), None)
    if source is None or proposal.disposition != "offer":
        return None
    group = _group(proposal.group_id, lock=lock)
    state = _source_state(request, source, participants, group, lock=lock)
    if state is None:
        return None
    source_fingerprint, latest, current, _, original_owner = state
    if not current or latest.pk != proposal.pk:
        return None
    # Existing target visibility is required even to display the limited offer.
    # No invitation, membership, private Group discovery or rights are inferred.
    at = timezone.now()
    rows = _mandates(group, target.user, lock=lock)
    authority_revision = _mandate_revision(rows, at, lock=lock)
    membership_rows = GroupMembership.objects.filter(group=group, profile_id=target.user_id)
    if lock:
        membership_rows = membership_rows.select_for_update(of=("self",))
    membership = list(membership_rows.values_list("pk", "status", "updated_at"))
    # Do not use platform/staff visibility or a pending invitation by itself.
    # The destination must already be admitted through an ordinary Group path.
    admitted = (_direct(target.user, PermissionCode.GROUP_VIEW, group=group, at=at)
                or any(row[1] == GroupMembershipStatus.ACTIVE for row in membership)
                or group.discoverability in (GroupDiscoverability.LISTED, GroupDiscoverability.UNLISTED))
    if not admitted or not can_view_community_group(target.user, group):
        return None
    if not _owner_mandate(rows, at) and any(m.role.is_system and m.role.code == SystemRoleCode.GROUP_OWNER for m in rows):
        # Do not use this Q07 bridge to renew/reactivate a formerly invalid owner.
        return None
    observation = _token("makolo.merge.group-transfer.target.v1", [
        _scope(request, target, participants), source_fingerprint, proposal.pk,
        authority_revision, membership,
    ])
    acceptance = proposal.acceptances.order_by("-sequence").first()
    revision = _token("makolo.merge.group-transfer.acceptance.v1", [observation, acceptance.pk if acceptance else None])
    return group, observation, acceptance, revision, original_owner


def _execution_revision(proposal, acceptance, observation):
    return _token("makolo.merge.group-transfer.execute.v1", [proposal.pk, acceptance.pk, observation])


def _current_proposals(participants, target_id):
    for source in participants:
        if source.user_id == target_id:
            continue
        ids = list(source.group_transfer_proposals.order_by("group_id").values_list("group_id", flat=True)
                   .distinct()[:MAX_GROUPS+1])
        if len(ids) > MAX_GROUPS:
            raise ValidationError("Cette préparation doit être examinée par étapes.")
        for group_id in ids:
            yield source.group_transfer_proposals.filter(group_id=group_id).order_by("-sequence").first()


@transaction.atomic
def own_group_transfer_proposals(*, actor, request_id):
    request, source, _, participants = locked_source_preparation_scope(actor=actor, request_id=request_id)
    target = next(p for p in participants if p.user_id == request.target_id)
    groups = list(Group.objects.filter(owner_profile_id=source.user_id, space__isnull=True,
                                      status=GroupStatus.ACTIVE).order_by("pk")[:MAX_GROUPS+1])
    if len(groups) > MAX_GROUPS:
        raise ValidationError("Cette préparation doit être examinée par étapes.")
    result = []
    for group in groups:
        state = _source_state(request, source, participants, group)
        if state is None:
            continue
        _, proposal, current, revision, _ = state
        entry = {"group_id":group.pk, "label":group.name, "revision":revision,
                 "disposition":proposal.disposition if current else None}
        if current and proposal.disposition == "offer":
            # Source sees a third-party decision only after target explicitly
            # expressed acceptance; never target-private visibility facts.
            target_state = _target_state(request, participants, target, proposal)
            if target_state:
                _, observation, accepted, _, _ = target_state
                if accepted and constant_time_compare(accepted.scope_fingerprint, observation):
                    entry["target_decision"] = accepted.disposition
                    if accepted.disposition == "accept":
                        entry.update(proposal_id=proposal.pk,
                            execution_revision=_execution_revision(proposal, accepted, observation))
        result.append(entry)
    return result


@transaction.atomic
def record_group_transfer_proposal(*, actor, request_id, group_id, revision, disposition):
    request, source, _, participants = locked_source_preparation_scope(actor=actor, request_id=request_id)
    if disposition not in ("offer", "withdraw"):
        raise ValidationError("Disposition indisponible.")
    state = _source_state(request, source, participants, _group(_uuid(group_id), lock=True), lock=True)
    if state is None:
        raise PermissionDenied
    fingerprint, latest, current, expected, _ = state
    if not isinstance(revision, str) or not constant_time_compare(expected, revision):
        raise ValidationError("La proposition a changé.")
    if current and latest.disposition == disposition:
        return latest
    return AccountMergeGroupTransferProposal.objects.create(
        participant=source, group_id=_uuid(group_id), sequence=latest.sequence+1 if latest else 1,
        disposition=disposition, scope_fingerprint=fingerprint,
    )


@transaction.atomic
def offered_group_transfers(*, actor, request_id):
    request, target, _, participants = locked_participant_preparation_scope(actor=actor, request_id=request_id)
    if target.user_id != request.target_id:
        raise PermissionDenied
    result = []
    for proposal in _current_proposals(participants, request.target_id):
        state = _target_state(request, participants, target, proposal)
        if state is None:
            continue
        group, observation, acceptance, revision, _ = state
        result.append({"proposal_id":proposal.pk, "label":group.name, "revision":revision,
                       "disposition":acceptance.disposition if acceptance and
                        constant_time_compare(observation, acceptance.scope_fingerprint) else None})
    return result


@transaction.atomic
def record_group_transfer_acceptance(*, actor, request_id, proposal_id, revision, disposition):
    request, target, _, participants = locked_participant_preparation_scope(actor=actor, request_id=request_id)
    if target.user_id != request.target_id:
        raise PermissionDenied
    if disposition not in ("accept", "decline"):
        raise ValidationError("Disposition indisponible.")
    proposal = AccountMergeGroupTransferProposal.objects.filter(pk=_uuid(proposal_id), participant__request=request).first()
    state = _target_state(request, participants, target, proposal, lock=True) if proposal else None
    if state is None:
        raise PermissionDenied
    _, observation, latest, expected, _ = state
    if not isinstance(revision, str) or not constant_time_compare(revision, expected):
        raise ValidationError("La proposition a changé.")
    if latest and constant_time_compare(latest.scope_fingerprint, observation) and latest.disposition == disposition:
        return latest
    return AccountMergeGroupTransferAcceptance.objects.create(
        proposal=proposal, sequence=latest.sequence+1 if latest else 1,
        disposition=disposition, scope_fingerprint=observation,
    )


@transaction.atomic
def confirm_group_transmission(*, actor, request_id, proposal_id, revision):
    request, source, owner, participants = locked_source_preparation_scope(actor=actor, request_id=request_id)
    proposal = source.group_transfer_proposals.filter(pk=_uuid(proposal_id)).first()
    if proposal is None:
        raise PermissionDenied
    # Historical idempotent receipt; never repeat the domain mutation or claim
    # present-day authority once an ordinary operation has completed.
    receipt = AccountMergeGroupTransferReceipt.objects.filter(acceptance__proposal=proposal).first()
    if receipt:
        if isinstance(revision, str) and constant_time_compare(receipt.execution_revision, revision):
            return receipt
        raise ValidationError("Cette transmission est déjà enregistrée.")
    target = next(p for p in participants if p.user_id == request.target_id)
    state = _target_state(request, participants, target, proposal, lock=True)
    if state is None:
        raise PermissionDenied
    group, observation, acceptance, _, original_owner = state
    if not acceptance or acceptance.disposition != "accept" or not constant_time_compare(acceptance.scope_fingerprint, observation):
        raise ValidationError("Le compte destinataire doit accepter cette proposition.")
    expected = _execution_revision(proposal, acceptance, observation)
    if not isinstance(revision, str) or not constant_time_compare(revision, expected):
        raise ValidationError("La proposition a changé.")
    transferred = transfer_personal_group_ownership(actor=owner, group=group, new_owner=target.user)
    transferred.refresh_from_db()
    destination = _owner_mandate(_mandates(transferred, target.user), timezone.now())
    original_owner.refresh_from_db()
    if (transferred.owner_profile_id != target.user_id or destination is None
            or original_owner.status != MandateStatus.REVOKED or original_owner.revoked_at is None
            or original_owner.is_current()):
        raise ValidationError("La transmission n'a pas pu être confirmée.")
    return AccountMergeGroupTransferReceipt.objects.create(
        acceptance=acceptance, execution_revision=expected, original_owner_mandate_id=original_owner.pk,
        destination_owner_mandate_id=destination.pk,
    )


@transaction.atomic
def own_group_transfer_receipts(*, actor, request_id):
    request, participant, _, _ = locked_participant_preparation_scope(actor=actor, request_id=request_id)
    receipts = AccountMergeGroupTransferReceipt.objects.filter(acceptance__proposal__participant__request=request)
    if participant.user_id != request.target_id:
        receipts = receipts.filter(acceptance__proposal__participant=participant)
    rows = list(receipts.order_by("-created_at", "pk").values("created_at")[:MAX_GROUPS+1])
    if len(rows) > MAX_GROUPS:
        raise ValidationError("Les reçus doivent être consultés par étapes.")
    return rows


def group_transfer_plan_observation(*, request, participants):
    parts = []
    complete = True
    target = next(p for p in participants if p.user_id == request.target_id)
    try:
        for proposal in _current_proposals(participants, request.target_id):
            state = _target_state(request, participants, target, proposal)
            latest = proposal.acceptances.order_by("-sequence").first()
            receipt = AccountMergeGroupTransferReceipt.objects.filter(acceptance__proposal=proposal).first()
            parts.append((proposal.pk, proposal.scope_fingerprint, proposal.disposition,
                          state[1] if state else None, latest.pk if latest else None,
                          latest.disposition if latest else None, latest.scope_fingerprint if latest else None,
                          receipt.pk if receipt else None))
    except ValidationError:
        complete = False
        parts = []
    return {"scope_complete":complete, "opaque_revision":_token("makolo.merge.group-transfer.plan.v1", parts)}
