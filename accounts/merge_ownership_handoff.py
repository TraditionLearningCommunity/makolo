"""Read-only, source-owned handoff to canonical Group and Space surfaces.

No appointment, transfer, archive, reactivation, notification or account
identity equivalence is inferred from the preparation consents.
"""
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import AuthorityScope, Mandate, MandateStatus
from authorization.services import can, current_space_owner_mandates
from groups.community_services import can_view_community_group
from groups.models import Group, GroupStatus
from organizations.console_context import SpaceConsoleContext

from .merge_consents import locked_source_preparation_scope

MAX_SCOPES = 256


def _direct(profile, permission, *, at, **scope):
    return can(profile, permission, at=at, include_platform=False,
               include_superuser=False, **scope)


def _group_owner_current(profile, group, at):
    # Use Mandate's owner-defined validity (including role, revocation and window).
    mandates = Mandate.objects.filter(
        profile=profile, group=group, scope_type=AuthorityScope.GROUP,
        role__is_system=True, role__code=SystemRoleCode.GROUP_OWNER,
        status=MandateStatus.ACTIVE,
    ).select_related("role")
    return any(row.is_current(at) for row in mandates)


@transaction.atomic
def own_ownership_handoff(*, actor, request_id):
    """Only source's own current-owner responsibilities, never target data.

    Return bounded read-only handoff. The canonical destination page rechecks
    current permissions independently; this observation cannot authorize a
    POST, prove same-person identity, or substitute an external validation.
    """
    _, _, owner, _ = locked_source_preparation_scope(actor=actor, request_id=request_id)
    at = timezone.now()
    groups = list(Group.objects.filter(owner_profile=owner, status=GroupStatus.ACTIVE)
                  .order_by("pk")[:MAX_SCOPES + 1])
    space_mandates = list(current_space_owner_mandates(at=at).filter(profile=owner)
                          .exclude(space_id=None).select_related("space")
                          .order_by("pk")[:MAX_SCOPES + 1])
    result = {"groups": [], "spaces": [], "groups_incomplete": len(groups) > MAX_SCOPES,
              "spaces_incomplete": len(space_mandates) > MAX_SCOPES,
              "group_authority_review": False, "space_authority_review": False,
              "execution_available": False}
    if not result["groups_incomplete"]:
        for group in groups:
            if not _group_owner_current(owner, group, at):
                result["group_authority_review"] = True
                continue
            transfer = _direct(owner, PermissionCode.GROUP_OWNERSHIP_MANAGE, group=group, at=at)
            archive = _direct(owner, PermissionCode.GROUP_MANAGE, group=group, at=at)
            if not (transfer or archive) or not can_view_community_group(owner, group):
                result["group_authority_review"] = True
                continue
            result["groups"].append({
                "label": group.name,
                "url": reverse("groups:detail", kwargs={"slug": group.slug}),
                "transfer_review": transfer, "archive_review": archive,
            })
    if not result["spaces_incomplete"]:
        for mandate in space_mandates:
            space = mandate.space
            if not _direct(owner, PermissionCode.SPACE_OWNERSHIP_MANAGE, space=space, at=at):
                result["space_authority_review"] = True
                continue
            context = SpaceConsoleContext.build(owner, space)
            route = next((item["url"] for group in context.navigation_groups for item in group["items"]
                          if item["key"] == "team"), None) if context else None
            if not route:
                result["space_authority_review"] = True
                continue
            result["spaces"].append({"label": space.name, "url": route})
    return result
