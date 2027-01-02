"""Space-owned resources for Nous: compose established owners, never copy files.

This is a bounded read model. It is not an asset store or an authorization
grant: SpaceDocument owns institutional documents, Presentation owns reusable
media/templates/themes, and Trust owns issued Credentials. A received external
certificate remains a SpaceDocument; it is not promoted into a Trust Credential.
PersonalAsset and ActivityResource never become Space assets.
"""
from __future__ import annotations

from django.db.models import OuterRef, Prefetch, Subquery, prefetch_related_objects

from authorization.constants import PermissionCode
from authorization.selectors import has_direct_space_permission
from authorization.services import can
from presentations.asset_models import PresentationAsset
from presentations.enums import VersionStatus
from presentations.media_models import PresentationMediaState, PresentationMediaUse
from presentations.models import PresentationTemplateVersion, PresentationThemeVersion
from space_assets.models import SpaceDocument, SpaceDocumentVersion
from space_assets.services import visible_documents, can_manage_documents
from trust.credential_models import Credential
from trust.credential_selectors import credentials_issued_by_space

PAGE_SIZE = 20
PREVIEW_LIMIT = 4
RESOURCE_KINDS = (
    "document", "asset", "template", "theme", "credential", "received_title",
)
# These are the currently established institutional owners, not a claim
# that every kind of corporate document has a canonical Makolo owner.
RESOURCE_COVERAGE = {
    "state": "partial",
    "owners": [
        "space_assets.documents",
        "presentations.assets",
        "presentations.library",
        "trust.credentials",
    ],
}


def can_view_space_resources(*, profile, space):
    """The included private documents require current institutional authority."""
    return (
        has_direct_space_permission(profile, space, PermissionCode.SPACE_VIEW)
        or has_direct_space_permission(profile, space, PermissionCode.SPACE_MANAGE)
    )


def _families(space, profile):
    manager = can_manage_documents(profile, space)
    trust_manager = can(profile, PermissionCode.SPACE_TRUST_MANAGE, space=space)
    documents = visible_documents(actor=profile, space=space).order_by("-updated_at", "-pk")
    latest_version = SpaceDocumentVersion.objects.filter(document_id=OuterRef("pk")).order_by("-version")
    return {
        "document": documents,
        "asset": (
            PresentationAsset.objects.filter(owner_space=space).order_by("-created_at", "-pk")
            if manager else PresentationAsset.objects.none()
        ),
        "template": PresentationTemplateVersion.objects.filter(
            template__owner_space=space,
            status=VersionStatus.PUBLISHED,
        ).select_related("template").order_by("-published_at", "-pk"),
        "theme": PresentationThemeVersion.objects.filter(
            theme__owner_space=space,
            status=VersionStatus.PUBLISHED,
        ).select_related("theme").order_by("-published_at", "-pk"),
        "received_title": documents.filter(kind="certificate").annotate(
            owner_issued_at=Subquery(latest_version.values("issued_at")[:1]),
        ),
        "credential": (
            credentials_issued_by_space(space, valid_only=True)
            if trust_manager else Credential.objects.none()
        ),
    }


def _asset_use_candidates():
    return (
        PresentationMediaUse.objects.exclude(state=PresentationMediaState.RETIRED)
        .select_related("activity", "occurrence")
        .order_by("-updated_at", "pk")
    )


def _asset_uses(asset, *, profile):
    rows = getattr(asset, "resource_use_candidates", None)
    if rows is None:
        rows = _asset_use_candidates().filter(asset=asset)[:20]
    visible = []
    for use in rows:
        if not can(profile, PermissionCode.ACTIVITY_VIEW, activity=use.activity):
            continue
        visible.append({
            "id": str(use.pk),
            "activity_id": str(use.activity_id),
            "activity_title": use.activity.title,
            "occurrence_id": str(use.occurrence_id) if use.occurrence_id else None,
            "purpose": use.purpose,
            "purpose_label": use.get_purpose_display(),
            "state": use.state,
            "state_label": use.get_state_display(),
            "alt_text": use.alt_text,
        })
    return visible


