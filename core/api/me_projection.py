from __future__ import annotations

from functools import cache

from django.core.exceptions import ObjectDoesNotExist
from django.db.models import OuterRef, Prefetch, Subquery
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from accounts.profile_activation import build_profile_activation_summary
from discovery.bookmark_selectors import visible_bookmark_activities
from discovery.models import ActivityBookmark, DiscoveryWatch
from groups.selectors import groups_for_profile
from loyalty.selectors import get_accounts_visible_to, get_subscriptions_visible_to
from organizations.console_context import authorized_spaces, space_authority_ids_for_profile
from organizations.follow_visibility import profile_follow_subject_visible, space_follow_subject_visible
from organizations.models import (
    OrganizationFollow,
    ProfileFollow,
    TeamMembership,
    TeamMembershipStatus,
)
from partners.models import PartnerStatus
from partners.selectors import get_partners_visible_to
from personal_assets.models import PersonalAssetVersion
from personal_assets.selectors import personal_assets_for_controller
from recognition.selectors import (
    account_for_profile,
    redemptions_requiring_beneficiary_response,
)
from sharing.passport import (
    PASSPORT_COMPLETE,
    PASSPORT_CUSTOM,
    PASSPORT_PUBLIC,
    PASSPORT_THEMATIC,
    PASSPORT_VARIANTS,
    build_profile_passport,
)
from topics.models import ProfileInterest, ProfileOpenTo
from trust.credential_selectors import credentials_for_profile
from trust.selectors import proofs_for_profile


ME_PREVIEW_LIMIT = 6
ME_SECTION_LIMIT = 50


def _clean_text(value):
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def _profile_extension(profile):
    """Read the optional one-to-one Profile extension without writing on GET."""
    try:
        return profile.profile
    except ObjectDoesNotExist:
        return UserProfile(user=profile, public_profile=False, searchable=False)


def _avatar_url(profile, request):
    if not profile.avatar:
        return None
    url = profile.avatar.url
    return request.build_absolute_uri(url) if request is not None else url


def _display_name(profile):
    return _clean_text(profile.full_name) or _clean_text(profile.username) or str(profile.pk)


def _bounded(queryset, serializer, *, limit, offset=0):
    rows = list(queryset[offset : offset + limit + 1])
    has_more = len(rows) > limit
    if has_more:
        rows = rows[:limit]
    total = queryset.count()
    return {
        "count": total,
        "items": [serializer(row) for row in rows],
        "has_more": has_more,
        "next_offset": offset + len(rows),
    }


def _family_slice(sources, *, limit, offset, family):
    """Keep the root preview unchanged while paging exactly one owner family."""
    if family is not None:
        if family not in sources:
            raise ValueError("Famille inconnue.")
        queryset, serializer = sources[family]
        return {family: _bounded(queryset, serializer, limit=limit, offset=offset)}
    return {
        name: _bounded(queryset, serializer, limit=limit, offset=offset)
        for name, (queryset, serializer) in sources.items()
    }


def _section_state(section):
    return {
        "state": (
            "partial"
            if any(
                isinstance(value, dict) and value.get("has_more")
                for value in section.values()
            )
            else "known"
        )
    }


def _identity_payload(profile, request=None):
    profile_extension = _profile_extension(profile)
    city = _clean_text(profile_extension.city)
    country = _clean_text(profile_extension.country)
    location = {"city": city, "country": country} if city or country else None
    activation = build_profile_activation_summary(
        profile,
        profile=profile_extension,
    )
    return {
        "kind": "profile",
        "id": str(profile.pk),
        "username": profile.username,
        "display_name": _display_name(profile),
        "avatar_url": _avatar_url(profile, request),
        "bio": _clean_text(profile.bio),
        "profession": _clean_text(profile_extension.profession),
        "location": location,
        "presence": {
            "public_profile": bool(profile_extension.public_profile),
            "searchable": bool(profile_extension.searchable),
        },
        "activation": {
            "percentage": activation.percentage,
            "is_complete": activation.is_complete,
        },
        "capabilities": ["edit_identity"],
    }


