from __future__ import annotations

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from activities.models import Activity
from authorization.constants import (
    PermissionCode,
    STANDARD_ACTIVITY_ROLE_CODES,
    STANDARD_SPACE_ROLE_CODES,
    SystemRoleCode,
)
from authorization.models import AuthorityScope, Mandate, MandateStatus
from authorization.selectors import current_mandates
from authorization.services import (
    can,
    get_system_role,
    grant_activity_role,
    grant_standard_space_role,
    revoke_all_space_mandates,
    revoke_mandate,
)

from .models import Organization, OrganizationMembership, TeamMembership, TeamMembershipStatus
from .services import _legacy_role_code, _sync_legacy_membership


def _lock_space(space):
    return Organization.objects.select_for_update().order_by().get(pk=space.pk)


def _lock_membership(*, membership, space):
    try:
        return (
            TeamMembership.objects.select_for_update()
            .select_related("team__organization", "user")
            .order_by()
            .get(pk=membership.pk, team__organization=space)
        )
    except TeamMembership.DoesNotExist as exc:
        raise ValidationError("Ce membre n'appartient pas à l'Espace courant.") from exc


def _require_active_member(membership):
    if membership.status != TeamMembershipStatus.ACTIVE:
        raise ValidationError("Ce membre n'est plus actif dans l'équipe.")


def _require_team_management(*, actor, space):
    if not can(actor, PermissionCode.SPACE_TEAM_MANAGE, space):
        raise PermissionDenied("Vous ne pouvez pas gérer l'équipe de cet Espace.")


def _is_current_owner(*, profile, space):
    return current_mandates().filter(
        profile=profile,
        scope_type=AuthorityScope.SPACE,
        space=space,
        role__is_system=True,
        role__code=SystemRoleCode.SPACE_OWNER,
    ).exists()


def _require_ownership_management(*, actor, space):
    if not can(actor, PermissionCode.SPACE_OWNERSHIP_MANAGE, space):
        raise PermissionDenied("Seul un propriétaire habilité peut modifier la propriété de cet Espace.")


def _sync_legacy_space_role(*, membership, space, role_code, actor):
    """Update the compatibility projection without replaying it into TeamMembership.

    Existing OrganizationMembership writes emit a compatibility post-save signal
    that projects legacy ``joined_at`` back into TeamMembership. A responsibility
    edit must not change membership history, so an existing projection is updated
    directly. If a historical row is missing, the canonical bridge creates it and
    the original TeamMembership join timestamp is restored afterwards.
    """

    legacy_role = _legacy_role_code(role_code)
    updated = OrganizationMembership.objects.filter(
        organization=space,
        user=membership.user,
    ).update(
        role=legacy_role,
        is_active=True,
        invited_by=actor,
    )
    if updated:
        return

    joined_at = membership.joined_at
    _sync_legacy_membership(
        organization=space,
        user=membership.user,
        canonical_role_code=role_code,
        invited_by=actor,
        active=True,
    )
    TeamMembership.objects.filter(pk=membership.pk).update(joined_at=joined_at)


@transaction.atomic
def update_member_space_responsibility(*, membership, actor, role_code):
    """Add one Space Mandate without removing other current responsibilities."""

    space = _lock_space(membership.team.organization)
    membership = _lock_membership(membership=membership, space=space)
    _require_active_member(membership)
    _require_team_management(actor=actor, space=space)

    target_role = get_system_role(role_code, scope_type=AuthorityScope.SPACE)
    if target_role.code not in STANDARD_SPACE_ROLE_CODES:
        raise ValidationError("Cette responsabilité n'est pas un rôle standard d'Espace.")

    current_owner = _is_current_owner(profile=membership.user, space=space)
    if current_owner or target_role.code == SystemRoleCode.SPACE_OWNER:
        _require_ownership_management(actor=actor, space=space)

    mandate = grant_standard_space_role(
        profile=membership.user,
        space=space,
        role_code=target_role.code,
        granted_by=actor,
        source="team-responsibility",
    )
    _sync_legacy_space_role(
        membership=membership,
        space=space,
        role_code=target_role.code,
        actor=actor,
    )
    return mandate


