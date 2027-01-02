from copy import deepcopy
import hashlib
import json

from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from .billing_models import PlanVersionBillingTerms
from .contracts import PlanVersionStatus
from .models import PlanVersion, SubscriptionPlan


class CatalogTransitionError(ValidationError):
    pass


@transaction.atomic
def save_plan_version_billing_terms(plan_version, *, amount, currency,
                                    billing_period_unit, billing_period_count,
                                    payment_due_days, grace_period_days,
                                    coverage_enabled=None, coverage_pricing_mode=None,
                                    coverage_max_quantity=None):
    """Edit the existing draft's owner terms, not a Payment or a subscription."""
    version_id = getattr(plan_version, "pk", plan_version)
    version = PlanVersion.objects.select_for_update().get(pk=version_id)
    if version.status != PlanVersionStatus.DRAFT:
        raise CatalogTransitionError("Les conditions tarifaires d’une version publiée sont immuables.")
    terms = PlanVersionBillingTerms.objects.filter(plan_version=version).first()
    if terms is None:
        terms = PlanVersionBillingTerms(plan_version=version)
    terms.amount = amount
    terms.currency = currency
    terms.billing_period_unit = billing_period_unit
    terms.billing_period_count = billing_period_count
    terms.payment_due_days = payment_due_days
    terms.grace_period_days = grace_period_days
    coverage_values = (coverage_enabled, coverage_pricing_mode, coverage_max_quantity)
    if any(value is not None for value in coverage_values):
        if any(value is None for value in coverage_values):
            raise CatalogTransitionError("Les trois paramètres de couverture doivent être indiqués ensemble.")
        terms.coverage_enabled = coverage_enabled
        terms.coverage_pricing_mode = coverage_pricing_mode
        terms.coverage_max_quantity = coverage_max_quantity
    terms.save()
    return terms


@transaction.atomic
def remove_draft_plan_version_billing_terms(plan_version, *, actor, expected_revision):
    """Restore an unpublished draft's existing no-terms state, not a zero-price offer."""
    from authorization.constants import PermissionCode
    from authorization.services import can

    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("Autorité de gestion du catalogue requise.")
    version_id = getattr(plan_version, "pk", plan_version)
    version = PlanVersion.objects.select_for_update().get(pk=version_id)
    plan = SubscriptionPlan.objects.select_for_update().get(pk=version.plan_id)
    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("L’autorité de gestion du catalogue a changé.")
    if version.status != PlanVersionStatus.DRAFT:
        raise CatalogTransitionError("Les conditions tarifaires historiques ne peuvent pas être retirées.")
    if not expected_revision or catalog_revision(version, plan=plan) != expected_revision:
        raise CatalogTransitionError("L’offre a changé. Relisez son brouillon avant de retirer les conditions.")
    terms = PlanVersionBillingTerms.objects.filter(plan_version=version).first()
    if terms is None:
        raise CatalogTransitionError("Ce brouillon n’a plus de conditions tarifaires.")
    before = {
        "id": str(terms.pk),
        "amount": str(terms.amount),
        "currency": terms.currency,
        "billing_period_unit": terms.billing_period_unit,
        "billing_period_count": terms.billing_period_count,
        "payment_due_days": terms.payment_due_days,
        "grace_period_days": terms.grace_period_days,
        "coverage_enabled": terms.coverage_enabled,
        "coverage_pricing_mode": terms.coverage_pricing_mode,
        "coverage_max_quantity": terms.coverage_max_quantity,
    }
    try:
        terms.delete()
    except ProtectedError as exc:
        raise CatalogTransitionError("Ces conditions sont liées à une pièce conservée et ne peuvent pas être retirées.") from exc
    return before



