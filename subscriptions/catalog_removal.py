"""Reviewed removal of existing unpublished catalogue content only."""
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models.deletion import ProtectedError

from authorization.constants import PermissionCode
from authorization.services import can
from operations.services import audit_action

from .contracts import PlanVersionStatus
from .eligibility_models import EntitlementRequirement, PlanRequirement
from .models import PlanBenefit, PlanEntitlement, PlanVersion, SubscriptionPlan
from .services import CatalogTransitionError, catalog_revision


def _locked_draft(*, actor, version_id):
    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("Autorité de gestion du catalogue requise.")
    version = PlanVersion.objects.select_for_update().get(pk=version_id)
    plan = SubscriptionPlan.objects.select_for_update().get(pk=version.plan_id)
    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("L’autorité de gestion du catalogue a changé.")
    if version.status != PlanVersionStatus.DRAFT:
        raise CatalogTransitionError("Une version historique ne peut pas être modifiée.")
    return version, plan


def _target(*, version, kind, object_id, entitlement_id=None):
    conditions = []
    if kind == "benefit":
        target = PlanBenefit.objects.select_for_update().get(pk=object_id, plan_version=version)
        label = target.title
        scope = "plan_benefit"
        snapshot = {"id": str(target.pk), "title": target.title}
    elif kind == "entitlement":
        target = PlanEntitlement.objects.select_for_update().get(pk=object_id, plan_version=version)
        label = target.feature.name
        scope = "plan_entitlement"
        conditions = list(target.requirements.select_for_update().order_by("position", "pk").values("pk", "title"))
        snapshot = {"id": str(target.pk), "feature": target.feature.code,
                    "condition_ids": [str(row["pk"]) for row in conditions]}
    elif kind == "plan_requirement":
        target = PlanRequirement.objects.select_for_update().get(pk=object_id, plan_version=version)
        label = target.title
        scope = "plan_requirement"
        snapshot = {"id": str(target.pk), "key": target.key, "title": target.title}
    elif kind == "entitlement_requirement":
        entry = PlanEntitlement.objects.select_for_update().get(pk=entitlement_id, plan_version=version)
        target = EntitlementRequirement.objects.select_for_update().get(pk=object_id, plan_entitlement=entry)
        label = target.title
        scope = "entitlement_requirement"
        snapshot = {"id": str(target.pk), "key": target.key, "title": target.title,
                    "entitlement_id": str(entry.pk)}
    else:
        raise CatalogTransitionError("Ce contenu de brouillon ne peut pas être retiré.")
    return target, {
        "label": label, "scope": scope, "before": snapshot,
        "condition_labels": [row["title"] for row in conditions],
    }


@transaction.atomic
def draft_content_removal_review(*, actor, version_id, kind, object_id, entitlement_id=None):
    version, plan = _locked_draft(actor=actor, version_id=version_id)
    _, review = _target(version=version, kind=kind, object_id=object_id, entitlement_id=entitlement_id)
    return {**review, "version": version, "expected_revision": catalog_revision(version, plan=plan)}


@transaction.atomic
def remove_draft_catalog_content(*, actor, version_id, kind, object_id, entitlement_id=None,
                                 expected_revision, reason, confirmed):
    version, plan = _locked_draft(actor=actor, version_id=version_id)
    reason = (reason or "").strip()
    if confirmed is not True or not reason or len(reason) > 500 or not expected_revision:
        raise CatalogTransitionError("Confirmez le retrait de ce contenu après en avoir examiné les conséquences.")
    if catalog_revision(version, plan=plan) != expected_revision:
        raise CatalogTransitionError("Le brouillon a changé. Examinez de nouveau le retrait.")
    target, review = _target(version=version, kind=kind, object_id=object_id, entitlement_id=entitlement_id)
    identity = target.pk
    try:
        target.delete()
    except ProtectedError as exc:
        raise CatalogTransitionError("Ce contenu est référencé et doit être conservé.") from exc
    audit_action(
        actor=actor, action=f"subscription.{kind}.removed",
        target_type=review["scope"], target_id=identity, summary="Contenu retiré du brouillon",
        before=review["before"], after={"removed": True},
        metadata={"reason": reason, "plan_version_id": str(version.pk)},
    )
    return review