@transaction.atomic
def grant_member_activity_responsibility(*, membership, actor, activity, role_code):
    """Grant a supported Activity role to an active member of the Space team."""

    space = _lock_space(membership.team.organization)
    membership = _lock_membership(membership=membership, space=space)
    _require_active_member(membership)
    _require_team_management(actor=actor, space=space)

    try:
        activity = Activity.objects.select_for_update().order_by().get(pk=activity.pk, space=space)
    except Activity.DoesNotExist as exc:
        raise ValidationError("Cette activité n'appartient pas à l'Espace courant.") from exc

    role = get_system_role(role_code, scope_type=AuthorityScope.ACTIVITY)
    if role.code not in STANDARD_ACTIVITY_ROLE_CODES:
        raise ValidationError("Cette responsabilité n'est pas un rôle Activity pris en charge.")

    return grant_activity_role(
        profile=membership.user,
        activity=activity,
        role=role,
        granted_by=actor,
        source="team-responsibility",
    )


@transaction.atomic
def revoke_member_activity_responsibility(*, membership, actor, mandate):
    """Soft-revoke one exact Activity responsibility while keeping team membership active."""

    space = _lock_space(membership.team.organization)
    membership = _lock_membership(membership=membership, space=space)
    _require_active_member(membership)
    _require_team_management(actor=actor, space=space)

    try:
        mandate = (
            # The Mandate owner row is the mutation target. The optional
            # activity/space relations are read and validated, never locked
            # through a nullable PostgreSQL outer join.
            Mandate.objects.select_for_update(of=("self",))
            .select_related("activity__space", "role")
            .order_by()
            .get(pk=mandate.pk)
        )
    except Mandate.DoesNotExist as exc:
        raise ValidationError("Cette responsabilité n'existe pas.") from exc

    if (
        mandate.profile_id != membership.user_id
        or mandate.scope_type != AuthorityScope.ACTIVITY
        or mandate.activity_id is None
        or mandate.activity.space_id != space.pk
        or not mandate.role.is_system
        or mandate.role.code not in STANDARD_ACTIVITY_ROLE_CODES
    ):
        raise PermissionDenied("Cette responsabilité ne peut pas être modifiée depuis cet Espace.")

    return revoke_mandate(mandate=mandate, actor=actor)


@transaction.atomic
def remove_member_from_space(*, membership, actor):
    """Remove one collaborator from the Space, every Team and local authority.

    This action is deliberately different from removing one secondary
    TeamMembership. It revokes authority belonging to this Space and deactivates
    every TeamMembership for the same Profile inside the Space.
    """

    space = _lock_space(membership.team.organization)
    membership = _lock_membership(membership=membership, space=space)
    _require_active_member(membership)
    _require_team_management(actor=actor, space=space)

    if _is_current_owner(profile=membership.user, space=space):
        _require_ownership_management(actor=actor, space=space)

    # Lock all TeamMembership rows before changing authority so a concurrent
    # Team mutation cannot leave one active membership behind after departure.
    space_memberships = list(
        TeamMembership.objects.select_for_update()
        .filter(team__organization=space, user=membership.user)
        .order_by("pk")
    )

    # Canonical Space cleanup also enforces the last-owner invariant.
    revoke_all_space_mandates(profile=membership.user, space=space, actor=actor)

    # A complete departure from the Space also removes local authority on
    # Activities operated by this Space, but deliberately leaves Group,
    # Platform and other-Space mandates untouched.
    activity_mandates = list(
        Mandate.objects.select_for_update()
        .filter(
            profile=membership.user,
            scope_type=AuthorityScope.ACTIVITY,
            activity__space=space,
            status=MandateStatus.ACTIVE,
        )
        .order_by()
    )
    for activity_mandate in activity_mandates:
        revoke_mandate(mandate=activity_mandate, actor=actor)

    for team_membership in space_memberships:
        if team_membership.status != TeamMembershipStatus.INACTIVE:
            team_membership.status = TeamMembershipStatus.INACTIVE
            team_membership.save(update_fields=["status", "updated_at"])

    OrganizationMembership.objects.filter(
        organization=space,
        user=membership.user,
    ).update(is_active=False)
    membership.refresh_from_db()
    return membership