def _interest_item(row):
    return {
        "id": str(row.pk),
        "topic": {
            "id": str(row.topic_id),
            "code": row.topic.code,
            "label": row.topic.label,
        },
        "public": bool(row.is_public),
    }


def _open_to_item(row):
    topic = None
    if row.topic_id:
        topic = {
            "id": str(row.topic_id),
            "code": row.topic.code,
            "label": row.topic.label,
        }
    return {
        "id": str(row.pk),
        "kind": row.kind,
        "label": row.get_kind_display(),
        "topic": topic,
        "public": bool(row.is_public),
        "searchable": bool(row.is_searchable),
    }


def _watch_item(row):
    dossier = None
    if row.dossier_id:
        dossier = {
            "kind": "dossier",
            "id": str(row.dossier_id),
            "title": row.dossier.title,
        }
    return {
        "id": str(row.pk),
        "name": row.name,
        "status": row.status,
        "status_label": row.get_status_display(),
        "dossier": dossier,
        "updated_at": row.updated_at,
        "links": {
            "web": reverse("discovery:watch-detail",
                kwargs={"watch_id": row.pk}),
        },
    }


def _bookmark_item(row):
    return {
        "id": str(row.pk),
        "activity": {
            "kind": "activity",
            "id": str(row.activity_id),
            "title": row.activity.title,
        },
        "created_at": row.created_at,
    }


def _space_follow_item(row):
    visible = space_follow_subject_visible(row.organization)
    return {
        "id": str(row.pk),
        "subject_visible": visible,
        "space": {
            "kind": "space",
            "id": str(row.organization_id),
            "name": row.organization.name,
            "slug": row.organization.slug,
        } if visible else None,
        "followed_at": row.followed_at,
    }


def _profile_follow_item(row, *, viewer):
    target = row.organizer_profile
    visible = profile_follow_subject_visible(target, viewer=viewer)
    return {
        "id": str(row.pk),
        "subject_visible": visible,
        "profile": {
            "kind": "profile",
            "id": str(target.pk),
            "display_name": _display_name(target),
        } if visible else None,
        "followed_at": row.followed_at,
    }


def _decorate_saved_recognition_media(profile, bookmarks):
    """Only re-use already-published Discovery RECOGNIZE media in Moi.

    A bookmark records the viewer's own intent, not access to its subject.
    Preserve the Profile owner's title for their own Activity, but recheck
    current publication and Group eligibility for other-owned subjects.
    Media has its separate, stricter public recognition admission.
    """
    rows = bookmarks.get("items") if isinstance(bookmarks, dict) else None
    if not rows:
        return

    from accounts.models import UserProfile
    from activities.models import Activity
    from organizations.models import SpaceLifecycle
    from presentations.media_selectors import public_presentation_media_for_activities

    ids = [row["activity"]["id"] for row in rows if row.get("activity")]
    candidates = list(
        visible_bookmark_activities(profile).filter(pk__in=ids).select_related("space")
    )
    visible = {str(activity.pk) for activity in candidates}
    personally_owned = set(map(str, Activity.objects.filter(
        pk__in=ids, owner_profile=profile, space__isnull=True
    ).values_list("pk", flat=True)))
    for row in rows:
        activity_id = row["activity"]["id"]
        row["activity"]["available"] = activity_id in visible
        if activity_id not in visible and activity_id not in personally_owned:
            row["activity"]["title"] = "Possibilité indisponible"
    public_people = set(
        UserProfile.objects.filter(
            user_id__in=[a.owner_profile_id for a in candidates if a.owner_profile_id],
            public_profile=True,
            searchable=True,
            user__is_active=True,
        ).values_list("user_id", flat=True)
    )
    admitted = [
        activity for activity in candidates
        if (
            (activity.space_id is not None
             and activity.space.public_profile and activity.space.searchable
             and activity.space.lifecycle == SpaceLifecycle.ACTIVE
             and activity.space.verification_status != "suspended")
            or
            (activity.space_id is None and activity.owner_profile_id in public_people)
        )
    ]
    published = public_presentation_media_for_activities(admitted)
    for row in rows:
        activity_id = row["activity"]["id"]
        available = published.get(activity_id) or []
        media = next(
            (use for use in available
             if use.mime_type in {"image/jpeg", "image/png"}),
            None,
        )
        if media is None:
            continue
        row["media_bindings"] = [{
            "resource": {
                "kind": "presentation_media_use",
                "id": media.use_id,
                "url": reverse(
                    "presentations:published-media-file",
                    kwargs={"use_id": media.use_id},
                ),
                "mime_type": media.mime_type,
                "alt_text": media.alt_text,
            },
            "target": {"kind": "activity", "id": activity_id},
            "purpose": "RECOGNIZE",
        }]


