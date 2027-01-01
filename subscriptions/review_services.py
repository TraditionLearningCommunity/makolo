from __future__ import annotations

import hashlib
import json

from django.core.serializers.json import DjangoJSONEncoder
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from authorization.constants import PermissionCode
from authorization.services import can
from requirements.contracts import RequirementAssessmentState, RequirementMode

from .authorization import get_subscription_for_actor, require_subscription_review_permission
from .transition_models import (OPEN_TRANSITION_STATUSES, SubscriptionRequirementAssessment,
                                SubscriptionRequirementAssessmentEvent, SubscriptionTransition,
                                transition_deadline_reached)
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



def review_decisions_for_subscription(*, actor, subscription_id):
    """Exact terminal REVIEW events within a support dossier already visible.

    The review queue's authority alone does not grant a general history or
    Subscription access. Keep the same two distinct permissions as support.
    """
    require_subscription_review_permission(actor)
    if not any(can(actor, code) for code in (
        PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW, PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE,
    )):
        raise PermissionDenied("Autorité de support Subscription requise.")
    subscription = get_subscription_for_actor(actor, subscription_id)
    return SubscriptionRequirementAssessmentEvent.objects.filter(
        assessment__transition__subscription=subscription,
        assessment__plan_requirement__mode=RequirementMode.REVIEW,
        previous_state__in=[RequirementAssessmentState.UNASSESSED, RequirementAssessmentState.PENDING],
        state__in=[RequirementAssessmentState.SATISFIED, RequirementAssessmentState.UNSATISFIED,
                   RequirementAssessmentState.NOT_APPLICABLE],
    ).select_related(
        "assessment__plan_requirement", "assessment__transition__target_plan_version", "assessed_by",
    ).only(
        "id", "state", "occurred_at",
        "assessment__id", "assessment__plan_requirement__id", "assessment__plan_requirement__title",
        "assessment__transition__id", "assessment__transition__target_plan_version__id",
        "assessment__transition__target_plan_version__name",
        "assessment__transition__target_plan_version__version", "assessed_by__id", "assessed_by__username",
    ).order_by("-occurred_at", "-pk")


def platform_review_revision(*, actor, assessment, transition=None):
    """Fingerprint the precise pending assessment and its owner transition."""
    transition = transition or assessment.transition
    payload = [actor.pk, assessment.pk, assessment.state, assessment.updated_at.isoformat(),
               assessment.plan_requirement_id, transition.pk, transition.status,
               transition.updated_at.isoformat(), transition.expires_at.isoformat() if transition.expires_at else None,
               transition.target_plan_version_id,
               transition.subscription_id]
    return hashlib.sha256(json.dumps(payload, cls=DjangoJSONEncoder).encode()).hexdigest()


@transaction.atomic
def review_subscription_requirement(*, actor, assessment_id, state, reason_code, note="", expected_revision=None):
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
    if expected_revision is not None and (
        not expected_revision or expected_revision != platform_review_revision(actor=actor,
            assessment=assessment, transition=transition)
    ):
        raise ValidationError("Cet examen ou sa demande a changé. Relisez la situation avant de décider.")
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
