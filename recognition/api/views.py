from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from django.db import IntegrityError
from django.urls import reverse

from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from recognition.economy import accept_redemption, decline_redemption, matching_redemption, redeem_reward
from recognition.beneficiaries import gift_profile_actionable, resolve_gift_profile
from recognition.models import RecognitionRedemption, RedemptionStatus
from recognition.valuation import credit_money_equivalent
from recognition.presentation import reward_spend_presentation, reward_self_actionable
from recognition.selectors import (
    account_for_profile,
    account_for_space,
    active_rewards,
    redemptions_requiring_beneficiary_response,
)
from recognition.services import get_or_create_account
from authorization.constants import PermissionCode
from authorization.selectors import has_direct_space_permission
from organizations.models import Organization


PERSONAL_RECOGNITION_LIMIT = 50


def _raise_service(exc):
    if hasattr(exc, "message_dict"):
        raise ValidationError(exc.message_dict) from exc
    raise ValidationError(getattr(exc, "messages", [str(exc)])) from exc


def _reward_payload(reward, *, allow_redeem=None, redeem_url=None, owner_account=None):
    may_spend = allow_redeem is not False
    self_eligible = bool(
        getattr(reward, "recognition_self_eligible", False)
        and (owner_account is None or reward_self_actionable(reward, owner_account))
    )
    if allow_redeem is None:
        allow_redeem = self_eligible
    else:
        allow_redeem = bool(allow_redeem and self_eligible)
    capabilities = ["redeem"] if allow_redeem else []
    links = {}
    if allow_redeem:
        links["redeem"] = redeem_url or reverse(
            "recognition_api:reward-redeem",
            kwargs={"reward_id": reward.pk},
        )
    can_gift = may_spend and owner_account is not None and gift_profile_actionable(reward)
    if can_gift:
        capabilities.append("gift_profile")
        links["gift_profile"] = redeem_url or reverse(
            "recognition_api:reward-redeem", kwargs={"reward_id": reward.pk},
        )
    return {
        "presentation": reward_spend_presentation(reward),
        "id": str(reward.pk),
        "code": reward.code,
        "version": reward.version,
        "name": reward.name,
        "description": reward.description or None,
        "kind": reward.kind,
        "kind_label": reward.get_kind_display(),
        "points_cost": reward.points_cost,
        "validity": {
            "state": "available",
            "valid_from": reward.valid_from,
            "valid_until": reward.valid_until,
        },
        "beneficiary_allowed": bool(reward.beneficiary_allowed),
        "acceptance_required": bool(reward.acceptance_required),
        "self_eligible": self_eligible,
        "requires_other_beneficiary": bool(
            getattr(reward, "recognition_requires_other_beneficiary", False)
        ),
        "capabilities": capabilities,
        "links": links,
    }


def _redemption_payload(redemption, *, incoming=False, decision_links=None):
    consent_state = (redemption.fulfillment_snapshot or {}).get("consent_state")
    capabilities = []
    links = {}
    if incoming and redemption.status == "requested" and consent_state == "pending":
        capabilities = ["accept", "decline"]
        links = decision_links or {
            "accept": reverse(
                "recognition_api:redemption-decision",
                kwargs={"redemption_id": redemption.pk, "decision": "accept"},
            ),
            "decline": reverse(
                "recognition_api:redemption-decision",
                kwargs={"redemption_id": redemption.pk, "decision": "decline"},
            ),
        }
    return {
        "id": str(redemption.pk),
        "reward": {
            "id": str(redemption.reward_id),
            "name": redemption.reward.name,
            "kind": redemption.reward.kind,
        },
        "points_cost": redemption.points_cost,
        "status": redemption.status,
        "status_label": redemption.get_status_display(),
        "consent_state": consent_state,
        "created_at": redemption.created_at,
        "fulfilled_at": redemption.fulfilled_at,
        "capabilities": capabilities,
        "links": links,
    }


def _account_payload(account):
    if account is None:
        return None
    return {
        "id": str(account.pk),
        "points_balance": account.points_balance,
        "pending_points": account.pending_points,
        "lifetime_earned": account.lifetime_earned,
        "lifetime_spent": account.lifetime_spent,
        "unit": "recognition_credit",
        "currency": None,
    }


def _ledger_payload(entry):
    return {
        "id": str(entry.pk),
        "kind": entry.kind,
        "credits_delta": entry.points,
        "description": entry.description,
        "created_at": entry.created_at,
    }


class MyRecognitionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        account = account_for_profile(request.user)
        rewards = (
            active_rewards(owner_account=account)[:PERSONAL_RECOGNITION_LIMIT]
            if account is not None
            else []
        )
        incoming = list(redemptions_requiring_beneficiary_response(request.user)[:50])

        achievements = []
        owned = []
        recent_activity = []
        if account is not None:
            achievements = [
                {
                    "id": str(grant.pk),
                    "achievement": {
                        "id": str(grant.achievement_id),
                        "code": grant.achievement.code,
                        "name": grant.achievement.name,
                        "badge_label": grant.achievement.badge_label or None,
                    },
                    "granted_at": grant.granted_at,
                }
                for grant in account.achievement_grants.select_related("achievement").order_by(
                    "-granted_at", "id"
                )[:50]
            ]
            owned = list(
                RecognitionRedemption.objects.filter(owner_account=account)
                .select_related("reward")
                .order_by("-created_at", "-id")[:50]
            )
            recent_activity = [
                _ledger_payload(entry)
                for entry in account.ledger_entries.order_by("-created_at", "-id")[:20]
            ]

        received = list(
            RecognitionRedemption.objects.filter(beneficiary_profile=request.user)
            .select_related("reward")
            .order_by("-created_at", "-id")[:50]
        )

        response = Response(
            {
                "summary": {
                    "kind": "recognition",
                    "unit": "recognition_credit",
                    "is_currency": False,
                    "available_credits": account.points_balance if account is not None else 0,
                    "pending_credits": account.pending_points if account is not None else 0,
                    "needs_response": bool(incoming),
                },
                "account": _account_payload(account),
                "monetary_equivalent": credit_money_equivalent(account),
                "achievements": achievements,
                "rewards": [_reward_payload(reward, owner_account=account) for reward in rewards],
                "incoming": [
                    _redemption_payload(redemption, incoming=True)
                    for redemption in incoming
                ],
                "redemptions": [
                    _redemption_payload(redemption)
                    for redemption in owned
                ],
                "recent_activity": recent_activity,
                "benefits_received": [
                    _redemption_payload(
                        redemption,
                        incoming=(
                            redemption.beneficiary_profile_id == request.user.pk
                            and redemption.status == "requested"
                            and (redemption.fulfillment_snapshot or {}).get("consent_state")
                            == "pending"
                        ),
                    )
                    for redemption in received
                ],
                "capabilities": ["view_history"] if recent_activity else [],
                "links": {"self": reverse("recognition_api:me")},
            }
        )
        response["Cache-Control"] = "private, no-store"
        return response


def _redemption_inputs(request):
    key = str(request.data.get("idempotency_key") or "").strip()
    if not key or len(key) > 180:
        raise ValidationError({"idempotency_key": "Une clé d'idempotence valide est obligatoire."})
    cost = request.data.get("expected_points_cost")
    if cost is not None:
        if isinstance(cost, bool) or not str(cost).isdigit() or len(str(cost)) > 19:
            raise ValidationError({"expected_points_cost": "Coût attendu invalide."})
        cost = int(cost)
        if cost < 1 or cost > 2**63 - 1:
            raise ValidationError({"expected_points_cost": "Coût attendu invalide."})
    gift_ref = request.data.get("beneficiary_public_profile_id")
    if "beneficiary_public_profile_id" in request.data and (not gift_ref or cost is None):
        raise ValidationError({"beneficiary": "Bénéficiaire et coût attendus obligatoires."})
    if gift_ref and (request.data.get("beneficiary_profile_id") or request.data.get("beneficiary_space_id")):
        raise ValidationError({"beneficiary": "Choisissez un seul bénéficiaire."})
    return key, cost, gift_ref


def _redeem_response(redemption, *, created, gift_ref=None):
    payload = _redemption_payload(redemption)
    if gift_ref:
        # This is the selected public reference after the exact owner/reward/
        # beneficiary match; do not reveal raw User UUIDs or other balances.
        payload["beneficiary_public_profile_id"] = str(gift_ref)
    response = Response(payload, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)
    response["Cache-Control"] = "private, no-store"
    return response