def build_personal_considerations_data(profile, *, limit=ME_SECTION_LIMIT, offset=0, family=None):
    """Private facts explicitly chosen by the Profile; no inferred preference."""
    interests = (
        ProfileInterest.objects.filter(profile=profile, topic__is_active=True)
        .select_related("topic")
        .order_by("topic__label", "created_at", "id")
    )
    open_to = (
        ProfileOpenTo.objects.filter(profile=profile, is_active=True)
        .select_related("topic")
        .order_by("kind", "topic__label", "created_at", "id")
    )
    watches = (
        DiscoveryWatch.objects.filter(owner=profile)
        .select_related("dossier")
        .order_by("-updated_at", "id")
    )
    bookmarks = (
        ActivityBookmark.objects.filter(user=profile)
        .select_related("activity")
        .order_by("-created_at", "id")
    )
    followed_spaces = (
        OrganizationFollow.objects.filter(user=profile)
        .select_related("organization")
        .order_by("-followed_at", "id")
    )
    followed_profiles = (
        ProfileFollow.objects.filter(user=profile)
        .select_related("organizer_profile", "organizer_profile__profile")
        .order_by("-followed_at", "id")
    )
    collections = _family_slice(
        {
            "interests": (interests, _interest_item),
            "open_to": (open_to, _open_to_item),
            "watches": (watches, _watch_item),
            "bookmarks": (bookmarks, _bookmark_item),
            "followed_spaces": (followed_spaces, _space_follow_item),
            "followed_profiles": (followed_profiles, lambda row: _profile_follow_item(row, viewer=profile)),
        },
        limit=limit,
        offset=offset,
        family=family,
    )
    # Same admission on initial 6 items and on every continuation page.
    if "bookmarks" in collections:
        _decorate_saved_recognition_media(profile, collections["bookmarks"])
    return collections

def _authorized_space_item(space, *, has_private_space_authority):
    return {
        "kind": "space",
        "id": str(space.pk),
        "name": space.name,
        "slug": space.slug,
        # Owner-backed identity facts for the personal collective portrait.
        # No inferred logo or Activity media is published here.
        "archetype_label": space.get_archetype_display(),
        # Activity-scoped authority alone does not disclose private Space bio.
        "description": (
            (space.description or "")
            if space.public_profile or has_private_space_authority(space)
            else ""
        ),
        "relationship": "authorized_context",
        "can_act": True,
    }


def _team_membership_item(row):
    return {
        "kind": "team",
        "id": str(row.team_id),
        "name": row.team.name,
        "space": {
            "kind": "space",
            "id": str(row.team.organization_id),
            "name": row.team.organization.name,
            "slug": row.team.organization.slug,
        },
        "relationship": "membership",
    }


def _group_item(group):
    owner = None
    if group.space_id:
        owner = {
            "kind": "space",
            "id": str(group.space_id),
            "name": group.space.name,
            "slug": group.space.slug,
        }
    elif group.owner_profile_id:
        owner = {
            "kind": "profile",
            "id": str(group.owner_profile_id),
            "display_name": _display_name(group.owner_profile),
        }
    return {
        "kind": "group",
        "id": str(group.pk),
        "name": group.name,
        "slug": group.slug,
        "owner": owner,
        "active_member_count": int(getattr(group, "active_member_count", 0) or 0),
        "links": {
            "detail": reverse(
                "personal-projections:group-detail",
                kwargs={"pk": group.pk},
            ),
            "web": reverse("groups:detail", kwargs={"slug": group.slug}),
        },
    }


