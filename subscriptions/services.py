import hashlib
import json

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.utils import timezone

from .billing_models import PlanVersionBillingTerms
from .contracts import PlanVersionStatus
from .models import PlanVersion, SubscriptionPlan


class CatalogTransitionError(ValidationError):
    pass


@transaction.atomic
def save_plan_version_billing_terms(plan_version, *, amount, currency,
                                    billing_period_unit, billing_period_count,
                                    payment_due_days, grace_period_days):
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
    terms.save()
    return terms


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