def space_ownership_options(*, actor, space, membership_id=None):
    """Read the existing owner's eligible actions; read is not a grant.

    Only an active distinct collaborator may be appointed. An existing,
    current co-owner may receive a transmission (the actor relinquishes),
    but does not need another appointment. The mutation rechecks under lock.
    """
    _require_team_management(actor=actor, space=space)
    _require_ownership_management(actor=actor, space=space)
    if not _is_current_owner(profile=actor, space=space):
        raise PermissionDenied("Le transfert doit être initié par un Owner actuel.")
    role = get_system_role(SystemRoleCode.SPACE_OWNER, scope_type=AuthorityScope.SPACE)
    actor_active = TeamMembership.objects.filter(
        team__organization=space, team__is_default=True,
        user=actor, status=TeamMembershipStatus.ACTIVE,
    ).exists()
    # The existing transmission also promises continuing administration.
    # An ACTIVE but non-current Admin mandate cannot be renewed implicitly.
    admin_role = get_system_role(SystemRoleCode.SPACE_ADMIN, scope_type=AuthorityScope.SPACE)
    actor_admin_active = Mandate.objects.filter(
        profile=actor, space=space, scope_type=AuthorityScope.SPACE,
        role=admin_role, status=MandateStatus.ACTIVE,
    ).exists()
    actor_admin_current = current_mandates().filter(
        profile=actor, space=space, scope_type=AuthorityScope.SPACE, role=admin_role,
    ).exists()
    can_transmit = actor_active and (not actor_admin_active or actor_admin_current)
    current = set(current_mandates().filter(
        space=space, scope_type=AuthorityScope.SPACE, role=role,
    ).values_list("profile_id", flat=True))
    active = set(Mandate.objects.filter(
        space=space, scope_type=AuthorityScope.SPACE, role=role,
        status=MandateStatus.ACTIVE,
    ).values_list("profile_id", flat=True))
    # The owner grant service returns an existing ACTIVE mandate even if
    # its window expired. Do not advertise those non-current mandates as
    # an admissible appointment; repairing them is a separate owner task.
    blocked = active - current
    memberships = (
        TeamMembership.objects.filter(
            team__organization=space, team__is_default=True,
            status=TeamMembershipStatus.ACTIVE, user__is_active=True,
        )
        .exclude(user=actor)
        .exclude(user_id__in=blocked)
        .select_related("user")
        .order_by("user__first_name", "user__last_name", "pk")
    )
    if membership_id is not None:
        memberships = memberships.filter(pk=membership_id)
    candidates = []
    for membership in memberships:
        already_owner = membership.user_id in current
        can_add = not already_owner
        if not (can_add or can_transmit):
            continue
        candidates.append({
            "membership_id": str(membership.pk),
            "profile": {
                "id": str(membership.user_id),
                "name": membership.user.full_name or membership.user.username,
            },
            "current_owner": already_owner,
            "can_add_coowner": can_add,
            "can_transmit": can_transmit,
        })
    return {
        "space_id": str(space.pk),
        "viewer_profile_id": str(actor.pk),
        "candidates": candidates,
    }


