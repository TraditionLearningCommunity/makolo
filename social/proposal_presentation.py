"""Review facts for a proposal already admitted by its owner selector.

No discovery, grants, decision or realization occurs in this projection.
"""
from .models import ActionProposalDirection


def proposal_decision_review(proposal):
    need = proposal.need
    if proposal.direction == ActionProposalDirection.OWNER_TO_CANDIDATE:
        sender = need.owner_display_name
    elif proposal.candidate_space_id:
        sender = proposal.candidate_space.name
    else:
        candidate = proposal.candidate_profile
        sender = (candidate.full_name or candidate.username) if candidate else ""
    effect = {
        "kind": "proposal_response",
        "accept_label": "L’acceptation enregistre votre accord.",
        "decline_label": "Le refus enregistre votre réponse sans accepter la proposition.",
    }
    # Activities owns the configured descriptive involvement. Its accepted
    # realization is conditional on precisely this existing owner record.
    config = getattr(need, "activity_involvement_config", None)
    if config is not None:
        label = config.function_label or config.get_function_kind_display()
        effect = {
            "kind": "activity_involvement",
            "function_kind": config.function_kind,
            "function_label": label,
            "visibility": config.result_visibility,
            "accept_label": (
                f"L’acceptation confirme la participation « {label} » "
                f"(visibilité : {config.get_result_visibility_display()}). "
                "Elle ne crée ni mandat ni droit d’accès."
            ),
            "decline_label": "Le refus enregistre votre réponse sans créer cette participation.",
        }
    return {
        "title": need.title,
        "description": need.description,
        "message": proposal.message,
        "sender_label": sender,
        "match_label": need.get_match_kind_display(),
        "needed_from": need.needed_from.isoformat() if need.needed_from else None,
        "needed_until": need.needed_until.isoformat() if need.needed_until else None,
        "expires_at": proposal.expires_at.isoformat() if proposal.expires_at else None,
        "effect": effect,
    }
