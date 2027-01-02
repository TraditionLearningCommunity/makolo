"""Reviewed owner editing of the existing DRAFT metadata and billing terms."""
from django.db import transaction

from .billing_models import PlanVersionBillingTerms
from .catalog_creation import VERSION_FIELDS, _reason, _require
from .contracts import PlanVersionStatus
from .models import PlanVersion, SubscriptionPlan
from .services import CatalogTransitionError, catalog_revision, save_plan_version_billing_terms

BILLING_FIELDS = tuple(field for field in PlanVersionBillingTerms.IMMUTABLE_FIELDS if field != "plan_version_id")


def _reviewed_draft(*, actor, version_id, expected_revision):
    _require(actor)
    version = PlanVersion.objects.select_for_update().get(pk=version_id)
    # Preserve the existing order: version first, then the owning plan.
    plan = SubscriptionPlan.objects.select_for_update().get(pk=version.plan_id)
    _require(actor)
    if version.status != PlanVersionStatus.DRAFT:
        raise CatalogTransitionError("Une version publiée ou retirée est immuable.")
    if not expected_revision or catalog_revision(version, plan=plan) != expected_revision:
        raise CatalogTransitionError("L’offre a changé. Relisez le brouillon avant de l'enregistrer.")
    return version


@transaction.atomic
def edit_catalog_draft_metadata(*, actor, version_id, values, expected_revision, reason):
    from operations.services import audit_action

    version = _reviewed_draft(actor=actor, version_id=version_id, expected_revision=expected_revision)
    reason = _reason(reason)
    if set(values) != set(VERSION_FIELDS):
        raise CatalogTransitionError("Champs de présentation de l’offre non admis.")
    before = {key: getattr(version, key) for key in VERSION_FIELDS}
    for key in VERSION_FIELDS:
        setattr(version, key, values[key])
    version.full_clean()
    after = {key: getattr(version, key) for key in VERSION_FIELDS}
    changed = [key for key in VERSION_FIELDS if before[key] != after[key]]
    if not changed:
        return False
    version.save(update_fields=[*changed, "updated_at"])
    audit_action(actor=actor, action="subscription.plan_version.metadata_edited",
        target_type="plan_version", target_id=version.pk, summary="Présentation du brouillon modifiée",
        before=before, after=after, metadata={"reason": reason, "changed_fields": changed})
    return True


def _snapshot_terms(terms):
    if terms is None:
        return None
    return {"id": str(terms.pk)} | {
        field: str(getattr(terms, field)) if field == "amount" else getattr(terms, field)
        for field in BILLING_FIELDS}


@transaction.atomic
def edit_catalog_draft_billing(*, actor, version_id, values, expected_revision, reason):
    from operations.services import audit_action

    version = _reviewed_draft(actor=actor, version_id=version_id, expected_revision=expected_revision)
    reason = _reason(reason)
    if set(values) != set(BILLING_FIELDS):
        raise CatalogTransitionError("Champs de conditions tarifaires non admis.")
    terms = PlanVersionBillingTerms.objects.filter(plan_version=version).first()
    previous_values = {field: getattr(terms, field) for field in BILLING_FIELDS} if terms else None
    before = _snapshot_terms(terms)
    candidate = terms if terms is not None else PlanVersionBillingTerms(plan_version=version)
    for field in BILLING_FIELDS:
        setattr(candidate, field, values[field])
    # Match the normalization order of the canonical model save.
    candidate.currency = (candidate.currency or "").strip().upper()
    # Validate with the existing owner model, not a new rule.
    candidate.full_clean()
    normalized = {field: getattr(candidate, field) for field in BILLING_FIELDS}
    if normalized == previous_values:
        return False
    updated = save_plan_version_billing_terms(version, **normalized)
    updated.refresh_from_db()
    audit_action(actor=actor, action="subscription.plan_version.billing_terms_edited",
        target_type="plan_version", target_id=version.pk, summary="Conditions tarifaires du brouillon modifiées",
        before={"billing_terms": before}, after={"billing_terms": _snapshot_terms(updated)},
        metadata={"reason": reason})
    return True
