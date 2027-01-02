"""Create only the canonical catalog identity or an unpublished version."""
import hashlib
import json

from django.core.exceptions import PermissionDenied
from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, transaction

from authorization.constants import PermissionCode
from authorization.services import can

from .models import PlanVersion, SubscriptionPlan
from .services import CatalogTransitionError

PLAN_FIELDS = ("code", "plan_type", "subject_type", "is_default", "is_active")
VERSION_FIELDS = ("name", "short_description", "description", "catalog_visibility",
                  "acquisition_mode", "display_order", "change_summary")


def _require(actor):
    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
        raise PermissionDenied("Autorité de gestion du catalogue requise.")


def _reason(value):
    reason = (value or "").strip()
    if not reason or len(reason) > 500:
        raise CatalogTransitionError("Indiquez le motif de préparation (500 caractères au maximum).")
    return reason


def _plan_state(plan):
    return {field: getattr(plan, field) for field in PLAN_FIELDS} | {
        "current_version_id": str(plan.current_version_id) if plan.current_version_id else None,
    }


def _version_review(actor, plan):
    # Only the plan identity and version sequence matter for allocating a new
    # empty draft. The existing drafts' contents are not copied or interpreted.
    versions = list(plan.versions.order_by("version", "pk").values(
        "id", "version", "status", "updated_at"))
    state = [str(actor.pk), str(plan.pk), _plan_state(plan), plan.updated_at, versions]
    revision = hashlib.sha256(json.dumps(state, cls=DjangoJSONEncoder,
        sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    highest = versions[-1]["version"] if versions else 0
    return revision, highest


def catalog_version_creation_review(*, actor, plan):
    _require(actor)
    revision, highest = _version_review(actor, plan)
    return {"revision": revision, "next_version": highest + 1}


@transaction.atomic
def create_catalog_plan(*, actor, values, reason):
    from operations.services import audit_action

    _require(actor)
    reason = _reason(reason)
    if set(values) != set(PLAN_FIELDS):
        raise CatalogTransitionError("Champs de création d’offre non admis.")
    plan = SubscriptionPlan(created_by=actor, **values)
    try:
        with transaction.atomic():
            # No existing row to lock: canonical unique/check constraints are
            # the final guard for simultaneous creation of identical identities.
            _require(actor)
            plan.save()
    except IntegrityError as exc:
        raise CatalogTransitionError("Cette identité ou ce plan par défaut existe déjà.") from exc
    audit_action(actor=actor, action="subscription.plan.create", target_type="subscription_plan",
        target_id=plan.pk, summary="Identité d’offre préparée", after=_plan_state(plan),
        metadata={"reason": reason})
    return plan


@transaction.atomic
def create_catalog_draft(*, actor, plan_id, values, expected_revision, reason):
    from operations.services import audit_action

    _require(actor)
    reason = _reason(reason)
    if set(values) != set(VERSION_FIELDS):
        raise CatalogTransitionError("Champs de création de version non admis.")
    # Same plan lock as existing version allocation and replacement; no old
    # version row is changed or locked here, preserving the publication order.
    plan = SubscriptionPlan.objects.select_for_update().get(pk=plan_id)
    _require(actor)
    revision, highest = _version_review(actor, plan)
    if not expected_revision or revision != expected_revision:
        raise CatalogTransitionError("Le dossier de l’offre a changé. Relisez-le avant de créer un brouillon.")
    draft = PlanVersion.objects.create(plan=plan, version=highest + 1, created_by=actor, **values)
    current = str(plan.current_version_id) if plan.current_version_id else None
    audit_action(actor=actor, action="subscription.plan_version.create", target_type="plan_version",
        target_id=draft.pk, summary="Nouvelle version brouillon préparée",
        before={"last_version": highest, "current_version_id": current},
        after={"version": draft.version, "name": draft.name, "status": draft.status,
               "current_version_id": current},
        metadata={"reason": reason, "plan_id": str(plan.pk)})
    return draft
