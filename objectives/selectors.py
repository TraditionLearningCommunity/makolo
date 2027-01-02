from django.contrib.auth import get_user_model
from django.db.models import Count, OuterRef, Prefetch, Q

from authorization.constants import PermissionCode
from authorization.models import AuthorityScope
from authorization.selectors import current_mandates
from authorization.services import activity_ids_with_permission, dossier_ids_with_permission, project_ids_with_permission, space_ids_with_permission
from journeys.models import Journey
from organizations.models import TeamMembershipStatus
from readiness.selectors import readiness_queryset

from .models import Dossier, DossierAssignment, DossierAssignmentStatus, DossierJourneyDependency, DossierJourneyDependencyState, DossierJourneyLink, Project, ProjectDossierLink


User = get_user_model()


def dossiers_for_profile(profile):
    if not getattr(profile, "is_authenticated", False): return Dossier.objects.none()
    view_spaces = space_ids_with_permission(profile, PermissionCode.SPACE_VIEW)
    manage_spaces = space_ids_with_permission(profile, PermissionCode.SPACE_MANAGE)
    dossier_permissions = [dossier_ids_with_permission(profile, PermissionCode.DOSSIER_VIEW), dossier_ids_with_permission(profile, PermissionCode.DOSSIER_MANAGE), dossier_ids_with_permission(profile, PermissionCode.DOSSIER_AUTHORITY_MANAGE)]
    queryset = Dossier.objects.select_related("owner_profile", "owning_space", "created_by")
    if view_spaces is None or manage_spaces is None or any(ids is None for ids in dossier_permissions): visible = queryset
    else:
        space_ids = set(view_spaces) | set(manage_spaces); dossier_ids = set().union(*(set(ids) for ids in dossier_permissions))
        visible = queryset.filter(Q(owner_profile=profile) | Q(owning_space_id__in=space_ids) | Q(pk__in=dossier_ids))
    return visible.annotate(active_journey_count=Count("journey_links", filter=Q(journey_links__is_active=True), distinct=True)).distinct()


def dossier_for_profile(profile, dossier_id): return dossiers_for_profile(profile).get(pk=dossier_id)


def owned_dossiers_for_profile(profile):
    """Personal Dossier scope without unrelated authority expansion."""
    if not getattr(profile, "is_authenticated", False):
        return Dossier.objects.none()
    return Dossier.objects.filter(owner_profile=profile).select_related(
        "owner_profile",
        "created_by",
    )


def manageable_dossiers_for_profile(profile):
    if not getattr(profile, "is_authenticated", False): return Dossier.objects.none()
    manage_spaces = space_ids_with_permission(profile, PermissionCode.SPACE_MANAGE)
    dossier_ids = dossier_ids_with_permission(profile, PermissionCode.DOSSIER_MANAGE)
    queryset = Dossier.objects.select_related("owner_profile", "owning_space")
    if manage_spaces is None or dossier_ids is None: return queryset
    return queryset.filter(Q(owner_profile=profile) | Q(owning_space_id__in=manage_spaces) | Q(pk__in=dossier_ids)).distinct()


def projects_for_profile(profile):
    if not getattr(profile, "is_authenticated", False):
        return Project.objects.none()
    view_spaces = space_ids_with_permission(profile, PermissionCode.SPACE_VIEW)
    manage_spaces = space_ids_with_permission(profile, PermissionCode.SPACE_MANAGE)
    project_permissions = [
        project_ids_with_permission(profile, PermissionCode.PROJECT_VIEW),
        project_ids_with_permission(profile, PermissionCode.PROJECT_MANAGE),
        project_ids_with_permission(profile, PermissionCode.PROJECT_AUTHORITY_MANAGE),
    ]
    queryset = Project.objects.select_related("owner_profile", "owning_space", "created_by")
    if view_spaces is None or manage_spaces is None or any(ids is None for ids in project_permissions):
        return queryset
    spaces = set(view_spaces) | set(manage_spaces)
    projects = set().union(*(set(ids) for ids in project_permissions))
    return queryset.filter(
        Q(owner_profile=profile) | Q(owning_space_id__in=spaces) | Q(pk__in=projects)
    ).distinct()


