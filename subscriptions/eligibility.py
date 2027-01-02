from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from organizations.models import Organization
from requirements.contracts import RequirementAssessmentState, RequirementEvaluationResult, RequirementMode
from requirements.registry import RequirementConfigurationError, RequirementRegistryError, registry

from .contracts import (
    AcquisitionMode,
    CatalogVisibility,
    PlanEligibilityStatus,
    PlanVersionStatus,
    RequirementDisclosure,
    RequirementFailurePolicy,
    RequirementPhase,
    SubscriptionItemStatus,
    SubscriptionSubjectType,
)
from .eligibility_models import EntitlementRequirement, PlanRequirement
from .models import PlanEntitlement, PlanVersion
from .runtime_models import SubscriptionItem
from .selectors import get_subscription_for_subject


class EligibilityConfigurationError(ValidationError):
    pass


@dataclass(frozen=True)
class RequirementProjection:
    key: str
    state: str
    reason_code: str
    title: str | None = None
    detail: str | None = None
    actual_value: Any = None
    expected_value: Any = None


@dataclass(frozen=True)
class PlanEligibilityResult:
    plan_version_id: str
    status: str
    requirements: tuple[RequirementProjection, ...]
    reason_codes: tuple[str, ...]
    evaluated_at: Any


def _subject_type(subject):
    User = get_user_model()
    if isinstance(subject, User):
        return SubscriptionSubjectType.PROFILE
    if isinstance(subject, Organization):
        return SubscriptionSubjectType.SPACE
    raise EligibilityConfigurationError("Eligibility exige un Profile ou un Space canonique.")


def _evaluate_requirement(requirement, subject):
    if requirement.mode != RequirementMode.AUTOMATIC:
        return RequirementEvaluationResult(
            state=RequirementAssessmentState.PENDING,
            reason_code=f"requirement.{requirement.mode}.pending",
            retryable=True,
        )
    try:
        return registry.evaluate(requirement.evaluator_key, subject=subject, config=requirement.config)
    except (RequirementRegistryError, RequirementConfigurationError, ValueError) as exc:
        raise EligibilityConfigurationError(f"Requirement catalogue invalide: {requirement.key}: {exc}") from exc


def requirement_public_description(requirement):
    """The catalogue-facing description, independent of any subject evaluation."""
    if requirement.disclosure == RequirementDisclosure.INTERNAL:
        return None, None
    if requirement.disclosure == RequirementDisclosure.GENERIC:
        return "Condition requise", None
    return requirement.title, requirement.description or None


def _projection(requirement, result):
    title, detail = requirement_public_description(requirement)
    if requirement.disclosure == RequirementDisclosure.INTERNAL:
        return RequirementProjection(key=requirement.key, state=result.state, reason_code="requirement.internal")
    if requirement.disclosure == RequirementDisclosure.GENERIC:
        return RequirementProjection(
            key=requirement.key,
            state=result.state,
            reason_code="requirement.condition",
            title=title,
        )
    return RequirementProjection(
        key=requirement.key,
        state=result.state,
        reason_code=result.reason_code,
        title=title,
        detail=detail,
        actual_value=result.actual_value,
        expected_value=result.expected_value,
    )


def _acquisition_requirements(version):
    cache = getattr(version, "_prefetched_objects_cache", {})
    if "requirements" in cache:
        return sorted(
            (item for item in cache["requirements"] if item.phase == RequirementPhase.ACQUISITION),
            key=lambda item: (item.position, item.key),
        )
    return list(
        PlanRequirement.objects.filter(
            plan_version=version,
            phase=RequirementPhase.ACQUISITION,
        ).order_by("position", "key")
    )


def _resolve_version(plan_version):
    if not isinstance(plan_version, PlanVersion):
        return PlanVersion.objects.select_related("plan").get(pk=plan_version)
    if plan_version.status == PlanVersionStatus.DRAFT:
        return PlanVersion.objects.select_related("plan").get(pk=plan_version.pk)
    return plan_version


