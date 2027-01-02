"""Reviewed creation of new content in a canonical unpublished offer."""
from django.db import transaction

from .catalog_creation import _reason
from .catalog_draft_edit import _reviewed_draft
from .eligibility_models import EntitlementRequirement, PlanRequirement
from .models import FeatureDefinition, PlanBenefit, PlanEntitlement
from .services import CatalogTransitionError

BENEFIT_FIELDS = ("title", "description", "icon", "position", "is_highlighted")
REQUIREMENT_FIELDS = (
    "key", "title", "description", "mode", "evaluator_key", "config",
    "is_mandatory", "position", "disclosure",
)
PLAN_REQUIREMENT_FIELDS = REQUIREMENT_FIELDS + ("phase", "failure_policy", "grace_period_days")


@transaction.atomic
def add_draft_catalog_content(*, actor, version_id, kind, values, expected_revision, reason,
                              entitlement_id=None):
    from operations.services import audit_action

    version = _reviewed_draft(actor=actor, version_id=version_id, expected_revision=expected_revision)
    reason = _reason(reason)
    if kind == "benefit" and set(values) == set(BENEFIT_FIELDS):
        target = PlanBenefit(plan_version=version, **values)
        scope = "plan_benefit"
    elif kind == "entitlement" and set(values) == {"feature", "value"}:
        feature = FeatureDefinition.objects.get(pk=values["feature"].pk)
        target = PlanEntitlement(plan_version=version, feature=feature, value=values["value"])
        scope = "plan_entitlement"
    elif kind == "plan_requirement" and set(values) == set(PLAN_REQUIREMENT_FIELDS):
        target = PlanRequirement(plan_version=version, **values)
        scope = "plan_requirement"
    elif kind == "entitlement_requirement" and set(values) == set(REQUIREMENT_FIELDS):
        entry = PlanEntitlement.objects.select_for_update().get(pk=entitlement_id, plan_version=version)
        target = EntitlementRequirement(plan_entitlement=entry, **values)
        scope = "entitlement_requirement"
    else:
        raise CatalogTransitionError("Ce contenu de brouillon n’est pas admis.")
    # Canonical model validation includes type, subject, evaluator and uniqueness.
    target.save()
    snapshot = {key: getattr(target, key) for key in values if key != "feature"}
    if kind == "entitlement":
        snapshot["feature"] = target.feature.code
    if kind == "entitlement_requirement":
        snapshot["entitlement_id"] = str(entry.pk)
    audit_action(actor=actor, action=f"subscription.{kind}.added",
        target_type=scope, target_id=target.pk, summary="Contenu ajouté au brouillon",
        after=snapshot, metadata={"reason": reason, "plan_version_id": str(version.pk)})
    return target
