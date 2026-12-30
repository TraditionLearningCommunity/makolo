from collections.abc import Mapping

from django.core.exceptions import PermissionDenied as DomainPermissionDenied, ValidationError as DomainValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.projections import projection_envelope
from .models import RequestStatus
from .personal_requests import personal_received_requests, personal_request_decide_ids, personal_request_item
from .services import decide_personal_received_request


def _response(data, *, status=200):
    response = Response(data, status=status)
    response["Cache-Control"] = "private, no-store"
    return response


class PersonalReceivedRequestListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        state = request.query_params.get("state", RequestStatus.PENDING)
        if state not in {"all", *RequestStatus.values}:
            raise serializers.ValidationError({"state": "État inconnu."})
        try:
            offset = int(request.query_params.get("offset", 0))
            limit = int(request.query_params.get("limit", 20))
        except (ValueError, TypeError) as exc:
            raise serializers.ValidationError("Pagination invalide.") from exc
        if offset < 0 or not 1 <= limit <= 50:
            raise serializers.ValidationError("Pagination invalide.")
        queryset = personal_received_requests(request.user)
        if state != "all":
            queryset = queryset.filter(status=state)
        decide_ids = personal_request_decide_ids(request.user)
        now = timezone.now()
        total = queryset.count()
        items = [personal_request_item(row, decide_ids=decide_ids, observed_at=now) for row in queryset[offset:offset+limit]]
        return _response(projection_envelope(
            projection="personal.received_requests",
            data={"items": items, "page": {"offset": offset, "limit": limit, "count": total, "has_more": offset+len(items)<total}},
            generated_at=now, scope="authorized",
        ))


class PersonalReceivedRequestAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        owner = get_object_or_404(personal_received_requests(request.user), pk=pk)
        return _response(personal_request_item(owner, decide_ids=personal_request_decide_ids(request.user)))

    def post(self, request, pk):
        owner = get_object_or_404(personal_received_requests(request.user), pk=pk)
        decision = request.data.get("decision") if isinstance(request.data, Mapping) else None
        if not isinstance(decision, str) or set(request.data) != {"decision"} or decision not in {"approve", "reject"}:
            raise serializers.ValidationError({"decision": "Décision inconnue."})
        try:
            decided = decide_personal_received_request(request=owner, actor=request.user, decision=decision)
        except DomainPermissionDenied:
            return _response({"detail": "Décision non autorisée."}, status=403)
        except DomainValidationError as exc:
            return _response({"detail": "; ".join(exc.messages)}, status=409)
        decided.refresh_from_db()
        result = personal_request_item(decided, decide_ids=personal_request_decide_ids(request.user))
        result["confirmed_by_owner"] = True
        return _response(result)