@transaction.atomic
def update_draft_entitlement_value(plan_version, entitlement_id, *, actor, expected_revision, value):
    """Change a draft value without replacing its Feature or attached requirements."""
    from authorization.constants import PermissionCode
    from authorization.services import can
    from .models import PlanEntitlement

    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("Autorité de gestion du catalogue requise.")
    version = PlanVersion.objects.select_for_update().get(pk=getattr(plan_version, "pk", plan_version))
    plan = SubscriptionPlan.objects.select_for_update().get(pk=version.plan_id)
    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("L’autorité de gestion du catalogue a changé.")
    if version.status != PlanVersionStatus.DRAFT:
        raise CatalogTransitionError("Les droits d’une version publiée sont immuables.")
    if not expected_revision or catalog_revision(version, plan=plan) != expected_revision:
        raise CatalogTransitionError("L’offre a changé. Relisez son brouillon avant de modifier la valeur.")
    entitlement = PlanEntitlement.objects.select_for_update().select_related("feature").get(
        pk=entitlement_id, plan_version=version,
    )
    previous = deepcopy(entitlement.value)
    entitlement.value = entitlement.feature.normalize_entitlement_value(value)
    entitlement.full_clean()
    if entitlement.value == previous:
        return None
    entitlement.save(update_fields=["value", "updated_at"])
    return previous, entitlement.value



@transaction.atomic
def edit_draft_requirement(plan_version, requirement_id, *, actor, expected_revision, changes, entitlement_id=None):
    """Edit an existing unpublished condition without replacing its identity."""
    from authorization.constants import PermissionCode
    from authorization.services import can
    from .eligibility_models import EntitlementRequirement, PlanRequirement
    from .models import PlanEntitlement

    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("Autorité de gestion du catalogue requise.")
    version = PlanVersion.objects.select_for_update().get(pk=getattr(plan_version, "pk", plan_version))
    plan = SubscriptionPlan.objects.select_for_update().get(pk=version.plan_id)
    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("L’autorité de gestion du catalogue a changé.")
    if version.status != PlanVersionStatus.DRAFT:
        raise CatalogTransitionError("Les conditions des versions publiées sont immuables.")
    if not expected_revision or catalog_revision(version, plan=plan) != expected_revision:
        raise CatalogTransitionError("L’offre a changé. Relisez le brouillon avant de modifier cette condition.")
    allowed = {"title", "description", "mode", "evaluator_key", "config", "is_mandatory", "position", "disclosure"}
    if entitlement_id is None:
        allowed |= {"phase", "failure_policy", "grace_period_days"}
        requirement = PlanRequirement.objects.select_for_update().get(pk=requirement_id, plan_version=version)
    else:
        entitlement = PlanEntitlement.objects.select_for_update().get(pk=entitlement_id, plan_version=version)
        requirement = EntitlementRequirement.objects.select_for_update().get(pk=requirement_id, plan_entitlement=entitlement)
    if not changes.keys() <= allowed:
        raise CatalogTransitionError("Un champ de cette condition ne peut pas être modifié.")
    before = {key: deepcopy(getattr(requirement, key)) for key in sorted(allowed)}
    for key, value in changes.items():
        setattr(requirement, key, value)
    requirement.full_clean()
    after = {key: deepcopy(getattr(requirement, key)) for key in sorted(allowed)}
    if before == after:
        return None
    requirement.save()
    return before, after


@transaction.atomic
def edit_draft_plan_benefit(plan_version, benefit_id, *, actor, expected_revision, changes):
    """Edit presentation only; explicitly swap occupied positions in a draft."""
    from authorization.constants import PermissionCode
    from authorization.services import can
    from .models import PlanBenefit

    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("Autorité de gestion du catalogue requise.")
    version = PlanVersion.objects.select_for_update().get(pk=getattr(plan_version, "pk", plan_version))
    plan = SubscriptionPlan.objects.select_for_update().get(pk=version.plan_id)
    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("L’autorité de gestion du catalogue a changé.")
    if version.status != PlanVersionStatus.DRAFT:
        raise CatalogTransitionError("Les avantages des versions publiées sont immuables.")
    if not expected_revision or catalog_revision(version, plan=plan) != expected_revision:
        raise CatalogTransitionError("L’offre a changé. Relisez son brouillon avant de modifier cet avantage.")
    fields = ("title", "description", "icon", "position", "is_highlighted")
    if set(changes) != set(fields):
        raise CatalogTransitionError("La composition de cet avantage est invalide.")

    benefit = PlanBenefit.objects.select_for_update().get(pk=benefit_id, plan_version=version)
    before = {"benefit": {key: getattr(benefit, key) for key in fields}}
    for key in fields:
        setattr(benefit, key, changes[key])
    benefit.full_clean(validate_constraints=False)
    after = {"benefit": {key: getattr(benefit, key) for key in fields}}
    if before == after:
        return None
    old_position = before["benefit"]["position"]
    if benefit.position != old_position:
        other = PlanBenefit.objects.select_for_update().filter(plan_version=version, position=benefit.position).first()
        if other is not None:
            before["swapped"] = {"id": str(other.pk), "position": other.position}
            # The uniqueness constraint remains active at every write. Select a
            # free position within the existing integer domain, not max+1.
            positions = set(version.benefits.values_list("position", flat=True))
            temporary = next(index for index in range(len(positions) + 1) if index not in positions)
            PlanBenefit.objects.filter(pk=benefit.pk, plan_version=version).update(position=temporary)
            other.position = old_position
            other.save(update_fields=["position", "updated_at"])
            after["swapped"] = {"id": str(other.pk), "position": other.position}
    benefit.save()
    return before, after