def build_personal_collectives_data(profile, *, limit=ME_SECTION_LIMIT, offset=0, family=None):
    """Compose relationships without treating membership as authority."""
    spaces = authorized_spaces(profile).order_by("name", "id")
    @cache
    def authority_ids():
        # One owner scope per projection. Never reuse across Profile/request.
        return space_authority_ids_for_profile(profile)

    def has_private_space_authority(space):
        ids = authority_ids()
        return ids is None or space.pk in ids

    team_memberships = (
        TeamMembership.objects.filter(
            user=profile,
            status=TeamMembershipStatus.ACTIVE,
            team__is_active=True,
        )
        .select_related("team__organization")
        .order_by("team__organization__name", "team__name", "id")
    )
    groups = groups_for_profile(profile).order_by("name", "id")
    return _family_slice(
        {
            "authorized_spaces": (spaces, lambda space: _authorized_space_item(space, has_private_space_authority=has_private_space_authority)),
            "teams": (team_memberships, _team_membership_item),
            "groups": (groups, _group_item),
        },
        limit=limit,
        offset=offset,
        family=family,
    )

def _asset_item(asset):
    latest_payload = None
    if getattr(asset, "preview_version_number", None) is not None:
        latest_payload = {
            "version": asset.preview_version_number,
            "issued_at": asset.preview_version_issued_at,
            "expires_at": asset.preview_version_expires_at,
            "created_at": asset.preview_version_created_at,
        }
    return {
        "kind": "personal_asset",
        "id": str(asset.pk),
        "title": asset.title,
        "asset_kind": asset.kind,
        "asset_kind_label": asset.get_kind_display(),
        "sensitivity": asset.sensitivity,
        "sensitivity_label": asset.get_sensitivity_display(),
        "latest_version": latest_payload,
        "links": {
            "detail": reverse(
                "personal-projections:resource-detail",
                kwargs={"pk": asset.pk},
            )
        },
    }


def _proof_item(proof):
    return {
        "kind": "proof",
        "id": str(proof.pk),
        "proof_type": proof.proof_type,
        "proof_type_label": proof.get_proof_type_display(),
        "status": proof.status,
        "status_label": proof.get_status_display(),
        "issued_at": proof.issued_at,
        "activity": {
            "kind": "activity",
            "id": str(proof.journey.activity_id),
            "title": proof.journey.activity.title,
        },
        "occurrence_id": str(proof.occurrence_id) if proof.occurrence_id else None,
    }


def _credential_item(credential):
    issuer = None
    if credential.issuer_space_id:
        issuer = {
            "kind": "space",
            "id": str(credential.issuer_space_id),
            "name": credential.issuer_space.name,
        }
    elif credential.issuer_profile_id:
        issuer = {
            "kind": "profile",
            "id": str(credential.issuer_profile_id),
            "display_name": _display_name(credential.issuer_profile),
        }
    return {
        "kind": "credential",
        "id": str(credential.pk),
        "title": credential.title,
        "credential_type": credential.credential_type,
        "credential_type_label": credential.get_credential_type_display(),
        "status": credential.status,
        "status_label": credential.get_status_display(),
        "issued_at": credential.issued_at,
        "issuer": issuer,
        "activity": {
            "kind": "activity",
            "id": str(credential.activity_id),
            "title": credential.activity.title,
        },
    }


def build_personal_resources_data(profile, *, limit=ME_SECTION_LIMIT, offset=0, family=None):
    latest = PersonalAssetVersion.objects.filter(asset_id=OuterRef("pk")).order_by(
        "-version",
        "-created_at",
    )
    assets = (
        personal_assets_for_controller(profile)
        .annotate(
            preview_version_number=Subquery(latest.values("version")[:1]),
            preview_version_issued_at=Subquery(latest.values("issued_at")[:1]),
            preview_version_expires_at=Subquery(latest.values("expires_at")[:1]),
            preview_version_created_at=Subquery(latest.values("created_at")[:1]),
        )
        .order_by("-updated_at", "id")
    )
    proofs = proofs_for_profile(profile).order_by('-issued_at', 'id')
    credentials = credentials_for_profile(profile)
    return _family_slice(
        {
            "documents": (assets, _asset_item),
            "proofs": (proofs, _proof_item),
            "credentials": (credentials, _credential_item),
        },
        limit=limit,
        offset=offset,
        family=family,
    )

