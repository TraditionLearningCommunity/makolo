from __future__ import annotations

from django.db.models import Count, Q
from django.utils import timezone

from .models import RecognitionAccount, RecognitionRedemption, RedemptionStatus, RewardDefinition


def compact_credits(value):
    value = int(value or 0)
    suffixes = (
        (10**24, "Y"), (10**21, "Z"), (10**18, "E"), (10**15, "P"),
        (10**12, "T"), (10**9, "G"), (10**6, "M"), (10**3, "k"),
    )
    for threshold, suffix in suffixes:
        if abs(value) >= threshold:
            number = value / threshold
            rendered = f"{number:.1f}".rstrip("0").rstrip(".").replace(".", ",")
            return f"{rendered}{suffix} crédits"
    return f"{value} crédits"


def account_for_profile(profile):
    return RecognitionAccount.objects.filter(profile=profile).first()


def account_for_space(space):
    return RecognitionAccount.objects.filter(space=space).first()


def redemptions_requiring_beneficiary_response(profile):
    """Profile-owned consent inbox; balance and achievements are intentionally excluded."""
    if not getattr(profile, "is_authenticated", False):
        return RecognitionRedemption.objects.none()
    return (
        RecognitionRedemption.objects.select_related(
            "reward", "owner_account", "beneficiary_profile", "beneficiary_space"
        )
        .filter(
            beneficiary_profile=profile,
            status=RedemptionStatus.REQUESTED,
            fulfillment_snapshot__consent_state="pending",
        )
        .order_by("created_at", "id")
    )


def _owner_can_spend_reward(reward, account):
    """Owner-side economy constraints only; beneficiary is a distinct subject."""
    if account is None or account.points_balance < reward.points_cost:
        return False
    eligibility = reward.eligibility or {}
    if account.lifetime_earned < int(eligibility.get("owner_lifetime_earned_gte", 0) or 0):
        return False
    max_owner = eligibility.get("max_per_owner")
    if max_owner is not None and reward.recognition_owner_redemption_count >= int(max_owner):
        return False
    if reward.stock is not None and reward.recognition_redemption_count >= reward.stock:
        return False
    return True


def _self_beneficiary_eligible(reward, account):
    if account is None:
        return False
    eligibility = reward.eligibility or {}
    subject_type = account.subject_type
    allowed = set(eligibility.get("beneficiary_subject_types") or ["profile", "space"])
    if subject_type not in allowed:
        return False
    max_beneficiary = eligibility.get("max_per_beneficiary")
    if max_beneficiary is not None and reward.recognition_beneficiary_redemption_count >= int(max_beneficiary):
        return False
    return True


def _reward_catalog_queryset(*, at, owner_account, toggle_id=None, activate=None):
    active = Q(is_active=True)
    if toggle_id is not None:
        # Counterfactual owner-independent definition selection only.
        # No database update, acquisition or holder entitlement.
        active = (active | Q(pk=toggle_id)) if activate else (active & ~Q(pk=toggle_id))
    queryset = (
        RewardDefinition.objects.filter(active)
        .filter(Q(valid_from__isnull=True) | Q(valid_from__lte=at))
        .filter(Q(valid_until__isnull=True) | Q(valid_until__gt=at))
    )
    if owner_account is None:
        return queryset.order_by("code", "-version", "id")

    active_redemptions = ~Q(redemptions__status=RedemptionStatus.CANCELLED)
    beneficiary_filter = Q()
    if owner_account.profile_id:
        beneficiary_filter = Q(redemptions__beneficiary_profile_id=owner_account.profile_id)
    elif owner_account.space_id:
        beneficiary_filter = Q(redemptions__beneficiary_space_id=owner_account.space_id)
    return queryset.annotate(
        recognition_redemption_count=Count("redemptions", filter=active_redemptions, distinct=True),
        recognition_owner_redemption_count=Count(
            "redemptions",
            filter=active_redemptions & Q(redemptions__owner_account_id=owner_account.pk),
            distinct=True,
        ),
        recognition_beneficiary_redemption_count=Count(
            "redemptions",
            filter=active_redemptions & beneficiary_filter,
            distinct=True,
        ),
    ).order_by("code", "-version", "id")


def reward_family_candidate(*, code, at, toggle_id=None, activate=None):
    """Exact owner-independent version chosen by the same catalogue policy."""
    return _reward_catalog_queryset(
        at=at, owner_account=None, toggle_id=toggle_id, activate=activate,
    ).filter(code=code).first()


def reward_in_catalogue_period(*, reward, at):
    """Period check using the same boundaries even if the definition is inactive."""
    return _reward_catalog_queryset(
        at=at, owner_account=None, toggle_id=reward.pk, activate=True,
    ).filter(pk=reward.pk).exists()


def active_rewards(*, at=None, owner_account=None):
    """Return one currently usable version per Reward code, newest version wins.

    Visibility answers whether the owner can spend this Reward at all. It does
    not conflate that with beneficiary eligibility: a Space may legitimately
    spend its credits for a Profile-only benefit, and vice versa when allowed.
    Transient flags are presentation hints only; redemption revalidates all
    constraints transactionally.
    """
    at = at or timezone.now()
    candidates = list(_reward_catalog_queryset(at=at, owner_account=owner_account))
    latest = {}
    for reward in candidates:
        latest.setdefault(reward.code, reward)
    rewards = sorted(latest.values(), key=lambda reward: (reward.points_cost, reward.name, reward.code))
    if owner_account is None:
        return rewards

    visible = []
    for reward in rewards:
        if not _owner_can_spend_reward(reward, owner_account):
            continue
        self_eligible = _self_beneficiary_eligible(reward, owner_account)
        if not self_eligible and not reward.beneficiary_allowed:
            continue
        reward.recognition_self_eligible = self_eligible
        reward.recognition_requires_other_beneficiary = not self_eligible
        visible.append(reward)
    return visible
