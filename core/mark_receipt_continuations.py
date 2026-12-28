"""Explicit, deterministic inspection of a private Mark receipt.

Intake still belongs to Sharing. Discovery and Journey retain their respective
authorization and mutation rules. Nothing is executed by receiving a bundle.
"""
from urllib.parse import urlsplit
from uuid import UUID

from django.conf import settings
from django.http import Http404
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from defusedxml.common import DefusedXmlException
from django.urls import Resolver404, resolve, reverse
from django.utils.http import urlencode

from authorization.constants import PermissionCode
from authorization.selectors import has_direct_space_permission
from core.api.now_media_views import DOCX_MIME, _docx_readable_text
from journeys.collaboration_services import SAFE_MIME_TYPES, artifacts_for_actor
from journeys.models import Journey, TERMINAL_JOURNEY_STATUSES, WorkflowKind
from sharing.inbound_models import InboundCapture, InboundCaptureBundle, InboundCaptureSourceKind, InboundCaptureStatus
from objectives.models import Dossier, DossierJourneyLink, DossierLifecycle, Project
from objectives.services import can_view_dossier, can_view_project, can_manage_dossier, link_journey
from space_assets.services import can_manage_documents
from services.space_beneficiary import can_act_for_space, can_read_space_service_journey

MAX_PREVIEW_CHARS = 600
MAX_JOURNEYS = 25


def exact_discovery_reference(url, *, profile, space):
    """Match only a configured Makolo origin and actual Discovery owner route.

    Do not fetch the submitted URL, follow redirects or guess semantic matches.
    A recognized URL is not authorization: the owner must resolve its item.
    """
    try:
        parsed = urlsplit(url)
        official = urlsplit(settings.MAKOLO_PUBLIC_BASE_URL)
        if (
            (parsed.scheme, parsed.netloc.lower()) != (official.scheme, official.netloc.lower())
            or parsed.username is not None
        ):
            return None
        route = resolve(parsed.path)
        if route.view_name not in {"discovery:possibility-detail", "discovery_api:item-detail"}:
            return None
        family = route.kwargs["family"]
        identifier = UUID(str(route.kwargs["item_id"]))
    except (Resolver404, KeyError, ValueError, TypeError):
        return None

    from discovery.api.composition import detail_candidate

    candidate = detail_candidate(family, identifier, profile=None if space else profile)
    if candidate is None:
        return None
    link = reverse("discovery:possibility-detail", kwargs={"family": family, "item_id": identifier})
    if space is not None:
        link += "?" + urlencode({"context": "space", "space": space.slug})
    return {"family": family, "id": str(identifier), "web": link}


def exact_owner_reference(url, *, profile, space):
    """An explicit official owner URL is a retrieval hint, never authority.

    Personal Mark only exposes the Profile's own records. The Space lens
    only exposes Objectives of that same Space; no cross-actor lookup.
    """
    try:
        parsed = urlsplit(url)
        official = urlsplit(settings.MAKOLO_PUBLIC_BASE_URL)
        if ((parsed.scheme, parsed.netloc.lower()) != (official.scheme, official.netloc.lower())
                or parsed.username is not None):
            return None
        route = resolve(parsed.path)
        routes = {
            "core:participant-journey-detail": ("journey", "pk"),
            "personal-detail-projections:journey-detail": ("journey", "pk"),
            "objectives:dossier-detail": ("dossier", "dossier_id"),
            "objectives_api:dossier-detail": ("dossier", "pk"),
            "objectives:project-detail": ("project", "project_id"),
            "objectives_api:project-detail": ("project", "pk"),
        }
        kind, field = routes[route.view_name]
        identifier = UUID(str(route.kwargs[field]))
    except (Resolver404, KeyError, ValueError, TypeError):
        return None
    if kind == "journey":
        if space is not None:
            # The personal Journey URL cannot stand for a collective case.
            return None
        item = Journey.objects.filter(pk=identifier, beneficiary=profile).select_related("activity").first()
        if item is None:
            return None
        label = item.activity.title
        web = reverse("core:participant-journey-detail", kwargs={"pk": identifier})
    else:
        model, permission = (Dossier, can_view_dossier) if kind == "dossier" else (Project, can_view_project)
        scope = {"owning_space": space} if space is not None else {"owner_profile": profile}
        if space is not None and (
            space.lifecycle != "active"
            or not has_direct_space_permission(profile, space, PermissionCode.SPACE_MANAGE)
        ):
            return None
        item = model.objects.filter(pk=identifier, **scope).first()
        if item is None or not permission(profile, item):
            return None
        label = item.title
        web = reverse(f"objectives:{kind}-detail", kwargs={f"{kind}_id": identifier})
        if space is not None:
            web += "?" + urlencode({"context": "space", "space": space.slug})
    return {"kind": kind, "id": str(identifier), "label": label, "web": web}


