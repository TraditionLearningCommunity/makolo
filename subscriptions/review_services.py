from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from requirements.contracts import RequirementAssessmentState, RequirementMode

from .authorization import require_subscription_review_permission
from .transition_models import (OPEN_TRANSITION_STATUSES, SubscriptionRequirementAssessment,
                                SubscriptionTransition, transition_deadline_reached)
from .transition_services import record_transition_requirement_decision


def pending_platform_reviews(*, actor, at=None):
    """Reviewable owner assessments; reading never advances an expired transition."""
    require_subscription_review_permission(actor)
    at = timezone.now() if at is None else at
    return SubscriptionRequirementAssessment.objects.filter(
        transition__status__in=OPEN_TRANSITION_STATUSES,
        plan_requirement__mode=RequirementMode.REVIEW,
        state__in=[RequirementAssessmentState.UNASSESSED, RequirementAssessmentState.PENDING],
    ).filter(Q(transition__expires_at__isnull=True) | Q(transition__expires_at__gt=at))


@transaction.atomic
def review_subscription_requirement(*, actor, assessment_id, state, reason_code, note=""):
    """Record a platform-authorized human review with serialization.

    Only pending/unassessed review-mode assessments can receive a decision. The row
    lock makes concurrent reviewers observe the first committed decision instead of
    silently overwriting it.
    """
    require_subscription_review_permission(actor)
    # Same transition-before-assessment order as owner reevaluation.
    transition_id = SubscriptionRequirementAssessment.objects.values_list("transition_id", flat=True).get(pk=assessment_id)
    transition = SubscriptionTransition.objects.select_for_update(of=("self",)).get(pk=transition_id)
    assessment = (
        SubscriptionRequirementAssessment.objects.select_for_update(of=("self",))
        .select_related("plan_requirement")
        .get(pk=assessment_id, transition_id=transition.pk)
    )
    require_subscription_review_permission(actor)
    if transition.status not in OPEN_TRANSITION_STATUSES:
        raise ValidationError("Cette transition n'est plus ouverte à un examen.")
    if transition_deadline_reached(transition, at=timezone.now()):
        raise ValidationError("Cette transition a dépassé son échéance ; aucun examen ne peut être enregistré.")
    if assessment.plan_requirement.mode != RequirementMode.REVIEW:
        raise ValidationError("Cet Assessment n'est pas une review humaine.")
    if assessment.state not in {RequirementAssessmentState.UNASSESSED, RequirementAssessmentState.PENDING}:
        raise ValidationError("Cette review a déjà reçu une décision terminale.")
    if state not in {
        RequirementAssessmentState.SATISFIED,
        RequirementAssessmentState.UNSATISFIED,
        RequirementAssessmentState.NOT_APPLICABLE,
    }:
        raise ValidationError("Décision de review invalide.")
    return record_transition_requirement_decision(
        assessment=assessment,
        state=state,
        actor=actor,
        reason_code=reason_code,
        note=note,
    )
