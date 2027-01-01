"""Contextual reviewed grant attribution, separate from the technical owner API."""
import hashlib
import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.utils import timezone

from authorization.constants import PermissionCode
from authorization.services import can
from .authorization import get_subscription_for_actor
from .models import FeatureDefinition
from .runtime_models import EntitlementGrant, Subscription
from .security_services import create_entitlement_grant_for_actor


def _require_context(actor, subscription_id):
    if not can(actor, PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE) or not any(
        can(actor, code) for code in (PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW,
                                      PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE)
    ):
        raise PermissionDenied("Autorités de support et d’attribution requises.")
    return get_subscription_for_actor(actor, subscription_id)


def _review_token(actor, subscription, *, lock=False):
    subject = {"profile_id": subscription.profile_id} if subscription.profile_id else {"space_id": subscription.space_id}
    grants = EntitlementGrant.objects.filter(**subject).order_by("pk")
    if lock:
        grants = grants.select_for_update()
    # Only IDs, lifecycle stamps and period applicability contribute to the
    # fingerprint; no private reason or unrelated holder data enter the token.
    now = timezone.now()
    rows = [(row["pk"], row["updated_at"], row["revoked_at"], row["valid_from"] <= now,
             row["valid_until"] is None or now < row["valid_until"])
            for row in grants.values("pk", "updated_at", "revoked_at", "valid_from", "valid_until")]
    items = [(row["pk"], row["status"], row["updated_at"], row["starts_at"] <= now,
              row["ends_at"] is None or now < row["ends_at"])
             for row in subscription.items.order_by("pk").values("pk", "status", "updated_at", "starts_at", "ends_at")]
    payload = [actor.pk, subscription.pk, subscription.profile_id, subscription.space_id,
               subscription.status, subscription.updated_at, rows, items]
    return hashlib.sha256(json.dumps(payload, cls=DjangoJSONEncoder, sort_keys=True).encode()).hexdigest()


def grant_attribution_review(*, actor, subscription_id):
    subscription = _require_context(actor, subscription_id)
    return _review_token(actor, subscription)


@transaction.atomic
def create_reviewed_grant(*, actor, subscription_id, feature_id, value, reason,
                          valid_until, expected_revision, confirmed):
    from operations.services import audit_action

    _require_context(actor, subscription_id)
    subscription = Subscription.objects.select_for_update().get(pk=subscription_id)
    _require_context(actor, subscription_id)
    if confirmed is not True or not expected_revision:
        raise ValidationError("Examinez puis confirmez l’attribution de ce droit exceptionnel.")
    if _review_token(actor, subscription, lock=True) != expected_revision:
        raise ValidationError("Le dossier a changé. Examinez les droits avant une nouvelle attribution.")
    feature = FeatureDefinition.objects.get(pk=feature_id)
    subject = {"profile": subscription.profile} if subscription.profile_id else {"space": subscription.space}
    result = create_entitlement_grant_for_actor(actor=actor, feature=feature, value=value,
        reason=reason, valid_until=valid_until, **subject)
    audit_action(actor=actor, action="subscription.grant.attributed", target_type="entitlement_grant",
        target_id=result.pk, summary="Droit exceptionnel attribué après revue du dossier",
        after={"feature": feature.code, "value": result.value,
               "valid_until": result.valid_until.isoformat() if result.valid_until else None},
        metadata={"subscription_id": str(subscription.pk)})
    return result