def personal_dossier_continuations(profile, journey_id):
    """Only open, personally carried Dossiers; active owner relation is truth."""
    own = Dossier.objects.filter(owner_profile=profile)
    linked = list(own.filter(journey_links__journey_id=journey_id, journey_links__is_active=True)
                  .order_by("-updated_at", "pk")[:MAX_JOURNEYS])
    linked_ids = DossierJourneyLink.objects.filter(journey_id=journey_id, is_active=True).values("dossier_id")
    choices = own.filter(lifecycle__in=[DossierLifecycle.DRAFT, DossierLifecycle.ACTIVE]).exclude(
        pk__in=linked_ids,
    ).order_by("-updated_at", "pk")[:MAX_JOURNEYS]
    def project(dossier):
        return {
            "id": str(dossier.pk), "label": dossier.title,
            "web": reverse("objectives:dossier-detail", kwargs={"dossier_id": dossier.pk}),
        }
    return {"choices": [project(d) for d in choices], "linked": [project(d) for d in linked]}


@transaction.atomic
def link_receipt_journey_to_dossier(*, actor, receipt, capture_id, dossier_id):
    """Link, not copy: the existing Objectives owner validates and persists it."""
    receipt = InboundCaptureBundle.objects.select_for_update(of=("self",)).filter(
        pk=receipt.pk, created_by=actor, space__isnull=True,
    ).first()
    if receipt is None or receipt.is_expired:
        raise PermissionDenied("Demande inaccessible.")
    capture = InboundCapture.objects.select_for_update(of=("self",)).filter(
        pk=capture_id, bundles=receipt, created_by=actor,
        status=InboundCaptureStatus.PENDING, source_kind=InboundCaptureSourceKind.URL,
    ).first()
    if capture is None or capture.is_expired:
        raise PermissionDenied("Élément inaccessible.")
    reference = exact_owner_reference(capture.source_url, profile=actor, space=None)
    if reference is None or reference["kind"] != "journey":
        raise PermissionDenied("Cette démarche n’est pas accessible.")
    journey = Journey.objects.filter(pk=reference["id"], beneficiary=actor).first()
    dossier = Dossier.objects.select_for_update(of=("self",)).filter(
        pk=dossier_id, owner_profile=actor,
    ).first()
    if not journey or not dossier or not can_manage_dossier(actor, dossier):
        raise PermissionDenied("Destination inaccessible.")
    # A replay may return a currently active link even if the Dossier closed
    # since success; it never creates a new link in a closed Dossier.
    if dossier.lifecycle not in (DossierLifecycle.DRAFT, DossierLifecycle.ACTIVE):
        existing = DossierJourneyLink.objects.filter(dossier=dossier, journey=journey, is_active=True).first()
        if existing:
            return existing
        raise ValidationError("Ce Dossier est terminé.")
    return link_journey(actor=actor, dossier=dossier, journey=journey)


def eligible_journeys(profile):
    return Journey.objects.filter(beneficiary=profile, beneficiary_space__isnull=True).exclude(
        status__in=TERMINAL_JOURNEY_STATUSES,
    )


def can_attach_capture(capture, *, space):
    if capture.status != InboundCaptureStatus.PENDING or capture.is_expired:
        return False
    if space is not None:
        return bool(
            space.lifecycle == "active"
            and has_direct_space_permission(capture.created_by, space, PermissionCode.SPACE_MANAGE)
            and can_act_for_space(capture.created_by, space)
            and capture.source_kind == InboundCaptureSourceKind.FILE
            and capture.mime_type in SAFE_MIME_TYPES and capture.file
            and 0 < capture.size <= int(getattr(settings, "DATA_UPLOAD_MAX_MEMORY_SIZE", 12 * 1024 * 1024))
        )
    return (
        capture.source_kind != InboundCaptureSourceKind.FILE
        or capture.mime_type in SAFE_MIME_TYPES
    )


def eligible_space_journeys(actor, space):
    if not has_direct_space_permission(actor, space, PermissionCode.SPACE_MANAGE) or not can_act_for_space(actor, space):
        return Journey.objects.none()
    return Journey.objects.filter(
        beneficiary_space=space, workflow=WorkflowKind.SERVICE,
        service_context__isnull=False,
    ).exclude(status__in=TERMINAL_JOURNEY_STATUSES)


