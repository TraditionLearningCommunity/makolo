"""Explicit participant declarations, not identity verification or owner authority."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.crypto import constant_time_compare

from .merge_consents import locked_participant_preparation_scope
from .merge_interest_choices import _token
from .models import AccountMergeIdentityDeclaration

CHOICES = {"declare_common", "request_review", "withhold"}


def _scope(request, participant, participants):
    return _token("makolo.merge.identity-declaration.scope.v1", [
        request.pk, request.target_id, request.expires_at, participant.pk,
        [(p.user_id, p.consented_at, p.consent_revision, p.consent_fingerprint)
         for p in participants],
    ])


def _current(request, participant, participants):
    fingerprint = _scope(request, participant, participants)
    latest = participant.identity_declarations.order_by("-sequence").first()
    current = bool(latest and constant_time_compare(latest.scope_fingerprint, fingerprint))
    return fingerprint, latest, current


def _revision(fingerprint, latest):
    return _token("makolo.merge.identity-declaration.revision.v1", [
        fingerprint, latest.pk if latest else None,
    ])


@transaction.atomic
def own_identity_declaration(*, actor, request_id):
    request, participant, _, participants = locked_participant_preparation_scope(
        actor=actor, request_id=request_id,
    )
    fingerprint, latest, current = _current(request, participant, participants)
    return {"revision": _revision(fingerprint, latest),
            "disposition": latest.disposition if current else None}


@transaction.atomic
def record_identity_declaration(*, actor, request_id, revision, disposition):
    request, participant, _, participants = locked_participant_preparation_scope(
        actor=actor, request_id=request_id,
    )
    if not isinstance(disposition, str) or disposition not in CHOICES:
        raise ValidationError("Déclaration indisponible.")
    fingerprint, latest, current = _current(request, participant, participants)
    if not isinstance(revision, str) or not constant_time_compare(_revision(fingerprint, latest), revision):
        raise ValidationError("La préparation a changé. Vérifiez votre déclaration.")
    if current and latest.disposition == disposition:
        return latest
    return AccountMergeIdentityDeclaration.objects.create(
        participant=participant, sequence=latest.sequence + 1 if latest else 1,
        scope_fingerprint=fingerprint, disposition=disposition,
    )


def identity_declaration_plan_observation(*, request, participants):
    """Private row facts bound opaquely. Never conclude identity equivalence."""
    parts = []
    for participant in participants:
        fingerprint, latest, current = _current(request, participant, participants)
        parts.append((participant.pk, fingerprint, latest.pk if latest else None,
                      latest.sequence if latest else None, latest.disposition if latest else None,
                      current))
    return {"opaque_revision": _token("makolo.merge.identity-declaration.observation.v1", parts)}
