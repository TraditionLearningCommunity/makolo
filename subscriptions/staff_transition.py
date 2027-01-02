"""Review an exceptional staff-only acquisition via the authorized S5 façade."""
from datetime import datetime
import hashlib
import json
import re

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.http import Http404

from authorization.constants import PermissionCode
from authorization.services import can
from .authorization import get_subscription_for_actor
from .contracts import (
    AcquisitionMode, CatalogVisibility, PlanEligibilityStatus, PlanVersionStatus,
    SubscriptionStatus, SubscriptionItemStatus, SubscriptionPlanType, SubscriptionTransitionRequestOrigin,
)
from .models import PlanVersion
from .product_actions import transition_kind_for_target
from .product_preview import build_subscription_change_preview
from .runtime_models import SubscriptionItem, Subscription
from .security_services import request_subscription_transition_for_actor
from .services import catalog_revision
from .transition_models import OPEN_TRANSITION_STATUSES, SubscriptionTransition


def can_request_staff_offer(actor):
    return can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE) and any(
        can(actor, code) for code in (PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_VIEW,
                                     PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE)
    )


def _require(actor):
    if not can_request_staff_offer(actor):
        raise PermissionDenied("Autorités de gestion d’abonnement et de consultation du catalogue requises.")


def staff_offer_catalogue(*, actor, subscription):
    _require(actor)
    return PlanVersion.objects.filter(
        status=PlanVersionStatus.PUBLISHED, plan__is_active=True,
        plan__subject_type=subscription.subject_type, acquisition_mode=AcquisitionMode.STAFF_ONLY,
        catalog_visibility__in=(CatalogVisibility.PUBLIC, CatalogVisibility.UNLISTED),
    ).select_related("plan", "billing_terms")


def _target(actor, subscription, target_version_id, *, lock=False):
    queryset = staff_offer_catalogue(actor=actor, subscription=subscription)
    if lock:
        # S4 locks subscription then an exact version/plan. Avoid locking the
        # nullable reverse billing join, whose published terms are immutable.
        queryset = queryset.select_related(None).select_related("plan").select_for_update()
    result = queryset.filter(pk=target_version_id).first()
    if result is None:
        raise Http404("Cette offre réservée n’est pas disponible pour ce titulaire.")
    return result


def staff_offer_review(*, actor, subscription, target):
    _require(actor)
    kind = transition_kind_for_target(target)
    preview = build_subscription_change_preview(subscription=subscription, kind=kind,
        target_plan_version=target, request_origin=SubscriptionTransitionRequestOrigin.STAFF)
    items = list(SubscriptionItem.objects.filter(subscription=subscription).order_by("pk").values(
        "id", "item_type", "plan_id", "plan_version_id", "status", "starts_at", "ends_at", "updated_at",
    ))
    transitions = list(SubscriptionTransition.objects.filter(subscription=subscription).order_by("pk").values(
        "id", "status", "updated_at",
    ))
    active = [row for row in items if row["status"] == SubscriptionItemStatus.ACTIVE]
    if target.plan.plan_type == SubscriptionPlanType.BASE:
        current = next((row for row in active if row["item_type"] == SubscriptionPlanType.BASE), None)
        target_changes = current is not None and current["plan_version_id"] != target.pk
    else:
        target_changes = not any(row["item_type"] == SubscriptionPlanType.ADDON
                                 and row["plan_id"] == target.plan_id for row in active)
    can_confirm = (
        target_changes and
        subscription.status != SubscriptionStatus.CLOSED
        and preview["eligibility"] in (PlanEligibilityStatus.AVAILABLE, PlanEligibilityStatus.CONDITIONALLY_AVAILABLE)
        and not any(row["status"] in OPEN_TRANSITION_STATUSES for row in transitions)
    )
    # JSONEncoder rounds datetime precision; review the exact persisted versions.
    def exact(rows):
        return [{key: value.isoformat() if isinstance(value, datetime) else value
                 for key, value in row.items()} for row in rows]

    fingerprint = hashlib.sha256(json.dumps([
        str(actor.pk), str(subscription.pk), subscription.status, subscription.updated_at.isoformat(),
        str(target.pk), catalog_revision(target), exact(items), exact(transitions), preview,
    ], cls=DjangoJSONEncoder, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"preview": preview, "revision": fingerprint, "can_confirm": can_confirm}


def get_staff_offer_review(*, actor, subscription_id, target_version_id):
    _require(actor)
    subscription = get_subscription_for_actor(actor, subscription_id, manage=True)
    target = _target(actor, subscription, target_version_id)
    return subscription, target, staff_offer_review(actor=actor, subscription=subscription, target=target)


@transaction.atomic
def request_reviewed_staff_offer(*, actor, subscription_id, target_version_id, expected_revision, reason, confirmed):
    from operations.services import audit_action

    _require(actor)
    reason = (reason or "").strip()
    if not confirmed or not reason or len(reason) > 500 or not re.fullmatch(r"[a-f0-9]{64}", expected_revision or ""):
        raise ValidationError("Confirmez la demande exacte et indiquez son motif.")
    visible = get_subscription_for_actor(actor, subscription_id, manage=True)
    subscription = Subscription.objects.select_for_update(of=("self",)).get(pk=visible.pk)
    _require(actor)
    key = f"staff-review:{expected_revision}"
    # A retry remains the same request even if its status has subsequently
    # changed. Only the same actor, exact target, reason and origin may replay.
    existing = SubscriptionTransition.objects.filter(subscription=subscription, idempotency_key=key).first()
    if existing:
        if (existing.target_plan_version_id != target_version_id or existing.requested_by_id != actor.pk
                or existing.request_origin != SubscriptionTransitionRequestOrigin.STAFF or existing.reason != reason):
            raise ValidationError("Cette confirmation correspond à une autre demande.")
        return existing
    target = _target(actor, subscription, target_version_id, lock=True)
    review = staff_offer_review(actor=actor, subscription=subscription, target=target)
    if review["revision"] != expected_revision or not review["can_confirm"]:
        raise ValidationError("Le dossier ou l’offre a changé, ou une condition empêche la demande. Réexaminez-les.")
    _require(actor)
    transition = request_subscription_transition_for_actor(
        actor=actor, subscription_id=subscription.pk, kind=transition_kind_for_target(target),
        target_plan_version_id=target.pk, request_origin=SubscriptionTransitionRequestOrigin.STAFF,
        idempotency_key=key, reason=reason,
    )
    audit_action(actor=actor, action="subscription.transition.request_staff_offer",
        target_type="subscription_transition", target_id=transition.pk,
        summary="Demande exceptionnelle d’offre réservée au staff",
        after={"subscription_id": str(subscription.pk), "target_plan_version_id": str(target.pk),
               "kind": transition.kind, "state": transition.status}, metadata={"reason": reason})
    return transition