def inspect_receipt(bundle):
    """Only after explicit inspection, give original text/links and metadata.

    No document interpretation is inferred. UTF-8 text preview is a bounded
    extraction from a validated TXT file; every other format stays its original
    media, available through the scoped download operation.
    """
    space = bundle.space
    pending = []
    candidates = (eligible_space_journeys(bundle.created_by, space) if space
                  else eligible_journeys(bundle.created_by))
    choices = [
        {"id": str(journey.pk), "label": journey.activity.title}
        for journey in candidates.select_related("activity").order_by("-updated_at", "pk")[:MAX_JOURNEYS]
    ]
    for capture in bundle.captures.filter(created_by=bundle.created_by).order_by("created_at", "pk"):
        item = {
            "capture_id": str(capture.pk),
            "kind": capture.source_kind,
            "status": "expired" if capture.is_expired else capture.status,
            "filename": capture.original_filename,
            "mime_type": capture.mime_type,
            "size": capture.size,
            "can_attach": can_attach_capture(capture, space=space) and (space is None or bool(choices)),
            "can_save_space_document": bool(
                space is not None and space.lifecycle == "active"
                and can_manage_documents(bundle.created_by, space)
                and capture.status == InboundCaptureStatus.PENDING and not capture.is_expired
                and capture.source_kind == InboundCaptureSourceKind.FILE
                and capture.mime_type in SAFE_MIME_TYPES and capture.file
                and 0 < capture.size <= int(getattr(settings, "DATA_UPLOAD_MAX_MEMORY_SIZE", 12 * 1024 * 1024))
            ),
        }
        if capture.status == InboundCaptureStatus.PENDING and not capture.is_expired:
            if capture.source_kind == InboundCaptureSourceKind.TEXT:
                item["text"] = capture.text[:MAX_PREVIEW_CHARS]
                item["truncated"] = len(capture.text) > MAX_PREVIEW_CHARS
            elif capture.source_kind == InboundCaptureSourceKind.URL:
                item["url"] = capture.source_url
                item["discovery"] = exact_discovery_reference(
                    capture.source_url, profile=bundle.created_by, space=space,
                )
                reference = exact_owner_reference(capture.source_url, profile=bundle.created_by, space=space)
                if reference is not None:
                    item["owner_reference"] = reference
                    if reference["kind"] == "journey" and space is None:
                        item["dossier_continuations"] = personal_dossier_continuations(
                            bundle.created_by, reference["id"],
                        )
            elif capture.file:
                item["can_download"] = True
                if capture.mime_type in {"text/plain", DOCX_MIME}:
                    try:
                        with capture.file.open("rb") as stream:
                            if capture.mime_type == DOCX_MIME:
                                preview = _docx_readable_text(stream)
                                bounded = len(preview) > MAX_PREVIEW_CHARS
                            else:
                                raw = stream.read(MAX_PREVIEW_CHARS * 4 + 1)
                                preview = raw.decode("utf-8", errors="ignore")
                                bounded = len(raw) > MAX_PREVIEW_CHARS * 4 or len(preview) > MAX_PREVIEW_CHARS
                        item["text"] = preview[:MAX_PREVIEW_CHARS]
                        item["truncated"] = bounded
                    except (OSError, ValueError, Http404, DefusedXmlException):
                        # Download/attachment remain explicit; no fictional preview.
                        item["preview_unavailable"] = True
        elif capture.status == InboundCaptureStatus.ABSORBED and space is None:
            target = capture.absorbed_artifact or capture.absorbed_note
            if target and target.journey.beneficiary_id == bundle.created_by_id:
                item["journey_id"] = str(target.journey_id)
                item["journey_web"] = reverse("core:participant-journey-detail", kwargs={"pk": target.journey_id})
        elif capture.status == InboundCaptureStatus.ABSORBED and space is not None:
            artifact = capture.absorbed_artifact
            if (
                artifact and artifact.journey.beneficiary_space_id == space.pk
                and can_read_space_service_journey(bundle.created_by, artifact.journey)
                and artifacts_for_actor(actor=bundle.created_by, journey=artifact.journey).filter(pk=artifact.pk).exists()
            ):
                item["space_journey_id"] = str(artifact.journey_id)
                item["space_journey_label"] = artifact.journey.activity.title
                item["space_journey_web"] = reverse("organizations:space-beneficiary-journey", kwargs={
                    "slug": space.slug, "journey_id": artifact.journey_id,
                })
                item["artifact_id"] = str(artifact.pk)
            document = capture.absorbed_space_document
            if document and document.space_id == space.pk and can_manage_documents(bundle.created_by, space):
                item["space_document_id"] = str(document.pk)
                item["space_document_web"] = reverse("organizations:space-document-detail", kwargs={
                    "slug": space.slug, "document_id": document.pk,
                })
        pending.append(item)

    journeys = []
    if any(item["can_attach"] for item in pending):
        journeys = choices
    return {"items": pending, "journeys": journeys}
