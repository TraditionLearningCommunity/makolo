"""Current owner visibility for a saved Activity, not authority from a bookmark."""
from django.db.models import Q

from activities.models import Activity, ActivityStatus, ActivityVisibility
from groups.selectors import filter_queryset_by_activity_group_eligibility
from organizations.models import OrganizationVerificationStatus, SpaceLifecycle


def public_bookmark_activities():
    return (
        Activity.objects.filter(status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC)
        .filter(Q(space__isnull=True) | Q(space__lifecycle=SpaceLifecycle.ACTIVE))
        .exclude(space__verification_status=OrganizationVerificationStatus.SUSPENDED)
    )


def visible_bookmark_activities(profile):
    return filter_queryset_by_activity_group_eligibility(
        public_bookmark_activities(), profile, activity_id_field="pk"
    )
