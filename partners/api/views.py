from uuid import UUID

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from authorization.constants import PermissionCode
from authorization.selectors import has_direct_space_permission, space_ids_with_direct_permission
from organizations.models import Organization
from partners.permissions import user_can_view_partner_finance
from partners.selectors import (
    get_campaigns_visible_to,
    get_commissions_visible_to,
    get_partners_visible_to,
    get_payouts_visible_to,
    get_referral_codes_visible_to,
)
from partners.services import build_partner_metrics, cancel_payout, mark_payout_paid

from .serializers import (
    CampaignSerializer,
    CommissionSerializer,
    PartnerMetricsSerializer,
    PartnerSerializer,
    PayoutSerializer,
    ReferralCodeSerializer,
)
from .write_serializers import (
    CampaignCreateSerializer,
    PartnerCreateSerializer,
    PayoutCreateSerializer,
    PayoutPaidSerializer,
    ReferralCodeCreateSerializer,
)


def _organization_lookup(value):
    try:
        return {"pk": UUID(value)}
    except (ValueError, TypeError, AttributeError):
        return {"slug": value}


def _direct_organization(request, *permissions):
    if request.query_params.get("scope") != "space":
        return None
    value = str(request.query_params.get("organization") or "").strip()
    if not value:
        raise NotFound()
    ids = {
        organization_id
        for permission in permissions
        for organization_id in space_ids_with_direct_permission(request.user, permission)
    }
    # A personal Partner relation and Platform supervision never grant a
    # direct collective capability.
    return get_object_or_404(
        Organization.objects.filter(pk__in=ids), **_organization_lookup(value),
    )


def _organization_filter(queryset, request, lookup, *, financial=False):
    permissions = [PermissionCode.PARTNERS_FINANCE]
    if not financial:
        permissions.append(PermissionCode.PARTNERS_MANAGE)
    space = _direct_organization(request, *permissions)
    if space is not None:
        return queryset.filter(**{f"{lookup}__pk": space.pk})
    value = str(request.query_params.get("organization") or "").strip()
    if not value:
        return queryset
    # The legacy/global owner collection retains its existing narrowing only.
    return queryset.filter(**{
        f"{lookup}__{key}": item for key, item in _organization_lookup(value).items()
    })


def _require_same_scope(space, owner):
    if space is not None and space.pk != owner.pk:
        raise NotFound()


def _raise_service_error(exc):
    if isinstance(exc, DjangoPermissionDenied):
        raise PermissionDenied(str(exc)) from exc
    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, "message_dict"):
            raise ValidationError(exc.message_dict) from exc
        raise ValidationError(exc.messages) from exc
    raise exc


class PartnerListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(PartnerSerializer(_organization_filter(get_partners_visible_to(request.user), request, "organization"), many=True).data)

    def post(self, request):
        space = _direct_organization(request, PermissionCode.PARTNERS_MANAGE)
        serializer = PartnerCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        _require_same_scope(space, serializer.validated_data["organization"])
        try:
            partner = serializer.save()
        except (DjangoPermissionDenied, DjangoValidationError) as exc:
            _raise_service_error(exc)
        return Response(PartnerSerializer(partner).data, status=status.HTTP_201_CREATED)


class CampaignListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(CampaignSerializer(_organization_filter(get_campaigns_visible_to(request.user), request, "organization"), many=True).data)

    def post(self, request):
        space = _direct_organization(request, PermissionCode.PARTNERS_MANAGE)
        serializer = CampaignCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        _require_same_scope(space, serializer.validated_data["organization"])
        try:
            campaign = serializer.save()
        except (DjangoPermissionDenied, DjangoValidationError) as exc:
            _raise_service_error(exc)
        return Response(CampaignSerializer(campaign).data, status=status.HTTP_201_CREATED)


class ReferralCodeListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(ReferralCodeSerializer(_organization_filter(get_referral_codes_visible_to(request.user), request, "campaign__organization"), many=True).data)

    def post(self, request):
        space = _direct_organization(request, PermissionCode.PARTNERS_MANAGE)
        serializer = ReferralCodeCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        _require_same_scope(space, serializer.validated_data["campaign"].organization)
        try:
            referral = serializer.save()
        except (DjangoPermissionDenied, DjangoValidationError) as exc:
            _raise_service_error(exc)
        return Response(ReferralCodeSerializer(referral).data, status=status.HTTP_201_CREATED)


class CommissionListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(CommissionSerializer(_organization_filter(get_commissions_visible_to(request.user), request, "campaign__organization", financial=True), many=True).data)


class PayoutListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(PayoutSerializer(_organization_filter(get_payouts_visible_to(request.user), request, "organization", financial=True), many=True).data)

    def post(self, request):
        space = _direct_organization(request, PermissionCode.PARTNERS_FINANCE)
        serializer = PayoutCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        _require_same_scope(space, serializer.validated_data["partner"].organization)
        try:
            payout = serializer.save()
        except (DjangoPermissionDenied, DjangoValidationError) as exc:
            _raise_service_error(exc)
        return Response(PayoutSerializer(payout).data, status=status.HTTP_201_CREATED)


class PayoutMarkPaidAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        space = _direct_organization(request, PermissionCode.PARTNERS_FINANCE)
        payouts = get_payouts_visible_to(request.user)
        if space is not None:
            payouts = payouts.filter(organization=space)
        payout = get_object_or_404(payouts, pk=pk)
        serializer = PayoutPaidSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payout = mark_payout_paid(
                payout=payout,
                actor=request.user,
                reference=serializer.validated_data.get("reference", ""),
            )
        except (DjangoPermissionDenied, DjangoValidationError) as exc:
            _raise_service_error(exc)
        return Response(PayoutSerializer(payout).data)


class PayoutCancelAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        space = _direct_organization(request, PermissionCode.PARTNERS_FINANCE)
        payouts = get_payouts_visible_to(request.user)
        if space is not None:
            payouts = payouts.filter(organization=space)
        payout = get_object_or_404(payouts, pk=pk)
        try:
            payout = cancel_payout(payout=payout, actor=request.user)
        except (DjangoPermissionDenied, DjangoValidationError) as exc:
            _raise_service_error(exc)
        return Response(PayoutSerializer(payout).data)


class PartnerMetricsAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        partner = get_object_or_404(
            _organization_filter(get_partners_visible_to(request.user), request, "organization"), pk=pk
        )
        if request.query_params.get("scope") == "space":
            finance_visible = has_direct_space_permission(
                request.user, partner.organization, PermissionCode.PARTNERS_FINANCE
            )
        else:
            finance_visible = user_can_view_partner_finance(request.user, partner.organization) or partner.user_id == request.user.pk
        payload = build_partner_metrics(partner, finance_visible=finance_visible)
        return Response(PartnerMetricsSerializer(payload).data)
