"""Resolve a manageable generic Activity in the selected, current Work context."""
from django.http import Http404
from activities.models import Activity, ActivityStatus
from activities.space_activity_draft import can_manage_space_generic_activity
from .api.space_work_projection import build_space_work_projection


def scoped_space_generic_activity(actor, space, activity_id, responsibility):
    projection = build_space_work_projection(profile=actor, space=space,
        responsibility_key=responsibility, source_kind="activity", source_id=str(activity_id))
    selection = (projection or {}).get("selection")
    if not selection or selection.get("source") != {"kind": "activity", "id": str(activity_id)}:
        raise Http404
    activity = Activity.objects.filter(pk=activity_id, space=space).first()
    if (activity is None or activity.status not in {ActivityStatus.DRAFT, ActivityStatus.PUBLISHED}
            or "manage" not in selection.get("capabilities", ())
            or not can_manage_space_generic_activity(actor, activity, space)):
        raise Http404
    return activity
