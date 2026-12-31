"""Participant's selective candidate evidence, not a relationship or sharing grant."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from trust.models import VerificationClaim, VerificationClaimType, VerificationDisclosure, VerificationStatus
from trust.services import request_verification

from .merge_consents import _uuid, locked_participant_preparation_scope
from .merge_identity_declarations import _scope
from .merge_interest_choices import _token
from .models import AccountMergeIdentityEvidenceChoice

MAX_CLAIMS = 256
FIELDS = ("id", "subject_profile", "claim_type", "status", "valid_from", "valid_until",
          "revoked_at", "reviewed_at", "updated_at", "disclosure")


def _own_claims(participant):
    return VerificationClaim.objects.filter(
        subject_profile_id=participant.user_id, claim_type=VerificationClaimType.PROFILE_IDENTITY,
    ).only(*FIELDS)


def _current(claim, at):
    return bool(claim and claim.status == VerificationStatus.VERIFIED
                and claim.revoked_at is None
                and (claim.valid_from is None or claim.valid_from <= at)
                and (claim.valid_until is None or claim.valid_until > at))


def _observation(request, participant, participants, claim, at):
    return _token("makolo.merge.identity-evidence.scope.v1", [
        _scope(request, participant, participants), claim.pk, claim.subject_profile_id,
        claim.claim_type, claim.status, claim.valid_from, claim.valid_until,
        claim.revoked_at, claim.reviewed_at, claim.updated_at, claim.disclosure, _current(claim, at),
    ])


def _projection(request, participant, participants, claim, at):
    observation = _observation(request, participant, participants, claim, at)
    latest = participant.identity_evidence_choices.filter(claim_id=claim.pk).order_by("-sequence").first()
    choice_current = bool(latest and constant_time_compare(latest.scope_fingerprint, observation))
    revision = _token("makolo.merge.identity-evidence.revision.v1", [
        observation, latest.pk if latest else None,
    ])
    return observation, latest, choice_current, revision


@transaction.atomic
def own_identity_evidence(*, actor, request_id):
    request, participant, _, participants = locked_participant_preparation_scope(
        actor=actor, request_id=request_id,
    )
    claims = list(_own_claims(participant).order_by("pk")[:MAX_CLAIMS + 1])
    if len(claims) > MAX_CLAIMS:
        raise ValidationError("Cette préparation doit être examinée par étapes.")
    at = timezone.now()
    result = []
    for claim in claims:
        if not _current(claim, at):
            continue
        _, latest, current, revision = _projection(request, participant, participants, claim, at)
        result.append({
            "claim_id": claim.pk,
            "reviewed_at": claim.reviewed_at,
            "valid_until": claim.valid_until,
            "revision": revision,
            "disposition": latest.disposition if current else None,
        })
    pending = any(c.status in (VerificationStatus.REQUESTED, VerificationStatus.UNDER_REVIEW) for c in claims)
    revision = _token("makolo.merge.identity-evidence.request.v1", [
        _scope(request, participant, participants),
        [(c.pk, c.updated_at, c.status, _current(c, at)) for c in claims],
    ])
    return {"claims": result, "individual_pending": pending, "request_revision": revision,
            "can_request_individual": not pending and not result}


@transaction.atomic
def request_own_individual_verification(*, actor, request_id, revision):
    # Reuse the locked scope and existing Trust owner's request semantics.
    request, _, owner, _ = locked_participant_preparation_scope(actor=actor, request_id=request_id)
    projection = own_identity_evidence(actor=owner, request_id=request.pk)
    if not isinstance(revision, str) or not constant_time_compare(projection["request_revision"], revision):
        raise ValidationError("La préparation a changé. Vérifiez les possibilités.")
    if not projection["can_request_individual"]:
        raise ValidationError("Une vérification individuelle est déjà disponible ou en cours.")
    claim = request_verification(
        actor=owner, subject_profile=owner, claim_type=VerificationClaimType.PROFILE_IDENTITY,
        disclosure=VerificationDisclosure.PRIVATE,
    )
    if claim.status not in (VerificationStatus.REQUESTED, VerificationStatus.UNDER_REVIEW):
        raise ValidationError("Vérifiez la situation de votre vérification individuelle.")
    return claim


@transaction.atomic
def record_identity_evidence_choice(*, actor, request_id, claim_id, revision, disposition):
    request, participant, _, participants = locked_participant_preparation_scope(
        actor=actor, request_id=request_id,
    )
    if not isinstance(disposition, str) or disposition not in {"offer", "withdraw"}:
        raise ValidationError("Proposition indisponible.")
    claim = _own_claims(participant).select_for_update(of=("self",)).filter(pk=_uuid(claim_id)).first()
    at = timezone.now()
    if claim is None or not _current(claim, at):
        raise PermissionDenied
    observation, latest, current, expected = _projection(request, participant, participants, claim, at)
    if not isinstance(revision, str) or not constant_time_compare(expected, revision):
        raise ValidationError("La préparation a changé. Vérifiez votre proposition.")
    if current and latest.disposition == disposition:
        return latest
    return AccountMergeIdentityEvidenceChoice.objects.create(
        participant=participant, claim_id=claim.pk, sequence=latest.sequence + 1 if latest else 1,
        scope_fingerprint=observation, disposition=disposition,
    )


def identity_evidence_plan_observation(*, request, participants):
    """Bounded private candidate references; no document or reviewer grants."""
    at = timezone.now()
    parts = []
    complete = True
    for participant in participants:
        ids = list(participant.identity_evidence_choices.order_by("claim_id")
                   .values_list("claim_id", flat=True).distinct()[:MAX_CLAIMS + 1])
        if len(ids) > MAX_CLAIMS:
            complete = False
            parts.append((participant.pk, "cap_exceeded"))
            continue
        for claim_id in ids:
            latest = participant.identity_evidence_choices.filter(claim_id=claim_id).order_by("-sequence").first()
            claim = _own_claims(participant).filter(pk=claim_id).first()
            observed = _observation(request, participant, participants, claim, at) if claim else None
            active = bool(_current(claim, at) and latest.disposition == "offer"
                          and constant_time_compare(latest.scope_fingerprint, observed))
            parts.append((participant.pk, claim_id, latest.pk, latest.sequence,
                          latest.scope_fingerprint, latest.disposition, observed, active))
    return {"scope_complete": complete,
            "opaque_revision": _token("makolo.merge.identity-evidence.plan.v1", parts)}