def _item(kind, row, *, slug, profile):
    if kind == "document":
        return {
            "kind": kind,
            "id": str(row.pk),
            "title": row.title,
            "detail": "Document de l’Espace" + (
                " · Confidentiel" if row.visibility == "restricted" else ""
            ),
            "issued_at": None,
            "owner": "space_assets",
            "handoff": f"/space/{slug}/us/documents/{row.pk}",
        }
    if kind == "asset":
        uses = _asset_uses(row, profile=profile)
        first_use = uses[0] if uses else None
        title = (
            first_use["alt_text"]
            if first_use and first_use["alt_text"]
            else "Image de présentation"
        )
        detail = (
            f"Utilisée dans {first_use['activity_title']}"
            if first_use else "Disponible pour les présentations de cet Espace"
        )
        return {
            "kind": kind,
            "id": str(row.pk),
            "title": title,
            "detail": detail,
            "issued_at": row.created_at.isoformat(),
            "owner": "presentations",
            "handoff": None,
            "metadata": {
                "mime_type": row.mime_type,
                "size": row.size,
                "width": row.width,
                "height": row.height,
                "created_at": row.created_at.isoformat(),
                "preview_path": (
                    f"/api/v1/presentations/spaces/{slug}/assets/{row.pk}/file/"
                ),
                "uses": uses,
                "use_count": len(uses),
            },
        }
    if kind == "received_title":
        return {
            "kind": kind,
            "id": str(row.pk),
            "title": row.title,
            "detail": "Titre reçu · document de cet Espace",
            "issued_at": row.owner_issued_at.isoformat() if row.owner_issued_at else None,
            "owner": "space_assets",
            "handoff": f"/space/{slug}/us/documents/{row.pk}",
        }
    if kind == "credential":
        return {
            "kind": kind,
            "id": str(row.pk),
            "title": row.title,
            "detail": "Titre institutionnel émis par cet Espace",
            "issued_at": row.issued_at.isoformat(),
            "owner": "trust",
            "handoff": None,
            "metadata": {
                "credential_type": row.credential_type,
                "status": row.status,
                "public_id": str(row.public_id),
                "issued_at": row.issued_at.isoformat(),
                "revoked_at": row.revoked_at.isoformat() if row.revoked_at else None,
            },
        }
    subject = row.template if kind == "template" else row.theme
    return {
        "kind": kind,
        "id": str(row.pk),
        "title": subject.name,
        "detail": (
            "Modèle de présentation" if kind == "template"
            else "Thème de présentation"
        ) + f" · version {row.version_number}",
        "issued_at": row.published_at.isoformat() if row.published_at else None,
        "owner": "presentations",
        # Flutter owns the local detail presentation; Presentation remains the
        # owner of the version itself.
        "handoff": None,
        "metadata": {
            "version_number": row.version_number,
            "status": row.status,
            "visibility": subject.visibility,
            "provenance": subject.provenance,
        },
    }


def build_space_us_resources_projection(
    *, profile, space, kind=None, offset=0, preview=False, query=""
):
    """Return only authorized Space subject/ownership sources, without blobs."""
    if not can_view_space_resources(profile=profile, space=space):
        return None
    if kind is not None and kind not in RESOURCE_KINDS:
        raise ValueError("Unknown resource kind")
    if not isinstance(offset, int) or offset < 0 or offset > 100000:
        raise ValueError("Invalid resource offset")

    query = str(query or "").strip()[:120]
    if query and (preview or kind not in (None, "document", "received_title")):
        raise ValueError("Search is only available for institutional documents")
    families = _families(space, profile)
    counts = {name: qs.count() for name, qs in families.items()}
    # received_title is a focused view of document, not a second owned asset.
    total = sum(
        counts[name] for name in ("document", "asset", "template", "theme", "credential")
    )
    if preview:
        # One preview per actual owner family; received_title is already a
        # document view and would otherwise duplicate the same owned file.
        items = []
        for name in ("document", "asset", "template", "theme", "credential"):
            items.extend(
                _item(name, row, slug=space.slug, profile=profile)
                for row in families[name][:1]
            )
        return {
            "space_id": str(space.pk),
            "visibility": "visible",
            "items": items,
            "count": total,
            "counts": counts,
            "has_more": total > len(items),
            "coverage": RESOURCE_COVERAGE,
        }

    if kind is None:
        # Explicit family paging avoids a misleading cross-domain cursor.
        kind = RESOURCE_KINDS[0]
    selected = families[kind]
    if query:
        selected = selected.filter(title__icontains=query)
    rows = list(selected[offset:offset + PAGE_SIZE + 1])
    page = rows[:PAGE_SIZE]
    if kind == "asset":
        # Django applies the slice per parent. Load only the selected page,
        # before the same owner permission checks as the single-asset path.
        prefetch_related_objects(
            page,
            Prefetch(
                "uses",
                queryset=_asset_use_candidates()[:20],
                to_attr="resource_use_candidates",
            ),
        )
    return {
        "space_id": str(space.pk),
        "visibility": "visible",
        "kind": kind,
        "items": [_item(kind, row, slug=space.slug, profile=profile) for row in page],
        "count": selected.count() if query else counts[kind],
        "query": query,
        "counts": counts,
        "total_count": total,
        "has_more": len(rows) > PAGE_SIZE,
        "next_offset": offset + len(page),
        "coverage": RESOURCE_COVERAGE,
    }