def project_for_profile(profile, project_id): return projects_for_profile(profile).get(pk=project_id)


def owned_projects_for_profile(profile):
    """Personal Project scope without unrelated Space authority lookups."""
    if not getattr(profile, "is_authenticated", False):
        return Project.objects.none()
    return Project.objects.filter(owner_profile=profile).select_related(
        "owner_profile",
        "created_by",
    )


def active_project_dossier_links(project):
    return ProjectDossierLink.objects.filter(project=project, is_active=True).select_related("dossier", "dossier__owner_profile", "dossier__owning_space", "linked_by").order_by("linked_at", "id")


def visible_dossiers_for_project(profile, project):
    visible_ids = dossiers_for_profile(profile).values_list("pk", flat=True)
    return Dossier.objects.filter(project_links__project=project, project_links__is_active=True, pk__in=visible_ids).select_related("owner_profile", "owning_space", "created_by").distinct().order_by("project_links__linked_at", "project_links__id")


def visible_dossier_counts_for_projects(profile, project_ids):
    """Count active links in the canonical Dossier visibility scope once.

    The caller supplies its already-admitted Projects. This selector does not
    grant visibility of Projects or of any linked Dossier.
    """
    project_ids = tuple(project_ids)
    if not project_ids or not getattr(profile, "is_authenticated", False):
        return {}
    visible_ids = dossiers_for_profile(profile).values_list("pk", flat=True)
    return {
        row["project_id"]: row["visible_count"]
        for row in ProjectDossierLink.objects.filter(
            project_id__in=project_ids,
            is_active=True,
            dossier_id__in=visible_ids,
        ).order_by().values("project_id").annotate(
            visible_count=Count("dossier_id", distinct=True)
        )
    }


def active_project_for_dossier(dossier):
    link = ProjectDossierLink.objects.filter(dossier=dossier, is_active=True).select_related("project", "project__owner_profile", "project__owning_space").first()
    return link.project if link else None


def visible_project_for_dossier(profile, dossier):
    return projects_for_profile(profile).filter(dossier_links__dossier=dossier, dossier_links__is_active=True).first()


def journey_is_visible_to_profile(profile, journey):
    if not getattr(profile, "is_authenticated", False): return False
    if journey.beneficiary_id == profile.pk or journey.initiated_by_id == profile.pk: return True
    allowed = activity_ids_with_permission(profile, PermissionCode.ACTIVITY_REQUESTS_VIEW)
    return allowed is None or journey.activity_id in allowed


def _visible_link_filter(profile):
    allowed = activity_ids_with_permission(profile, PermissionCode.ACTIVITY_REQUESTS_VIEW)
    visibility = Q(journey__beneficiary=profile) | Q(journey__initiated_by=profile)
    if allowed is None: return Q()
    if allowed: visibility |= Q(journey__activity_id__in=allowed)
    return visibility


def visible_linked_journeys(profile, dossier):
    if not getattr(profile, "is_authenticated", False): return DossierJourneyLink.objects.none()
    return DossierJourneyLink.objects.filter(dossier=dossier, is_active=True).filter(_visible_link_filter(profile)).select_related("journey", "journey__activity", "journey__occurrence", "journey__beneficiary", "journey__external_beneficiary", "linked_by").order_by("linked_at", "id")


def visible_linked_journey_ids(profile, dossier):
    return visible_linked_journeys(profile, dossier).values_list("journey_id", flat=True)


def visible_linked_journey_pairs(profile, dossier_ids):
    """Visible (dossier, journey) pairs with one permission-scope resolution."""
    dossier_ids = tuple(dossier_ids)
    if not getattr(profile, "is_authenticated", False) or not dossier_ids:
        return DossierJourneyLink.objects.none().values_list("dossier_id", "journey_id")
    return (
        DossierJourneyLink.objects.filter(
            dossier_id__in=dossier_ids,
            is_active=True,
        )
        .filter(_visible_link_filter(profile))
        .values_list("dossier_id", "journey_id")
    )