@transaction.atomic
def transfer_space_ownership(*, membership, actor, relinquish_current_owner=True,
                             expected_target_owner=None, expected_target_profile_id=None):
    """Atomically transfer the acting Owner's ownership to one active collaborator.

    The Space row serializes concurrent ownership changes. The target receives
    SPACE_OWNER before the acting Owner is optionally demoted, so the last-owner
    invariant is preserved throughout the transaction.
    """
    space = _lock_space(membership.team.organization)
    target = _lock_membership(membership=membership, space=space)
    _require_active_member(target)
    if not target.user.is_active:
        raise ValidationError("Le destinataire doit être un Profile actif.")
    _require_ownership_management(actor=actor, space=space)

    if not _is_current_owner(profile=actor, space=space):
        raise PermissionDenied("Le transfert doit être initié par un Owner actuel.")
    if target.user_id == actor.pk:
        raise ValidationError("Choisissez un autre collaborateur.")
    if expected_target_profile_id is not None and target.user_id != expected_target_profile_id:
        raise ValidationError("Le destinataire a changé. Vérifiez avant de confirmer.")
    target_is_owner = _is_current_owner(profile=target.user, space=space)
    if expected_target_owner is not None and target_is_owner != expected_target_owner:
        raise ValidationError("La propriété du destinataire a changé. Vérifiez avant de confirmer.")
    if target_is_owner and not relinquish_current_owner:
        raise ValidationError("Cette personne est déjà propriétaire.")

    target_owner = grant_standard_space_role(
        profile=target.user,
        space=space,
        role_code=SystemRoleCode.SPACE_OWNER,
        granted_by=actor,
        source="space-ownership-transfer",
    )
    # Existing ACTIVE-status grants can have a closed validity window.
    # Do not claim ownership continuity or update compatibility projections
    # until a current owner mandate is actually established.
    if not target_owner.is_current():
        raise ValidationError("Le mandat Owner du destinataire n'est pas en cours de validité.")
    _sync_legacy_space_role(
        membership=target,
        space=space,
        role_code=SystemRoleCode.SPACE_OWNER,
        actor=actor,
    )

    relinquished = False
    if relinquish_current_owner and target.user_id != actor.pk:
        actor_membership = (
            TeamMembership.objects.select_for_update()
            .filter(
                team__organization=space,
                team__is_default=True,
                user=actor,
                status=TeamMembershipStatus.ACTIVE,
            )
            .order_by("pk")
            .first()
        )
        if actor_membership is None:
            raise ValidationError("L'Owner courant doit rester un collaborateur actif pendant le transfert.")
        # Explicitly relinquish only the Owner mandate. Other active roles,
        # including custom Space mandates, continue to coexist unchanged.
        owner_mandate = (
            current_mandates()
            .select_for_update()
            .filter(
                profile=actor,
                space=space,
                scope_type=AuthorityScope.SPACE,
                role__is_system=True,
                role__code=SystemRoleCode.SPACE_OWNER,
            )
            .order_by("pk")
            .first()
        )
        if owner_mandate is None:
            raise ValidationError("Le mandat Owner courant n'est plus actif.")
        revoke_mandate(mandate=owner_mandate, actor=actor)
        actor_admin = grant_standard_space_role(
            profile=actor,
            space=space,
            role_code=SystemRoleCode.SPACE_ADMIN,
            granted_by=actor,
            source="space-ownership-transfer",
        )
        if not actor_admin.is_current():
            raise ValidationError("Votre mandat Admin n'est pas en cours de validité. Vérifiez-le avant la transmission.")
        _sync_legacy_space_role(
            membership=actor_membership,
            space=space,
            role_code=SystemRoleCode.SPACE_ADMIN,
            actor=actor,
        )
        relinquished = True

    from operations.services import audit_action

    audit_action(
        actor=actor,
        action="organization.ownership_transferred",
        target_type="organization",
        target_id=space.pk,
        summary=(f"Propriété transmise pour {space.name}." if relinquished
                 else f"Copropriétaire ajouté pour {space.name}."),
        after={
            "new_owner_profile_id": str(target.user_id),
            "previous_owner_relinquished": relinquished,
            "kind": "ownership_transmitted" if relinquished else "coowner_added",
        },
        metadata={"source": "space-ownership-transfer"},
    )
    return target_owner
