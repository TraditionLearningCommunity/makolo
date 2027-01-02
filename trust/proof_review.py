"""Reviewed operator revocation of the exact Trust-owned proof."""
import hashlib

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Proof, ProofStatus
from .services import _require_platform_reviewer, revoke_proof


def proof_revocation_revision(*, actor, proof):
    _require_platform_reviewer(actor)
    # An observational fingerprint, not an authority or a new domain fact.
    fields = (actor.pk, proof.pk, proof.status, proof.updated_at.isoformat(), proof.proof_type,
              proof.issued_at.isoformat(), proof.subject_profile_id, proof.journey_id,
              proof.occurrence_id, proof.is_public)
    return hashlib.sha256("|".join(map(str, fields)).encode()).hexdigest()


@transaction.atomic
def revoke_reviewed_proof(*, actor, proof_id, reason, expected_revision, confirmed):
    """Recheck the exact owner attestation and keep the decision/audit atomic."""
    from operations.services import audit_action

    _require_platform_reviewer(actor)
    reason = (reason or "").strip()
    if (not confirmed or not expected_revision or not reason
            or len(reason) > Proof._meta.get_field("revoke_reason").max_length):
        raise ValidationError("Relisez l’attestation, indiquez la raison et confirmez la révocation.")
    proof = Proof.objects.select_for_update(of=("self",)).order_by().get(pk=proof_id)
    _require_platform_reviewer(actor)
    if proof.status != ProofStatus.ACTIVE or proof_revocation_revision(actor=actor, proof=proof) != expected_revision:
        raise ValidationError("L’attestation a changé depuis votre lecture ou a déjà été révoquée.")
    before = proof.status
    changed = revoke_proof(proof=proof, actor=actor, reason=reason)
    audit_action(actor=actor, action="platform.trust.proof.revoke", target_type="trust_proof",
                 target_id=changed.pk, summary="Attestation révoquée après examen",
                 before={"status": before}, after={"status": changed.status},
                 # The owner Proof already retains the reason and actor; do not
                 # duplicate a potentially private reason in the general log.
                 metadata={"reason_recorded_on_proof": True})
    return changed