def readiness_journeys_for_dossier(dossier):
    queryset = Journey.objects.filter(dossier_links__dossier=dossier, dossier_links__is_active=True).order_by("dossier_links__linked_at", "dossier_links__id")
    return readiness_queryset(queryset)


def readiness_journeys_for_dossiers(dossier_ids):
    """Batch canonical Journey facts for several Dossiers."""
    dossier_ids = tuple(dossier_ids)
    if not dossier_ids:
        return Journey.objects.none()
    links = (
        DossierJourneyLink.objects.filter(
            dossier_id__in=dossier_ids,
            is_active=True,
        )
        .only("dossier_id", "journey_id")
        .order_by("linked_at", "id")
    )
    queryset = (
        Journey.objects.filter(
            dossier_links__dossier_id__in=dossier_ids,
            dossier_links__is_active=True,
        )
        .distinct()
        .order_by("id")
    )
    return readiness_queryset(queryset).prefetch_related(
        Prefetch(
            "dossier_links",
            queryset=links,
            to_attr="_readiness_dossier_links",
        )
    )


def linkable_journeys_for_profile(profile, dossier=None):
    if not getattr(profile, "is_authenticated", False): return Journey.objects.none()
    allowed = activity_ids_with_permission(profile, PermissionCode.ACTIVITY_REQUESTS_VIEW); visibility = Q(beneficiary=profile) | Q(initiated_by=profile)
    if allowed is None: queryset = Journey.objects.all()
    else:
        if allowed: visibility |= Q(activity_id__in=allowed)
        queryset = Journey.objects.filter(visibility)
    if dossier is not None: queryset = queryset.exclude(dossier_links__dossier=dossier, dossier_links__is_active=True)
    return queryset.select_related("activity", "occurrence", "beneficiary", "external_beneficiary", "initiated_by").distinct()


def active_dependencies_for_dossier(dossier):
    return DossierJourneyDependency.objects.filter(dossier=dossier, state=DossierJourneyDependencyState.ACTIVE).select_related("dependent_link__journey__activity", "required_link__journey__activity").order_by("created_at", "id")


def active_dependencies_for_dossiers(dossier_ids):
    dossier_ids = tuple(dossier_ids)
    if not dossier_ids:
        return DossierJourneyDependency.objects.none()
    return (
        DossierJourneyDependency.objects.filter(
            dossier_id__in=dossier_ids,
            state=DossierJourneyDependencyState.ACTIVE,
        )
        .select_related(
            "dependent_link__journey__activity",
            "required_link__journey__activity",
        )
        .order_by("dossier_id", "created_at", "id")
    )


def visible_dependencies_for_profile(profile, dossier):
    if not getattr(profile, "is_authenticated", False): return DossierJourneyDependency.objects.none()
    visible_link_ids = visible_linked_journeys(profile, dossier).values_list("pk", flat=True)
    return DossierJourneyDependency.objects.filter(dossier=dossier, state__in=[DossierJourneyDependencyState.ACTIVE, DossierJourneyDependencyState.WAIVED], dependent_link_id__in=visible_link_ids, required_link_id__in=visible_link_ids).select_related("dependent_link__journey__activity", "required_link__journey__activity").order_by("created_at", "id")


def visible_active_dependency_counts_for_dossiers(profile, dossier_ids):
    """Count only ACTIVE dependencies whose two active links are visible.

    The correlated dossier predicate preserves the existing single-dossier
    visibility semantics even for malformed historical cross-dossier rows.
    """
    dossier_ids = tuple(dossier_ids)
    if not getattr(profile, "is_authenticated", False) or not dossier_ids:
        return {}
    visible_links = (
        DossierJourneyLink.objects.filter(
            dossier_id=OuterRef("dossier_id"),
            is_active=True,
        )
        .filter(_visible_link_filter(profile))
        .order_by()
        .values("pk")
    )
    counts = (
        DossierJourneyDependency.objects.filter(
            dossier_id__in=dossier_ids,
            state=DossierJourneyDependencyState.ACTIVE,
            dependent_link_id__in=visible_links,
            required_link_id__in=visible_links,
        )
        .order_by()
        .values("dossier_id")
        .annotate(count=Count("pk"))
    )
    return {row["dossier_id"]: row["count"] for row in counts}


