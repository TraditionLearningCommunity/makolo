from collections.abc import Mapping

from django.core.exceptions import ValidationError as DomainValidationError, PermissionDenied
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .forms import PersonalOccurrenceTimingForm
from .models import OccurrenceStatus
from .personal_occurrence import can_prepare_personal_occurrences, personal_occurrence_draft_item, prepare_personal_occurrence
from .selectors import personal_operating_activities


def _activity_for_request(request, activity_id):
    activity = get_object_or_404(personal_operating_activities(request.user), pk=activity_id)
    if not can_prepare_personal_occurrences(request.user, activity):
        raise PermissionDenied("Préparation de cette date non autorisée.")
    return activity


def _timing(request):
    if not isinstance(request.data, Mapping) or set(request.data) - set(PersonalOccurrenceTimingForm.base_fields):
        raise serializers.ValidationError({"detail": "Champs de date non autorisés."})
    form = PersonalOccurrenceTimingForm(request.data)
    if not form.is_valid():
        raise serializers.ValidationError(form.errors.get_json_data())
    return form.cleaned_data


def _response(occurrence, *, code=200):
    response = Response(personal_occurrence_draft_item(occurrence), status=code)
    response["Cache-Control"] = "private, no-store"
    return response


def _command(request, activity_id, action, pk=None, **timing):
    try:
        occurrence = prepare_personal_occurrence(
            actor=request.user, activity_id=activity_id, action=action,
            occurrence_id=pk, **timing,
        )
    except DomainValidationError as exc:
        raise serializers.ValidationError({"detail": exc.messages}) from exc
    return _response(occurrence, code=status.HTTP_201_CREATED if action == "create" else 200)


class PersonalOccurrenceCollectionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, activity_id):
        activity = _activity_for_request(request, activity_id)
        rows = activity.occurrences.filter(schedule__isnull=True, status__in=[OccurrenceStatus.DRAFT, OccurrenceStatus.CANCELLED])
        try:
            offset = int(request.query_params.get("offset", 0))
            limit = int(request.query_params.get("limit", 20))
        except (ValueError, TypeError) as exc:
            raise serializers.ValidationError("Pagination invalide.") from exc
        if offset < 0 or not 1 <= limit <= 50:
            raise serializers.ValidationError("Pagination invalide.")
        total = rows.count()
        items = [personal_occurrence_draft_item(row) for row in rows[offset:offset+limit]]
        response = Response({"items": items, "page": {"offset": offset, "limit": limit, "count": total, "has_more": offset+len(items)<total}})
        response["Cache-Control"] = "private, no-store"
        return response

    def post(self, request, activity_id):
        return _command(request, activity_id, "create", **_timing(request))


class PersonalOccurrenceDraftAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, activity_id, pk):
        activity = _activity_for_request(request, activity_id)
        return _response(get_object_or_404(activity.occurrences, pk=pk, schedule__isnull=True, status=OccurrenceStatus.DRAFT))

    def put(self, request, activity_id, pk):
        return _command(request, activity_id, "reschedule", pk=pk, **_timing(request))


class PersonalOccurrenceCancelAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, activity_id, pk):
        if request.data:
            raise serializers.ValidationError({"detail": "L'annulation ne modifie aucun autre champ."})
        return _command(request, activity_id, "cancel", pk=pk)
