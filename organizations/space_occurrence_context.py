"""Resolve one eligible draft-date owner in the selected Work context."""
from django.http import Http404
from activities.models import ActivityStatus
from .space_activity_draft_context import scoped_space_generic_activity


def scoped_space_occurrence_activity(actor, space, activity_id, responsibility):
    activity = scoped_space_generic_activity(actor, space, activity_id, responsibility)
    if activity.status != ActivityStatus.DRAFT:
        raise Http404
    return activity