def dependency_candidates_for_profile(profile, dossier): return visible_linked_journeys(profile, dossier)


def active_assignments_for_dossier(dossier):
    return DossierAssignment.objects.filter(dossier=dossier, status=DossierAssignmentStatus.ACTIVE).select_related("assignee", "assigned_by").order_by("assigned_at", "id")


def assignment_for_profile(dossier, profile): return active_assignments_for_dossier(dossier).filter(assignee=profile).first()


def current_dossier_authority_mandates(dossier, *, at=None):
    return current_mandates(at=at).filter(scope_type=AuthorityScope.DOSSIER, dossier=dossier).select_related("profile", "role").order_by("profile__first_name", "profile__last_name", "role__name")


def collaboration_candidates_for_dossier(dossier):
    """Known Dossier principals, not a global directory or an authority grant.

    An effective Dossier mandate remains a known relationship even when the
    holder is not a member of a Team in the owning Space. Team membership can
    offer a candidate but never confers Dossier management authority.
    """
    known_ids = set(
        current_dossier_authority_mandates(dossier).values_list(
            "profile_id", flat=True,
        ),
    )
    known_ids.update(
        active_assignments_for_dossier(dossier).values_list(
            "assignee_id", flat=True,
        ),
    )
    candidates = User.objects.filter(is_active=True)
    if dossier.owning_space_id:
        # A Space Mandate is itself a known relationship: its holder need
        # not also belong to a Team. This does not grant Dossier authority.
        known_ids.update(
            current_mandates().filter(
                scope_type=AuthorityScope.SPACE,
                space_id=dossier.owning_space_id,
            ).values_list("profile_id", flat=True),
        )
        return candidates.filter(
            Q(
                team_memberships__team__organization_id=dossier.owning_space_id,
                team_memberships__status=TeamMembershipStatus.ACTIVE,
            ) | Q(pk__in=known_ids)
        ).distinct().order_by("first_name", "last_name", "username", "pk")
    known_ids.add(dossier.owner_profile_id)
    return candidates.filter(pk__in=known_ids).order_by(
        "first_name", "last_name", "username", "pk",
    )


def coordination_candidates_for_dossier(dossier):
    """Authorized coordination choices before pagination.

    Filter by *current, effective* permission-bearing Mandates rather than
    taking the first 50 Team members and only then checking authority.
    This is a presentation selector, not an authorization decision:
    assign_dossier() must still revalidate under its object lock.
    """
    scope_permission = (
        Q(
            scope_type=AuthorityScope.DOSSIER, dossier=dossier,
            role__role_permissions__permission__code=PermissionCode.DOSSIER_MANAGE,
        ) | Q(
            scope_type=AuthorityScope.PLATFORM,
            role__role_permissions__permission__code=PermissionCode.PLATFORM_MANAGE,
        )
    )
    if dossier.owning_space_id:
        scope_permission |= Q(
            scope_type=AuthorityScope.SPACE,
            space_id=dossier.owning_space_id,
            role__role_permissions__permission__code=PermissionCode.SPACE_MANAGE,
        )
    # Test the active flag and its code on the same RolePermission join.
    # Separate .filter() calls could match two different role-permission rows.
    grants = current_mandates().filter(
        Q(role__role_permissions__permission__is_active=True)
        & scope_permission,
    ).values_list("profile_id", flat=True)
    eligible = Q(pk__in=grants) | Q(is_superuser=True)
    if dossier.owner_profile_id:
        eligible |= Q(pk=dossier.owner_profile_id)
    return collaboration_candidates_for_dossier(dossier).filter(
        eligible,
    ).distinct().order_by("first_name", "last_name", "username", "pk")