def resolve_plan_eligibility(subject, plan_version, *, self_service=True, at=None):
    at = at or timezone.now()
    version = _resolve_version(plan_version)

    if version.status != PlanVersionStatus.PUBLISHED:
        raise EligibilityConfigurationError("Eligibility exige une PlanVersion publiée précise.")
    if version.plan.subject_type != _subject_type(subject):
        raise EligibilityConfigurationError("Le type de sujet ne correspond pas au Plan évalué.")
    if version.catalog_visibility == CatalogVisibility.INTERNAL:
        return PlanEligibilityResult(str(version.pk), PlanEligibilityStatus.HIDDEN, (), ("catalog.internal",), at)
    if self_service and version.acquisition_mode == AcquisitionMode.STAFF_ONLY:
        return PlanEligibilityResult(str(version.pk), PlanEligibilityStatus.HIDDEN, (), ("catalog.staff_only",), at)

    projections = []
    reason_codes = []
    has_block = False
    has_deny = False
    for requirement in _acquisition_requirements(version):
        result = _evaluate_requirement(requirement, subject)
        projections.append(_projection(requirement, result))
        if not requirement.is_mandatory or result.state in {
            RequirementAssessmentState.SATISFIED,
            RequirementAssessmentState.NOT_APPLICABLE,
        }:
            continue
        reason_codes.append(result.reason_code)
        if requirement.failure_policy == RequirementFailurePolicy.DENY:
            has_deny = True
        elif requirement.failure_policy == RequirementFailurePolicy.BLOCK:
            has_block = True

    if has_deny:
        status = PlanEligibilityStatus.NOT_ELIGIBLE
    elif has_block:
        status = PlanEligibilityStatus.CONDITIONALLY_AVAILABLE
    else:
        status = PlanEligibilityStatus.AVAILABLE
    return PlanEligibilityResult(str(version.pk), status, tuple(projections), tuple(reason_codes), at)


def eligible_plan_versions(subject, *, include_unlisted=False, self_service=True):
    subject_type = _subject_type(subject)
    qs = (
        PlanVersion.objects.filter(status=PlanVersionStatus.PUBLISHED, plan__subject_type=subject_type)
        .select_related("plan")
        .prefetch_related("requirements")
    )
    if not include_unlisted:
        qs = qs.filter(catalog_visibility=CatalogVisibility.PUBLIC)
    return tuple(resolve_plan_eligibility(subject, version, self_service=self_service) for version in qs)


def evaluate_subscription_requirements(subscription, *, phase=RequirementPhase.ONGOING, at=None):
    at = at or timezone.now()
    items = SubscriptionItem.objects.filter(
        subscription=subscription,
        status=SubscriptionItemStatus.ACTIVE,
        starts_at__lte=at,
    ).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=at))
    requirements = PlanRequirement.objects.filter(
        plan_version_id__in=items.values("plan_version_id"),
        phase=phase,
    ).select_related("plan_version__plan").order_by("plan_version_id", "position", "key")
    subject = subscription.profile or subscription.space
    return tuple((requirement, _evaluate_requirement(requirement, subject)) for requirement in requirements)


@dataclass(frozen=True)
class EntitlementRequirementBlock:
    reason_code: str
    public_label: str | None
    public_detail: str | None


def entitlement_requirement_block_details(subject, feature_codes, *, at=None, subscription=None):
    """Return the first unsatisfied mandatory EntitlementRequirement per Feature.

    The lookup is deliberately batched so a product page does not execute a fresh
    SubscriptionItem/PlanEntitlement/Requirement query for every Feature.
    """
    at = at or timezone.now()
    codes = tuple(feature_codes)
    if not codes:
        return {}
    subscription = subscription or get_subscription_for_subject(subject)
    if subscription is None:
        return {}
    active_versions = SubscriptionItem.objects.filter(
        subscription=subscription,
        status=SubscriptionItemStatus.ACTIVE,
        starts_at__lte=at,
    ).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=at)).values("plan_version_id")
    requirements = (
        EntitlementRequirement.objects.filter(
            plan_entitlement__plan_version_id__in=active_versions,
            plan_entitlement__feature__code__in=codes,
            is_mandatory=True,
        )
        .select_related("plan_entitlement__feature")
        .order_by("plan_entitlement__feature__code", "position", "key")
    )
    blocked = {}
    for requirement in requirements:
        code = requirement.plan_entitlement.feature.code
        if code in blocked:
            continue
        result = _evaluate_requirement(requirement, subject)
        if result.state not in {
            RequirementAssessmentState.SATISFIED,
            RequirementAssessmentState.NOT_APPLICABLE,
        }:
            label, detail = requirement_public_description(requirement)
            blocked[code] = EntitlementRequirementBlock(result.reason_code, label, detail)
    return blocked


def entitlement_requirement_blocks(subject, feature_codes, *, at=None, subscription=None):
    """Preserve the existing internal reason-code lookup contract."""
    return {
        code: block.reason_code
        for code, block in entitlement_requirement_block_details(
            subject, feature_codes, at=at, subscription=subscription,
        ).items()
    }


def entitlement_requirement_block(subject, feature_code, *, at=None):
    return entitlement_requirement_blocks(subject, (feature_code,), at=at).get(feature_code)
