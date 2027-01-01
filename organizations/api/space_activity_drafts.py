from collections.abc import Mapping

from django.core.exceptions import ValidationError as DomainValidationError
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from activities.forms import PersonalActivityDraftForm
from activities.space_activity_draft import (
    StaleActivityDraft, prepare_space_activity_draft, space_activity_draft_item,
)
from ..space_activity_draft_context import scoped_space_generic_activity
from .workspace_projection import workspace_spaces


class SpaceActivityDraftBase(APIView):
    permission_classes = [IsAuthenticated]

    def context(self, request, slug, activity_id):
        space = get_object_or_404(workspace_spaces(request.user), slug=slug)
        responsibility = (request.query_params.get("responsibility") or "all").strip()
        return space, scoped_space_generic_activity(request.user, space, activity_id, responsibility)

    def response(self, activity, space, code=200):
        result = Response({"space": {"id": str(space.pk), "slug":space.slug},
            "archetype": space.archetype, "activity": space_activity_draft_item(activity)}, status=code)
        result["Cache-Control"] = "private, no-store"
        return result

    def command(self, request, slug, activity_id, action):
        space, activity = self.context(request, slug, activity_id)
        data = request.data
        allowed = set(PersonalActivityDraftForm.base_fields) | {"revision"} if action == "edit" else {"revision", "confirm"}
        if not isinstance(data, Mapping) or set(data) != allowed or not isinstance(data.get("revision"),str):
            raise ValidationError("Champs de brouillon non autorisés.")
        fields = {}
        if action == "edit":
            form = PersonalActivityDraftForm(data)
            if not form.is_valid():
                raise ValidationError(form.errors.get_json_data())
            fields = form.cleaned_data
        elif data.get("confirm") is not True:
            raise ValidationError("Confirmez explicitement la publication.")
        try:
            updated = prepare_space_activity_draft(actor=request.user, space=space,
                activity_id=activity.pk, action=action, revision=data["revision"], **fields)
        except StaleActivityDraft as exc:
            r = Response({"detail": exc.messages}, status=409)
            r["Cache-Control"] = "private, no-store"
            return r
        except DomainValidationError as exc:
            raise ValidationError(exc.messages) from exc
        return self.response(updated, space)


class SpaceActivityDraftDetail(SpaceActivityDraftBase):
    def get(self, request, slug, activity_id):
        space, activity = self.context(request, slug, activity_id)
        return self.response(activity, space)

    def patch(self, request, slug, activity_id):
        return self.command(request, slug, activity_id, "edit")


class SpaceActivityDraftPublish(SpaceActivityDraftBase):
    def post(self, request, slug, activity_id):
        return self.command(request, slug, activity_id, "publish")
