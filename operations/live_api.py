from uuid import UUID

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from activities.models import Occurrence

from .occurrence_live import resolve_occurrence_live, resolve_occurrence_readiness_for_viewer


def _occurrence(occurrence_id):
    return get_object_or_404(
        Occurrence.objects.select_related("activity", "activity__space"),
        pk=occurrence_id,
    )


class OccurrenceOperationalReadinessAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, occurrence_id):
        occurrence = _occurrence(occurrence_id)
        territory = request.query_params.get("territory")
        if territory is not None:
            # Additive owner-scoped read. The original unscoped resolver is
            # intentionally unchanged for consumers of the legacy endpoint.
            payload = self._scoped_readiness(request, occurrence, territory)
            if payload is None:
                return Response(status=status.HTTP_404_NOT_FOUND)
            response = Response(payload)
            response["Cache-Control"] = "private, no-store"
            response["X-Content-Type-Options"] = "nosniff"
            return response
        payload = resolve_occurrence_readiness_for_viewer(occurrence=occurrence, actor=request.user)
        if payload is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        return Response(payload)

    def _scoped_readiness(self, request, occurrence, territory):
        from .occurrence_experience import resolve_occurrence_experience
        from .participant_occurrence_live import resolve_participant_occurrence_live

        if territory not in {"participant", "organizer", "platform"}:
            return None
        raw_space = request.query_params.get("actor_space")
        try:
            actor_space_id = UUID(raw_space) if raw_space is not None else None
        except (ValueError, TypeError, AttributeError):
            return None
        now = timezone.now()
        if territory == "participant":
            if actor_space_id is not None:
                return None
            section = resolve_participant_occurrence_live(
                occurrence=occurrence, actor=request.user, observed_at=now,
            )
        else:
            projection = resolve_occurrence_experience(
                occurrence=occurrence, viewer=request.user, surface="day_of",
                observed_at=now, actor_space_id=actor_space_id,
            )
            section = (projection or {}).get("sections", {}).get(territory)
        if section is None:
            return None
        facts = section.get("operational_readiness")
        if facts is None:
            return None
        return {
            "perspective": section["perspective"],
            "territory": territory,
            "actor_space_id": str(actor_space_id) if actor_space_id else None,
            **facts,
        }


class OccurrenceLiveAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, occurrence_id):
        occurrence = _occurrence(occurrence_id)
        payload = resolve_occurrence_live(occurrence=occurrence, actor=request.user)
        if payload is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        return Response(payload)