def _execute_redemption(*, account, reward_id, key, cost, actor, profile, space=None, gift_ref=None):
    existing = RecognitionRedemption.objects.filter(idempotency_key=key).select_related("reward").first()
    try:
        if existing:
            redemption = matching_redemption(
                existing, owner_account=account, reward_id=reward_id,
                beneficiary_profile=profile, beneficiary_space=space, expected_cost=cost,
            )
            return _redeem_response(redemption, created=False, gift_ref=gift_ref)
        reward = next((candidate for candidate in active_rewards(owner_account=account)
                       if candidate.pk == reward_id), None)
        if reward is None:
            raise NotFound("Cette possibilité n'est pas disponible.")
        if gift_ref and not gift_profile_actionable(reward):
            raise NotFound("Ce bénéficiaire n'est pas disponible pour cet avantage.")
        # The former Profile API offered only self-benefits; preserve that
        # validation except when a selected recipient was explicitly provided.
        if account.profile_id and not gift_ref and not bool(getattr(reward, "recognition_self_eligible", False)):
            raise NotFound("Cette possibilité n'est pas disponible pour ce Profil.")
        redemption, created = redeem_reward(
            owner_account=account, reward=reward, idempotency_key=key,
            actor_profile=actor, beneficiary_profile=profile, beneficiary_space=space,
            expected_cost=cost, return_created=True,
        )
    except DjangoValidationError as exc:
        _raise_service(exc)
    except IntegrityError as exc:
        raise ValidationError({"idempotency_key": "Cette utilisation n'a pas pu être confirmée."}) from exc
    return _redeem_response(redemption, created=created, gift_ref=gift_ref)


class RecognitionRewardRedeemAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, reward_id):
        key, cost, gift_ref = _redemption_inputs(request)
        if request.data.get("beneficiary_profile_id") or request.data.get("beneficiary_space_id"):
            raise ValidationError({"beneficiary": "Sélectionnez un bénéficiaire disponible."})
        try:
            profile = resolve_gift_profile(gift_ref) if gift_ref else request.user
        except DjangoValidationError as exc:
            _raise_service(exc)
        if gift_ref and profile.pk == request.user.pk:
            raise ValidationError({"beneficiary": "Utilisez l'action personnelle pour vous-même."})
        account = get_or_create_account(profile=request.user)
        return _execute_redemption(account=account, reward_id=reward_id, key=key, cost=cost,
                                   actor=request.user, profile=profile, gift_ref=gift_ref)


class RecognitionRedemptionDecisionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, redemption_id, decision):
        if decision not in {"accept", "decline"}:
            raise NotFound()

        redemption = get_object_or_404(
            redemptions_requiring_beneficiary_response(request.user),
            pk=redemption_id,
        )
        try:
            if decision == "accept":
                redemption = accept_redemption(
                    redemption=redemption,
                    beneficiary_profile=request.user,
                    actor_profile=request.user,
                )
            else:
                redemption = decline_redemption(
                    redemption=redemption,
                    beneficiary_profile=request.user,
                    actor_profile=request.user,
                )
        except DjangoValidationError as exc:
            _raise_service(exc)

        response = Response(_redemption_payload(redemption))
        response["Cache-Control"] = "private, no-store"
        return response



def _space_for_recognition(actor, space_id, *, spend=False):
    space = Organization.objects.filter(pk=space_id).first()
    if space is None:
        raise NotFound()
    code = (
        PermissionCode.SPACE_RECOGNITION_SPEND
        if spend
        else PermissionCode.SPACE_RECOGNITION_VIEW
    )
    allowed = has_direct_space_permission(actor, space, code)
    if not allowed and not spend:
        allowed = has_direct_space_permission(
            actor,
            space,
            PermissionCode.SPACE_RECOGNITION_SPEND,
        )
    if not allowed:
        raise NotFound()
    return space


class SpaceRecognitionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, space_id):
        space = _space_for_recognition(request.user, space_id)
        account = account_for_space(space)
        can_spend = has_direct_space_permission(
            request.user,
            space,
            PermissionCode.SPACE_RECOGNITION_SPEND,
        )
        rewards = active_rewards(owner_account=account)[:PERSONAL_RECOGNITION_LIMIT] if account else []
        incoming = []
        owned = []
        received = []
        recent_activity = []
        achievements = []

        if account:
            owned = list(
                RecognitionRedemption.objects.filter(owner_account=account)
                .select_related("reward")
                .order_by("-created_at", "-id")[:50]
            )
            recent_activity = [
                _ledger_payload(entry)
                for entry in account.ledger_entries.order_by("-created_at", "-id")[:20]
            ]
            achievements = [
                {
                    "id": str(grant.pk),
                    "achievement": {
                        "id": str(grant.achievement_id),
                        "code": grant.achievement.code,
                        "name": grant.achievement.name,
                        "badge_label": grant.achievement.badge_label or None,
                    },
                    "granted_at": grant.granted_at,
                }
                for grant in account.achievement_grants.select_related("achievement").order_by("-granted_at", "id")[:50]
            ]

        if can_spend:
            incoming = list(
                RecognitionRedemption.objects.filter(
                    beneficiary_space=space,
                    status=RedemptionStatus.REQUESTED,
                    fulfillment_snapshot__consent_state="pending",
                )
                .select_related("reward")
                .order_by("created_at", "id")[:50]
            )

        received = list(
            RecognitionRedemption.objects.filter(beneficiary_space=space)
            .select_related("reward")
            .order_by("-created_at", "-id")[:50]
        )

        response = Response({
            "space": {"id": str(space.pk), "slug": space.slug, "name": space.name},
            "summary": {
                "kind": "recognition",
                "unit": "recognition_credit",
                "is_currency": False,
                "available_credits": account.points_balance if account else 0,
                "pending_credits": account.pending_points if account else 0,
                "needs_response": bool(incoming),
            },
            "account": _account_payload(account),
            "monetary_equivalent": credit_money_equivalent(account),
            "achievements": achievements,
            "rewards": [
                _reward_payload(
                    reward,
                    allow_redeem=can_spend,
                    owner_account=account,
                    redeem_url=f"/api/v1/recognition/spaces/{space.pk}/rewards/{reward.pk}/redeem/",
                )
                for reward in rewards
            ],
            "incoming": [
                _redemption_payload(
                    row,
                    incoming=True,
                    decision_links={
                        "accept": f"/api/v1/recognition/spaces/{space.pk}/redemptions/{row.pk}/accept/",
                        "decline": f"/api/v1/recognition/spaces/{space.pk}/redemptions/{row.pk}/decline/",
                    },
                )
                for row in incoming
            ],
            "redemptions": [_redemption_payload(row) for row in owned],
            "recent_activity": recent_activity,
            "benefits_received": [_redemption_payload(row) for row in received],
            "capabilities": ["view"] + (["spend", "respond"] if can_spend else []),
            "links": {"self": f"/api/v1/recognition/spaces/{space.pk}/"},
        })
        response["Cache-Control"] = "private, no-store"
        return response


class SpaceRecognitionRewardRedeemAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, space_id, reward_id):
        space = _space_for_recognition(request.user, space_id, spend=True)
        key, cost, gift_ref = _redemption_inputs(request)
        account = get_or_create_account(space=space)
        profile = None
        target = space
        profile_id = request.data.get("beneficiary_profile_id")
        target_space_id = request.data.get("beneficiary_space_id")
        if profile_id and target_space_id:
            raise ValidationError({"beneficiary": "Choisissez un seul bénéficiaire."})
        try:
            if profile_id:
                profile_id = UUID(str(profile_id))
            if target_space_id:
                target_space_id = UUID(str(target_space_id))
        except (ValueError, TypeError, AttributeError):
            raise ValidationError({"beneficiary": "Ce bénéficiaire n’est pas disponible."})
        try:
            if gift_ref:
                profile = resolve_gift_profile(gift_ref)
                target = None
            elif profile_id:
                profile = get_object_or_404(get_user_model(), pk=profile_id)
                target = None
            elif target_space_id:
                target = get_object_or_404(Organization, pk=target_space_id)
        except DjangoValidationError as exc:
            _raise_service(exc)
        return _execute_redemption(account=account, reward_id=reward_id, key=key, cost=cost,
                                   actor=request.user, profile=profile, space=target, gift_ref=gift_ref)


class SpaceRecognitionRedemptionDecisionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, space_id, redemption_id, decision):
        space = _space_for_recognition(request.user, space_id, spend=True)
        if decision not in {"accept", "decline"}:
            raise NotFound()

        redemption = get_object_or_404(
            RecognitionRedemption.objects.select_related("reward").filter(
                beneficiary_space=space,
                status=RedemptionStatus.REQUESTED,
                fulfillment_snapshot__consent_state="pending",
            ),
            pk=redemption_id,
        )
        try:
            if decision == "accept":
                redemption = accept_redemption(
                    redemption=redemption,
                    beneficiary_space=space,
                    actor_profile=request.user,
                )
            else:
                redemption = decline_redemption(
                    redemption=redemption,
                    beneficiary_space=space,
                    actor_profile=request.user,
                )
        except DjangoValidationError as exc:
            _raise_service(exc)

        response = Response(_redemption_payload(redemption))
        response["Cache-Control"] = "private, no-store"
        return response