def catalog_revision(version, *, plan=None):
    """Fingerprint the owner data shown for publication, including child edits."""
    plan = plan or version.plan
    try:
        billing = version.billing_terms
    except PlanVersionBillingTerms.DoesNotExist:
        billing = None

    def stamp(row, fields):
        return [str(row.pk), row.updated_at.isoformat(), [getattr(row, field) for field in fields]]

    requirement_fields = (
        "key", "title", "description", "mode", "evaluator_key", "config",
        "is_mandatory", "position", "disclosure",
    )
    payload = {
        "plan": stamp(plan, ("code", "plan_type", "subject_type", "is_active", "is_default", "current_version_id")),
        "version": stamp(version, (*PlanVersion.STRUCTURAL_FIELDS, "status")),
        "benefits": sorted([
            stamp(row, ("title", "description", "icon", "position", "is_highlighted"))
            for row in version.benefits.all()
        ]),
        "requirements": sorted([
            stamp(row, (*requirement_fields, "phase", "failure_policy", "grace_period_days"))
            for row in version.requirements.all()
        ]),
        "entitlements": sorted([
            [stamp(row, ("feature_id", "value")), stamp(row.feature, (
                *row.feature.TECHNICAL_FIELDS, "is_active", "name", "description",
            )), sorted([
                stamp(requirement, requirement_fields) for requirement in row.requirements.all()
            ])] for row in version.entitlements.all()
        ]),
        "billing": stamp(billing, PlanVersionBillingTerms.IMMUTABLE_FIELDS) if billing is not None else None,
    }
    return hashlib.sha256(json.dumps(payload, cls=DjangoJSONEncoder, sort_keys=True).encode()).hexdigest()


@transaction.atomic
def prepare_plan_replacement(plan_version, *, actor, expected_revision):
    """Copy the current owner composition into its next unpublished version."""
    from authorization.constants import PermissionCode
    from authorization.services import can
    from .eligibility_models import EntitlementRequirement, PlanRequirement
    from .models import PlanBenefit, PlanEntitlement

    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("Autorité de préparation du catalogue requise.")
    version_id = getattr(plan_version, "pk", plan_version)
    # Preserve the same order as publication; the plan serialises next-version creation.
    source = PlanVersion.objects.select_for_update().get(pk=version_id)
    plan = SubscriptionPlan.objects.select_for_update().get(pk=source.plan_id)
    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("L’autorité de préparation a changé.")
    if not plan.is_active or plan.current_version_id != source.pk or source.status != PlanVersionStatus.PUBLISHED:
        raise CatalogTransitionError("Seule la version courante publiée d’une offre active peut être reprise.")
    if catalog_revision(source, plan=plan) != expected_revision:
        raise CatalogTransitionError("La version de référence a changé. Relisez-la avant de préparer le brouillon.")
    next_number = source.version + 1
    if PlanVersion.objects.filter(plan=plan, version=next_number).exists():
        raise CatalogTransitionError("La prochaine version existe déjà. Reprenez son dossier.")
    draft = PlanVersion.objects.create(
        plan=plan, version=next_number, created_by=actor, name=source.name,
        short_description=source.short_description, description=source.description,
        catalog_visibility=source.catalog_visibility, acquisition_mode=source.acquisition_mode,
        display_order=source.display_order,
    )

    def copy_values(row, fields):
        return {field: deepcopy(getattr(row, field)) for field in fields}

    for benefit in source.benefits.all():
        PlanBenefit.objects.create(plan_version=draft, **copy_values(
            benefit, ("title", "description", "icon", "position", "is_highlighted")))
    requirement_fields = ("key", "title", "description", "mode", "evaluator_key",
                          "config", "is_mandatory", "position", "disclosure")
    for requirement in source.requirements.all():
        PlanRequirement.objects.create(plan_version=draft, **copy_values(requirement, (
            *requirement_fields, "phase", "failure_policy", "grace_period_days")))
    for entitlement in source.entitlements.select_related("feature").prefetch_related("requirements"):
        target = PlanEntitlement.objects.create(plan_version=draft, feature=entitlement.feature,
                                                value=deepcopy(entitlement.value))
        for requirement in entitlement.requirements.all():
            EntitlementRequirement.objects.create(plan_entitlement=target, **copy_values(
                requirement, requirement_fields))
    if hasattr(source, "billing_terms"):
        save_plan_version_billing_terms(draft, **copy_values(
            source.billing_terms, ("amount", "currency", "billing_period_unit", "billing_period_count",
                                   "payment_due_days", "grace_period_days", "coverage_enabled",
                                   "coverage_pricing_mode", "coverage_max_quantity")))
    return draft


