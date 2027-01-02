from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone

from core.api.projections import projection_envelope
from .personal_contexts import personal_scanner_occurrence_items, personal_scanner_occurrences


class PersonalScannerOccurrenceListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            offset = int(request.query_params.get("offset", 0))
            limit = int(request.query_params.get("limit", 20))
        except (ValueError, TypeError) as exc:
            raise serializers.ValidationError("Pagination invalide.") from exc
        if offset < 0 or not 1 <= limit <= 50:
            raise serializers.ValidationError("Pagination invalide.")
        queryset = personal_scanner_occurrences(request.user)
        rows = list(queryset[offset:offset+limit+1])
        data = {
            "items": personal_scanner_occurrence_items(request.user, rows[:limit]),
            "page": {"offset": offset, "limit": limit, "has_more": len(rows) > limit},
        }
        response = Response(projection_envelope(
            projection="personal.scanner.occurrences", data=data,
            generated_at=timezone.now(), scope="authorized",
        ))
        response["Cache-Control"] = "private, no-store"
        return response
