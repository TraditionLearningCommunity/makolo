from __future__ import annotations

from django.db.models import Q

from authorization.models import AuthorityScope
from authorization.selectors import current_mandates
from organizations.space_product import operating_preset_for_space


def _space_context(*, profile, space, responsibility_key=None):
    mandates = list(
        current_mandates()
        .filter(profile=profile)
        .filter(
            Q(scope_type=AuthorityScope.SPACE, space=space)
            | Q(scope_type=AuthorityScope.ACTIVITY, activity__space=space)
        )
        .select_related("role", "activity")
        .order_by("scope_type", "role__name", "activity__title", "pk")
    )
    if not mandates:
        return None

    responsibility = responsibility_key or "all"
    selected_mandate = None
    if responsibility != "all":
        prefix = "mandate:"
        if not responsibility.startswith(prefix):
            return None
        mandate_id = responsibility[len(prefix) :]
        selected_mandate = next(
            (mandate for mandate in mandates if str(mandate.pk) == mandate_id),
            None,
        )
        if selected_mandate is None:
            return None

    # The selected perspective narrows display. It does not elevate authority,
    # even if the viewer has another, broader Space Mandate.
    direct_space_authority = (
        selected_mandate.scope_type == AuthorityScope.SPACE
        if selected_mandate is not None
        else any(mandate.scope_type == AuthorityScope.SPACE for mandate in mandates)
    )
    preset = operating_preset_for_space(space)
    return {
        "space": {
            "id": str(space.pk),
            "slug": space.slug,
            "name": space.name,
        },
        "archetype": space.archetype,
        "primary_business_label": preset.primary_business_label,
        "authority": {
            "scope": "space" if direct_space_authority else "activity_limited",
            "limited_to_activities": not direct_space_authority,
        },
        "responsibility": responsibility,
    }


def _links(space):
    base = f"/api/v1/organizations/workspaces/{space.slug}"
    return {
        "workspace": f"{base}/",
        "now": f"{base}/now/",
        "discover": f"{base}/discover/",
        "work": f"{base}/work/",
        "us": f"{base}/us/",
        "relationships": f"{base}/relationships/",
        "pilot": f"{base}/pilot/",
        "mark": f"{base}/mark/",
    }


def build_space_now_projection(*, profile, space, responsibility_key=None, continuation_state=None, title_query="", category=""):
    context = _space_context(
        profile=profile,
        space=space,
        responsibility_key=responsibility_key,
    )
    if context is None:
        return None
    from .space_now_selection import select_space_now

    selection = select_space_now(
        profile=profile, space=space, responsibility_key=responsibility_key,
        continuation_state=continuation_state, title_query=title_query, category=category,
    )
    if selection is None:
        return None
    return {
        **context,
        "surface": "now_space",
        "actor": {"type": "space", "id": str(space.pk)},
        "viewer": {"type": "profile", "id": str(profile.pk)},
        **selection,
        "links": _links(space),
        "capabilities": {},
    }


def build_space_discover_projection(*, profile, space, responsibility_key=None, params=None):
    context = _space_context(
        profile=profile,
        space=space,
        responsibility_key=responsibility_key,
    )
    if context is None:
        return None
    # Reuse the same public candidate composition as personal Discovery.
    # Space authority authorizes the context, not personal Saved/Watch/Journey.
    from discovery.api.composition import paginated_projection

    data = paginated_projection(params or {}, profile=profile, space=space)
    return {
        **context,
        **data,
        "has_more": data["has_next"],
        "links": _links(space),
    }
