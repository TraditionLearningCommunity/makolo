"""Read-only comparison of two actual revisions of the same catalogue offer."""
import json

from django.core.exceptions import PermissionDenied
from django.core.serializers.json import DjangoJSONEncoder

from authorization.constants import PermissionCode
from authorization.services import can

from .contracts import PlanVersionStatus, RequirementDisclosure
from .models import PlanVersion
from .product_read import billing_terms_display


def _row(label, before, after, *, note=""):
    return {"label": label, "before": before, "after": after, "note": note}


def _label(value):
    if value is None:
        return "Non défini"
    if isinstance(value, bool):
        return "Oui" if value else "Non"
    return str(value) if value != "" else "Non renseigné"


def _field_rows(before, after, fields):
    rows = []
    for field, label in fields:
        previous = getattr(before, field) if before is not None else None
        current = getattr(after, field) if after is not None else None
        if previous == current:
            continue
        display = f"get_{field}_display"
        a = getattr(before, display)() if hasattr(before, display) else previous
        b = getattr(after, display)() if hasattr(after, display) else current
        rows.append(_row(label, _label(a), _label(b)))
    return rows


def _indexed(items, attribute):
    return {getattr(item, attribute): item for item in items}


def _pairs(before, after):
    for key in sorted(before.keys() | after.keys()):
        yield key, before.get(key), after.get(key)


def _benefit_rows(before, after):
    rows = []
    for position, old, new in _pairs(_indexed(before, "position"), _indexed(after, "position")):
        fields = ("title", "description", "icon", "is_highlighted")
        if old and new and all(getattr(old, field) == getattr(new, field) for field in fields):
            continue
        details = []
        if old and new:
            names = {"title": "Intitulé", "description": "Description", "icon": "Icône",
                     "is_highlighted": "Mise en avant"}
            details = [names[field] for field in fields if getattr(old, field) != getattr(new, field)]
        def description(benefit):
            if benefit is None:
                return "Absent"
            return " · ".join([benefit.title, benefit.description or "Sans description",
                               "Mis en avant" if benefit.is_highlighted else "Sans mise en avant"])

        rows.append(_row(f"Avantage · position {position}", description(old), description(new),
                         note=", ".join(details) if details else "Composition modifiée"))
    return rows


def _requirement_signature(row, fields):
    # JSON comparison distinguishes e.g. true from 1, even for nested config.
    return json.dumps([getattr(row, field) for field in fields],
                      cls=DjangoJSONEncoder, sort_keys=True, ensure_ascii=False)


def _requirement_rows(before, after, *, plan_level=False):
    labels = {
        "title": "Intitulé", "description": "Description", "mode": "Mode",
        "evaluator_key": "Évaluation", "config": "Paramètres de contrôle",
        "is_mandatory": "Caractère obligatoire", "position": "Ordre",
        "disclosure": "Présentation au titulaire",
    }
    if plan_level:
        labels.update({"phase": "Moment du contrôle", "failure_policy": "Conséquence prévue",
                       "grace_period_days": "Délai de grâce"})
    rows = []
    for _, old, new in _pairs(_indexed(before, "key"), _indexed(after, "key")):
        if old and new and _requirement_signature(old, labels) == _requirement_signature(new, labels):
            continue
        # Catalog authority does not need raw evaluator/config values, or
        # title/description of a non-public condition in this summary.
        def name(row):
            if row is None:
                return "Absente"
            if row.disclosure == RequirementDisclosure.VISIBLE:
                summary = [row.title, row.get_mode_display(),
                           "Obligatoire" if row.is_mandatory else "Facultative"]
                if plan_level:
                    summary += [row.get_phase_display(), row.get_failure_policy_display()]
                    if row.grace_period_days is not None:
                        summary.append(f"Grâce : {row.grace_period_days} jour(s)")
                return " · ".join(summary)
            return "Condition non publique"

        changed = []
        if old and new:
            changed = [label for field, label in labels.items()
                       if _requirement_signature(old, (field,)) != _requirement_signature(new, (field,))]
        rows.append(_row("Condition de l’offre" if plan_level else "Condition de disponibilité",
                         name(old), name(new),
                         note=", ".join(changed) if changed else "Composition modifiée"))
    return rows


def _entitlement_rows(before, after):
    rows = []
    for _, old, new in _pairs(_indexed(before, "feature_id"), _indexed(after, "feature_id")):
        feature = (new or old).feature
        label = feature.name
        if not old or not new or old.value != new.value:
            rows.append(_row(label, _label(old.value) if old else "Non incluse",
                             _label(new.value) if new else "Non incluse",
                             note="Valeur de l’offre, pas un droit effectif"))
        for row in _requirement_rows(old.requirements.all() if old else (),
                                     new.requirements.all() if new else ()):
            row["label"] = f"{label} · {row['label']}"
            rows.append(row)
    return rows


def build_catalog_comparison(*, actor, version):
    """Compare to the exact current version in the already selected Plan.

    The caller uses the same prefetched immutable data for the publication
    revision. This is an observation, not a publication or entitlement check.
    """
    if not any(can(actor, code) for code in (
        PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_VIEW,
        PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE,
    )):
        raise PermissionDenied("Permission de catalogue requise.")
    reference_id = version.plan.current_version_id
    if reference_id is None or reference_id == version.pk:
        return None
    reference = PlanVersion.objects.select_related("billing_terms").prefetch_related(
        "benefits", "requirements", "entitlements__feature", "entitlements__requirements",
    ).filter(pk=reference_id, plan_id=version.plan_id, status=PlanVersionStatus.PUBLISHED).first()
    if reference is None:
        # A changing current-version pointer is not a different comparison.
        # The existing fingerprint continues to guard publication.
        return None

    old_terms = getattr(reference, "billing_terms", None)
    new_terms = getattr(version, "billing_terms", None)
    old_price = billing_terms_display(reference)
    new_price = billing_terms_display(version)
    billing = []
    if (old_price is None) != (new_price is None) or (
        old_price and new_price and old_price["label"] != new_price["label"]
    ):
        absent = "Aucune condition de facturation définie"
        billing.append(_row("Tarif", old_price["label"] if old_price else absent,
                            new_price["label"] if new_price else absent))
    billing.extend(_field_rows(old_terms, new_terms, (
        ("payment_due_days", "Échéance (jours)"), ("grace_period_days", "Grâce (jours)"),
        ("coverage_enabled", "Couverture de tiers"), ("coverage_pricing_mode", "Mode de couverture"),
        ("coverage_max_quantity", "Plafond de couverture"),
    )))
    groups = [
        {"title": "Présentation et accès au catalogue", "rows": _field_rows(reference, version, (
            ("name", "Nom"), ("short_description", "Description courte"),
            ("description", "Description"), ("catalog_visibility", "Visibilité"),
            ("acquisition_mode", "Acquisition"), ("display_order", "Ordre d’affichage"),
        ))},
        {"title": "Prix et facturation", "rows": billing},
        {"title": "Avantages présentés", "rows": _benefit_rows(reference.benefits.all(), version.benefits.all())},
        {"title": "Conditions de l’offre", "rows": _requirement_rows(
            reference.requirements.all(), version.requirements.all(), plan_level=True)},
        {"title": "Fonctionnalités et conditions", "rows": _entitlement_rows(
            reference.entitlements.all(), version.entitlements.all())},
    ]
    return {"reference": {"pk": reference.pk, "version": reference.version, "name": reference.name},
            "reference_active": version.plan.is_active,
            "groups": [group for group in groups if group["rows"]],
            "changed_count": sum(len(group["rows"]) for group in groups)}
