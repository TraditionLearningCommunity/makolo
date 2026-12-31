"""Versioned participant acknowledgment of a partial preparation, not final consent."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.crypto import constant_time_compare

from .merge_consents import locked_participant_preparation_scope
from .merge_interest_choices import _token
from .merge_plan import PLAN_VERSION, _build_current_observation
from .merge_preflight import EXECUTION_BLOCKERS
from .models import AccountMergePreparationAcknowledgement

# Fixed policy/implementation facts, not assertions about another account's
# actual holdings. Detailed owner inventory and dynamic blockers stay internal.
OWNER_READINESS = (
    ("identity", "Identité, comptes et confiance", "Les déclarations, preuves et examens disponibles ne déterminent pas encore toutes les continuités de compte."),
    ("authority", "Responsabilités et autorisations", "Les propriétaires doivent déterminer les continuités, restrictions et validations par portée."),
    ("patrimony", "Patrimoine et confidentialité", "Les références historiques sont protégées et certains choix sont possibles ; le traitement définitif de chaque objet reste à établir."),
    ("engagements", "Engagements, opérations et accès", "Les responsables des activités, démarches et droits doivent déterminer leurs dispositions exactes."),
    ("economic", "Contrats et obligations économiques", "Les originaux sont préservés ; aucune obligation, couverture, transaction ou somme n'est consolidée automatiquement."),
    ("references", "Références, sécurité et reprise", "Les affectations de références, sessions et reprise doivent être complètement qualifiées."),
)


def assess_final_readiness(plan):
    """Internal readiness required for any future final consent collection."""
    blockers = sorted(set(EXECUTION_BLOCKERS) | set(plan["unresolved_owner_decisions"]))
    # These gates are independent; current plans are deliberately partial.
    # Acknowledgments do not remove even the final confirmation gate because
    # they concern an advisory state, never the consequences of execution.
    return {
        "blockers": blockers,
        "owner_review_complete": False,
        "final_plan_available": False,
        "final_confirmation_available": False,
        "execution_available": False,
    }


def _current_review(*, actor, request_id):
    request, participant, _, participants = locked_participant_preparation_scope(actor=actor, request_id=request_id)
    checkpoint = request.review_checkpoints.order_by("-sequence").first()
    if checkpoint is None:
        raise ValidationError("Le compte à conserver doit d'abord examiner la préparation.")
    plan = _build_current_observation(actor=actor, request_id=request.pk)
    if checkpoint.schema_version != PLAN_VERSION or not constant_time_compare(
            checkpoint.observation_fingerprint, plan["observation_fingerprint"]):
        raise ValidationError("L'examen doit être actualisé par le compte à conserver.")
    latest = checkpoint.participant_acknowledgements.filter(participant=participant).order_by("-sequence").first()
    revision = _token("makolo.merge.preparation-ack.v1", [
        request.pk, checkpoint.pk, checkpoint.schema_version, checkpoint.observation_fingerprint,
        participant.pk, latest.pk if latest else None,
    ])
    return checkpoint, participant, participants, plan, latest, revision


@transaction.atomic
def own_preparation_review(*, actor, request_id):
    checkpoint, _, participants, plan, latest, revision = _current_review(actor=actor, request_id=request_id)
    readiness = assess_final_readiness(plan)
    # All participants already know the fixed request composition when the
    # web gate permits this view. No count, choice or identity of other
    # acknowledgments is exposed, only whether everyone has acknowledged.
    all_acknowledged = all(
        checkpoint.participant_acknowledgements.filter(participant=p)
        .order_by("-sequence").values_list("disposition", flat=True).first() == "acknowledge"
        for p in participants
    )
    return {
        "sequence": checkpoint.sequence, "schema_version": checkpoint.schema_version,
        "created_at": checkpoint.created_at, "revision": revision,
        "disposition": latest.disposition if latest else None,
        "all_acknowledged": all_acknowledged,
        "families": [{"label": label, "message": message} for _, label, message in OWNER_READINESS],
        "final_confirmation_available": readiness["final_confirmation_available"],
        "execution_available": readiness["execution_available"],
    }


@transaction.atomic
def record_preparation_acknowledgement(*, actor, request_id, revision, disposition):
    if disposition not in ("acknowledge", "withdraw"):
        raise ValidationError("Cette confirmation finale est indisponible.")
    checkpoint, participant, _, plan, latest, expected = _current_review(actor=actor, request_id=request_id)
    if not isinstance(revision, str) or not constant_time_compare(revision, expected):
        raise ValidationError("L'examen a changé. Consultez-le à nouveau.")
    # This is deliberately not a final-plan approval; do not consume it as one.
    assess_final_readiness(plan)
    if latest and latest.disposition == disposition:
        return latest
    return AccountMergePreparationAcknowledgement.objects.create(
        checkpoint=checkpoint, participant=participant, sequence=latest.sequence+1 if latest else 1,
        disposition=disposition,
    )