def _passport_interest(row):
    return {
        "id": str(row.pk),
        "topic": {"code": row.topic.code, "label": row.topic.label},
        "public": bool(row.is_public),
    }


def _passport_open_to(row):
    return {
        "id": str(row.pk),
        "kind": row.kind,
        "label": row.get_kind_display(),
        "topic": (
            {"code": row.topic.code, "label": row.topic.label}
            if row.topic_id
            else None
        ),
        "public": bool(row.is_public),
        "searchable": bool(row.is_searchable),
    }


def _passport_topic_codes(activity):
    if activity is None:
        return []
    return [
        link.topic.code for link in activity.topic_links.all()
        if link.topic.is_active
    ]


def _passport_activity(activity):
    return {
        "kind": "activity",
        "id": str(activity.pk),
        "title": activity.title,
        "status": activity.status,
        "status_label": activity.get_status_display(),
        "visibility": activity.visibility,
        "topic_codes": _passport_topic_codes(activity),
    }


def _passport_proof(proof):
    return {
        **_proof_item(proof),
        "topic_codes": _passport_topic_codes(proof.journey.activity),
    }


def _passport_credential(credential):
    return {
        **_credential_item(credential),
        "topic_codes": _passport_topic_codes(credential.activity),
    }


def build_personal_passport_data(
    profile,
    *,
    variant=PASSPORT_COMPLETE,
    topic_codes=(),
    selected_activity_ids=None,
    selected_proof_ids=None,
    selected_credential_ids=None,
    selected_sections=None,
    excluded_activity_ids=(),
    excluded_proof_ids=(),
    excluded_credential_ids=(),
    excluded_sections=(),
):
    if variant not in PASSPORT_VARIANTS:
        raise ValueError("Variante Passeport inconnue.")

    projection = build_profile_passport(
        profile,
        variant=variant,
        topic_codes=topic_codes,
        selected_activity_ids=selected_activity_ids,
        selected_proof_ids=selected_proof_ids,
        selected_credential_ids=selected_credential_ids,
        selected_sections=selected_sections,
        excluded_activity_ids=excluded_activity_ids,
        excluded_proof_ids=excluded_proof_ids,
        excluded_credential_ids=excluded_credential_ids,
        excluded_sections=excluded_sections,
    )
    identity = dict(projection.identity)
    identity["links"] = [
        {"label": label, "url": url}
        for label, url in projection.identity.get("links", ())
    ]
    return {
        "variant": projection.variant,
        "identity": identity,
        "declared": {
            "interests": [_passport_interest(row) for row in projection.interests],
            "open_to": [_passport_open_to(row) for row in projection.open_to],
        },
        "collectives": {
            "team_affiliations": list(projection.team_affiliations),
            "group_affiliations": list(projection.group_affiliations),
            "authorized_space_affiliations": list(projection.authorized_space_affiliations),
            "active_space_mandates": list(projection.active_space_mandates),
        },
        "activities": [_passport_activity(row) for row in projection.activities],
        "experiences": list(projection.activity_involvements),
        "established": {
            "proofs": [_passport_proof(row) for row in projection.proofs],
        },
        "issued": {
            "credentials": [_passport_credential(row) for row in projection.credentials],
        },
        "topics": [
            {"id": str(topic.pk), "code": topic.code, "label": topic.label}
            for topic in projection.topics
        ],
    }


