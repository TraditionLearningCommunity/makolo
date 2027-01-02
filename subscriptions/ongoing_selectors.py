"""Current contractual ongoing population and read-only disclosed owner observations."""
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import OuterRef, Q, Subquery
from django.utils import timezone

from authorization.constants import PermissionCode
from authorization.services import can
from requirements.contracts import RequirementAssessmentState, RequirementMode
from .authorization import get_subscription_for_actor
from .contracts import RequirementDisclosure, RequirementPhase, SubscriptionItemStatus, SubscriptionStatus
from .eligibility import requirement_public_description
from .eligibility_models import PlanRequirement
from .ongoing_models import SubscriptionOngoingRequirementState
from .runtime_models import SubscriptionItem


def active_ongoing_items(subscription, *, at):
    return SubscriptionItem.objects.filter(
        subscription=subscription, status=SubscriptionItemStatus.ACTIVE, starts_at__lte=at,
    ).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=at))


def active_ongoing_requirements(subscription, *, at):
    return PlanRequirement.objects.filter(
        plan_version_id__in=active_ongoing_items(subscription, at=at).values_list("plan_version_id", flat=True),
        phase=RequirementPhase.ONGOING, mode=RequirementMode.AUTOMATIC,
    ).order_by("plan_version_id", "position", "id")


STATUS_LABELS = {
    RequirementAssessmentState.UNASSESSED: "Non évaluée",
    RequirementAssessmentState.PENDING: "En attente",
    RequirementAssessmentState.SATISFIED: "Satisfaite",
    RequirementAssessmentState.UNSATISFIED: "Non satisfaite",
    RequirementAssessmentState.NOT_APPLICABLE: "Non applicable",
}


def operator_ongoing_observation(*, actor, subscription_id, page=None, at=None):
    if not any(can(actor, code) for code in (
        PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW, PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE,
    )):
        raise PermissionDenied("Autorité de support Subscription requise.")
    subscription = get_subscription_for_actor(actor, subscription_id,
        manage=not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW))
    at = at or timezone.now()
    requirements = active_ongoing_requirements(subscription, at=at)
    if subscription.status == SubscriptionStatus.CLOSED:
        requirements = requirements.none()
    # Exclude INTERNAL before counting or pagination. No reason_code,
    # evaluator, config, identity, proof, or hidden requirement is selected.
    requirements = requirements.filter(disclosure__in=(RequirementDisclosure.VISIBLE, RequirementDisclosure.GENERIC))
    state = SubscriptionOngoingRequirementState.objects.filter(
        subscription=subscription, plan_requirement_id=OuterRef("pk"),
    )
    latest_item = active_ongoing_items(subscription, at=at).filter(
        plan_version_id=OuterRef("plan_version_id"),
    ).order_by("-starts_at", "pk")
    requirements = requirements.annotate(
        observed_state=Subquery(state.values("state")[:1]),
        observed_at=Subquery(state.values("last_evaluated_at")[:1]),
        attachment_started_at=Subquery(latest_item.values("starts_at")[:1]),
    ).select_related("plan_version").only(
        "title", "description", "disclosure", "plan_version__name", "plan_version__version",
    )
    result = Paginator(requirements, 20).get_page(page)
    rows = []
    for requirement in result:
        label, _ = requirement_public_description(requirement)
        observed_at = requirement.observed_at
        prior_attachment = bool(observed_at is not None and requirement.attachment_started_at is not None
                                and observed_at < requirement.attachment_started_at)
        state_label = STATUS_LABELS.get(requirement.observed_state, "Non évaluée" if observed_at is None else "État non établi")
        if prior_attachment:
            state_label = "Observation antérieure au rattachement actuel"
        rows.append({
            "label": label,
            "offer": requirement.plan_version.name if requirement.disclosure == RequirementDisclosure.VISIBLE else None,
            "version": requirement.plan_version.version if requirement.disclosure == RequirementDisclosure.VISIBLE else None,
            "state_label": state_label,
            "observed_at": observed_at,
        })
    result.object_list = rows
    return {"ongoing_page": result, "ongoing_observed_at": at}
