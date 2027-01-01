"""Resolve one owner in the selected, current Work context."""
from django.http import Http404
from activities.models import Activity
from activities.space_occurrence import can_prepare_space_occurrences
from .api.space_work_projection import build_space_work_projection


def scoped_space_occurrence_activity(actor, space, activity_id, responsibility):
    projection = build_space_work_projection(profile=actor, space=space,
        responsibility_key=responsibility, source_kind="activity", source_id=str(activity_id))
    selection = (projection or {}).get("selection")
    if not selection or selection.get("source") != {"kind": "activity", "id": str(activity_id)}:
        raise Http404
    activity = Activity.objects.filter(pk=activity_id, space=space).first()
    if activity is None or "manage" not in selection.get("capabilities", ()) or not can_prepare_space_occurrences(actor, activity, space):
        raise Http404
    return activity
