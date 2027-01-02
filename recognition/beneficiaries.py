"""Resolve public recipient references without exposing internal user identities."""
from uuid import UUID

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404

from accounts.models import UserProfile

from .models import RewardKind


def gift_profile_actionable(reward):
    if not reward.beneficiary_allowed or reward.kind == RewardKind.PAYOUT:
        return False
    if "profile" not in ((reward.eligibility or {}).get("beneficiary_subject_types") or ["profile", "space"]):
        return False
    if reward.kind == RewardKind.ENTITLEMENT:
        from subscriptions.models import FeatureDefinition
        return FeatureDefinition.objects.filter(
            code=(reward.fulfillment or {}).get("feature_code"), is_active=True, supports_profile=True,
        ).exists()
    if reward.kind == RewardKind.OTHER:
        return bool(str((reward.fulfillment or {}).get("owner_domain") or "").strip())
    return True


def resolve_gift_profile(reference):
    try:
        profile_id = UUID(str(reference))
    except (TypeError, ValueError):
        raise ValidationError({"beneficiary": "Bénéficiaire indisponible."})
    return get_object_or_404(
        UserProfile.objects.select_related("user").filter(searchable=True, user__is_active=True),
        pk=profile_id,
    ).user
