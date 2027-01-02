"""Disclosure of a followed subject is separate from access to one's relation."""

from accounts.profile_visibility import ProfileVisibilityResolver

from .models import OrganizationVerificationStatus, SpaceLifecycle


def space_follow_subject_visible(space):
    return bool(
        space.public_profile and space.searchable
        and space.lifecycle == SpaceLifecycle.ACTIVE
        and space.verification_status != OrganizationVerificationStatus.SUSPENDED
    )


def profile_follow_subject_visible(target, *, viewer):
    profile = getattr(target, "profile", None)
    return bool(
        target.is_active and profile and profile.public_profile and profile.searchable
        and ProfileVisibilityResolver(owner=target, viewer=viewer).field("name")
    )
