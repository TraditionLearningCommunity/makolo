from collections.abc import Mapping
from django.core.exceptions import ValidationError as DomainValidationError
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from activities.forms import PersonalOccurrenceTimingForm
from activities.models import OccurrenceStatus
from activities.space_occurrence import prepare_space_occurrence, space_occurrence_draft_item
from ..space_occurrence_context import scoped_space_occurrence_activity
from .workspace_projection import workspace_spaces


class SpaceOccurrenceDraftBase(APIView):
    permission_classes = [IsAuthenticated]

    def context(self, request, slug, activity_id):
        space = get_object_or_404(workspace_spaces(request.user), slug=slug)
        responsibility = (request.query_params.get("responsibility") or "all").strip()
        return space, scoped_space_occurrence_activity(request.user, space, activity_id, responsibility)

    def response(self, data, code=200):
        result = Response(data, status=code)
        result["Cache-Control"] = "private, no-store"
        return result

    def command(self, request, slug, activity_id, action, pk=None):
        space, activity = self.context(request, slug, activity_id)
        data = request.data
        timing = {}
        allowed = set(PersonalOccurrenceTimingForm.base_fields)
        if action == "create":
            allowed.add("creation_ref")
        if action == "cancel":
            allowed = set()
        if not isinstance(data, Mapping) or set(data) - allowed:
            raise ValidationError("Champs de date non autorisés.")
        if action != "cancel":
            form = PersonalOccurrenceTimingForm(data)
            if not form.is_valid():
                raise ValidationError(form.errors.get_json_data())
            timing = form.cleaned_data
        try:
            occurrence = prepare_space_occurrence(actor=request.user, space=space, activity_id=activity.pk,
                action=action, occurrence_id=pk, creation_ref=data.get("creation_ref"), **timing)
        except DomainValidationError as exc:
            raise ValidationError(exc.messages) from exc
        # Same response status on an exact creation replay; canonical identity is stable.
        return self.response(space_occurrence_draft_item(occurrence), 201 if action=="create" else 200)


class SpaceOccurrenceDraftCollection(SpaceOccurrenceDraftBase):
    def get(self, request, slug, activity_id):
        space, activity = self.context(request, slug, activity_id)
        try:
            offset = int(request.query_params.get("offset", "0"))
            if offset < 0 or offset > 10000:
                raise ValueError()
        except ValueError as exc:
            raise ValidationError("Décalage invalide.") from exc
        rows = list(activity.occurrences.filter(schedule__isnull=True, status__in=[OccurrenceStatus.DRAFT, OccurrenceStatus.CANCELLED])[offset:offset+21])
        return self.response({"archetype": space.archetype,
            "activity": {"id": str(activity.pk), "title": activity.title},
            "items": [space_occurrence_draft_item(row) for row in rows[:20]],
            "offset": offset, "has_more": len(rows)>20})

    def post(self, request, slug, activity_id):
        return self.command(request, slug, activity_id, "create")


class SpaceOccurrenceDraftDetail(SpaceOccurrenceDraftBase):
    def patch(self, request, slug, activity_id, pk):
        return self.command(request, slug, activity_id, "reschedule", pk)


class SpaceOccurrenceDraftCancel(SpaceOccurrenceDraftBase):
    def post(self, request, slug, activity_id, pk):
        return self.command(request, slug, activity_id, "cancel", pk)
