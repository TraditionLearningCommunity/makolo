"""Explicit, deterministic inspection of a private Mark receipt.

Intake still belongs to Sharing. Discovery and Journey retain their respective
authorization and mutation rules. Nothing is executed by receiving a bundle.
"""
from urllib.parse import urlsplit
from uuid import UUID

from django.conf import settings
from django.http import Http404
from defusedxml.common import DefusedXmlException
from django.urls import Resolver404, resolve, reverse
from django.utils.http import urlencode

from core.api.now_media_views import DOCX_MIME, _docx_readable_text
from journeys.collaboration_services import SAFE_MIME_TYPES
from journeys.models import Journey, TERMINAL_JOURNEY_STATUSES
from sharing.inbound_models import InboundCaptureSourceKind, InboundCaptureStatus
from space_assets.services import can_manage_documents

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


def eligible_journeys(profile):
    return Journey.objects.filter(beneficiary=profile, beneficiary_space__isnull=True).exclude(
        status__in=TERMINAL_JOURNEY_STATUSES,
    )


def can_attach_capture(capture, *, space):
    if space is not None or capture.status != InboundCaptureStatus.PENDING or capture.is_expired:
        return False
    return (
        capture.source_kind != InboundCaptureSourceKind.FILE
        or capture.mime_type in SAFE_MIME_TYPES
    )


def inspect_receipt(bundle):
    """Only after explicit inspection, give original text/links and metadata.

    No document interpretation is inferred. UTF-8 text preview is a bounded
    extraction from a validated TXT file; every other format stays its original
    media, available through the scoped download operation.
    """
    space = bundle.space
    pending = []
    for capture in bundle.captures.filter(created_by=bundle.created_by).order_by("created_at", "pk"):
        item = {
            "capture_id": str(capture.pk),
            "kind": capture.source_kind,
            "status": "expired" if capture.is_expired else capture.status,
            "filename": capture.original_filename,
            "mime_type": capture.mime_type,
            "size": capture.size,
            "can_attach": can_attach_capture(capture, space=space),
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
            document = capture.absorbed_space_document
            if document and document.space_id == space.pk and can_manage_documents(bundle.created_by, space):
                item["space_document_id"] = str(document.pk)
                item["space_document_web"] = reverse("organizations:space-document-detail", kwargs={
                    "slug": space.slug, "document_id": document.pk,
                })
        pending.append(item)

    journeys = []
    if any(item["can_attach"] for item in pending):
        journeys = [
            {"id": str(journey.pk), "label": journey.activity.title}
            for journey in eligible_journeys(bundle.created_by).select_related("activity").order_by("-updated_at", "pk")[:MAX_JOURNEYS]
        ]
    return {"items": pending, "journeys": journeys}