@transaction.atomic
def publish_plan_version(plan_version, *, retire_previous=True, expected_revision=None):
    version_id = getattr(plan_version, "pk", plan_version)
    version = PlanVersion.objects.select_for_update().select_related("plan").get(pk=version_id)
    plan = SubscriptionPlan.objects.select_for_update().get(pk=version.plan_id)

    if version.status != PlanVersionStatus.DRAFT:
        raise CatalogTransitionError("Seule une PlanVersion draft peut être publiée.")
    if expected_revision is not None and catalog_revision(version, plan=plan) != expected_revision:
        raise CatalogTransitionError("L’offre a changé. Relisez sa dernière version avant publication.")
    if not plan.is_active:
        raise CatalogTransitionError("Un Plan inactif ne peut pas publier une nouvelle version.")
    plan.full_clean()

    current = None
    if plan.current_version_id:
        current = PlanVersion.objects.select_for_update().get(pk=plan.current_version_id)
        if current.plan_id != plan.pk or current.status != PlanVersionStatus.PUBLISHED:
            raise CatalogTransitionError("La version courante du Plan est incohérente.")
        expected_version = current.version + 1
    else:
        expected_version = 1
    if version.version != expected_version:
        raise CatalogTransitionError(
            f"La prochaine version publiable est v{expected_version}, pas v{version.version}."
        )

    version.full_clean()
    try:
        version.billing_terms.full_clean()
    except ObjectDoesNotExist:
        pass
    for benefit in version.benefits.all():
        benefit.full_clean()
    for requirement in version.requirements.all():
        requirement.full_clean()
    for entitlement in version.entitlements.select_related("feature", "plan_version__plan").prefetch_related("requirements"):
        entitlement.full_clean()
        for requirement in entitlement.requirements.all():
            requirement.full_clean()

    now = timezone.now()
    if current and retire_previous:
        current._allow_status_transition = True
        current.status = PlanVersionStatus.RETIRED
        current.retired_at = now
        current.save(update_fields=["status", "retired_at", "updated_at"])

    version._allow_status_transition = True
    version.status = PlanVersionStatus.PUBLISHED
    version.published_at = now
    version.save(update_fields=["status", "published_at", "updated_at"])

    plan._allow_current_version_change = True
    plan.current_version = version
    plan.save(update_fields=["current_version", "updated_at"])
    return version


@transaction.atomic
def retire_plan_version(plan_version):
    version_id = getattr(plan_version, "pk", plan_version)
    version = PlanVersion.objects.select_for_update().select_related("plan").get(pk=version_id)
    plan = SubscriptionPlan.objects.select_for_update().get(pk=version.plan_id)

    if version.status != PlanVersionStatus.PUBLISHED:
        raise CatalogTransitionError("Seule une PlanVersion publiée peut être retirée.")
    if plan.current_version_id == version.pk:
        raise CatalogTransitionError(
            "Publiez d'abord une version de remplacement avant de retirer la version courante."
        )

    version._allow_status_transition = True
    version.status = PlanVersionStatus.RETIRED
    version.retired_at = timezone.now()
    version.save(update_fields=["status", "retired_at", "updated_at"])
    return version