def _partner_item(partner):
    return {
        "kind": "partner_relationship",
        "id": str(partner.pk),
        "name": partner.display_name,
        "partner_kind": partner.kind,
        "partner_kind_label": partner.get_kind_display(),
        "status": partner.status,
        "status_label": partner.get_status_display(),
        "space": {
            "kind": "space",
            "id": str(partner.organization_id),
            "name": partner.organization.name,
            "slug": partner.organization.slug,
        },
        "links": {
            "detail": reverse(
                "personal-projections:partner-detail",
                kwargs={"pk": partner.pk},
            )
        },
    }


def build_personal_partners_data(profile, *, limit=ME_SECTION_LIMIT):
    relationships = (
        get_partners_visible_to(profile)
        .filter(user=profile)
        .select_related("organization")
        .order_by("organization__name", "name", "id")
    )
    return {
        "relationships": _bounded(relationships, _partner_item, limit=limit),
        "links": {
            "domain_api": "/api/v1/partners/partners/",
        },
    }


def _support_summary(profile):
    recognition_account = account_for_profile(profile)
    incoming_recognition = redemptions_requiring_beneficiary_response(profile).exists()

    loyalty_accounts = get_accounts_visible_to(profile).filter(user=profile)
    loyalty_subscriptions = get_subscriptions_visible_to(profile).filter(user=profile)
    loyalty_available = loyalty_accounts.exists() or loyalty_subscriptions.exists()

    personal_partners = get_partners_visible_to(profile).filter(
        user=profile,
        status=PartnerStatus.ACTIVE,
    )
    return {
        "recognition": {
            "available": recognition_account is not None or incoming_recognition,
            "needs_response": incoming_recognition,
            "points_balance": (
                recognition_account.points_balance
                if recognition_account is not None
                else 0
            ),
            "links": {"api": "/api/v1/recognition/me/"},
        },
        "loyalty": {
            "available": loyalty_available,
            "account_count": loyalty_accounts.count(),
            "subscription_count": loyalty_subscriptions.count(),
            "links": {"api": "/api/v1/loyalty/me/"},
        },
        "partners": {
            "available": personal_partners.exists(),
            "count": personal_partners.count(),
            "links": {"api": reverse("personal-projections:partners")},
        },
    }


def build_personal_me_data(*, profile, request=None, observed_at=None):
    """Compose the Mature personal Moi surface from owner-domain read models."""
    observed_at = observed_at or timezone.now()
    profile_id = str(profile.pk)
    identity = _identity_payload(profile, request)
    passport = {
        "available": True,
        "links": {"api": reverse("personal-projections:passport")},
    }
    considerations = build_personal_considerations_data(
        profile,
        limit=ME_PREVIEW_LIMIT,
    )
    collectives = build_personal_collectives_data(
        profile,
        limit=ME_PREVIEW_LIMIT,
    )
    resources = build_personal_resources_data(
        profile,
        limit=ME_PREVIEW_LIMIT,
    )
    support = _support_summary(profile)
    return {
        "surface": "me",
        "actor": {"type": "profile", "id": profile_id},
        "viewer": {"type": "profile", "id": profile_id},
        "freshness": {
            "state": "fresh",
            "observed_at": observed_at.isoformat(),
        },
        "selection": {"state": "ready", "reason": None},
        "identity": identity,
        "passport": passport,
        "considerations": considerations,
        "collectives": collectives,
        "resources": resources,
        "support": support,
        "sections": {
            "identity": {"state": "known"},
            "passport": {"state": "available"},
            "considerations": _section_state(considerations),
            "collectives": _section_state(collectives),
            "resources": _section_state(resources),
            "support": {"state": "known"},
        },
        "items": [],
        "capabilities": [],
        "handoffs": [],
        "continuation": None,
        "terminal": {"state": "ok", "message": None},
        "links": {
            "self": reverse("personal-projections:me"),
            "identity_update": reverse("profile-update"),
            "considerations": reverse("personal-projections:considerations"),
            "collectives": reverse("personal-projections:collectives"),
            "passport": reverse("personal-projections:passport"),
            "resources": reverse("personal-projections:resources"),
            "partners": reverse("personal-projections:partners"),
            "accesses": reverse("personal-projections:accesses"),
            "history": reverse("personal-projections:history"),
        },
    }
