"""Private, owner-authorized multimodal reception for Makolo Mark.

A receipt only confirms intake into sharing.InboundCapture. It does not
execute the request or transfer any Permission, Access or Proof.
"""
import json
from collections.abc import Mapping
from uuid import UUID

from django.core.exceptions import PermissionDenied as DomainPermissionDenied
from django.http import FileResponse

from django.core.exceptions import ValidationError as DomainValidationError
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from authorization.constants import PermissionCode
from authorization.selectors import has_direct_space_permission
from core.api.me_views import PersonalProjectionAPIView
from core.api.projections import projection_envelope
from organizations.api.workspace_projection import workspace_spaces
from sharing.inbound_bundle_services import bundle_receipt, receive_inbound_bundle
from sharing.inbound_models import (
    InboundCaptureBundle, InboundCaptureSourceKind, InboundCaptureStatus,
)
from sharing.document_services import (
    absorb_capture_into_journey, absorb_capture_into_space_document,
    absorb_capture_into_space_beneficiary_journey,
)
from core.mark_receipt_continuations import (
    can_attach_capture, eligible_journeys, inspect_receipt, link_receipt_journey_to_dossier,
)


class MarkIntakeThrottle(UserRateThrottle):
    rate = "30/hour"


def _decode_json(value, expected, field):
    if value is None or value == "":
        return expected()
    try:
        decoded = json.loads(value) if isinstance(value, str) else value
    except (ValueError, TypeError) as exc:
        raise ValidationError({field: ["Valeur invalide."]}) from exc
    if not isinstance(decoded, expected):
        raise ValidationError({field: ["Format invalide."]})
    return decoded


def _receive(request, *, space, projection):
    permitted = {"request_key", "text", "links", "context", "files"}
    unexpected = set(request.data.keys()) - permitted
    if unexpected:
        raise ValidationError({"request": ["Paramètres non autorisés."]})
    links = _decode_json(request.data.get("links"), list, "links")
    context = _decode_json(request.data.get("context"), dict, "context")
    files = request.FILES.getlist("files")
    try:
        receipt, created = receive_inbound_bundle(
            actor=request.user, space=space,
            request_key=str(request.data.get("request_key") or ""),
            text=request.data.get("text", ""),
            links=links, context=context, files=files,
        )
    except DomainValidationError as exc:
        raise ValidationError({"request": exc.messages}) from exc
    observed_at = timezone.now()
    result = Response(
        projection_envelope(
            projection=projection,
            data=bundle_receipt(receipt),
            generated_at=observed_at,
            **({"scope": "space"} if space is not None else {}),
        ),
        status=201 if created else 200,
    )
    result["Cache-Control"] = "private, no-store"
    result["X-Content-Type-Options"] = "nosniff"
    return result


def _owned_receipt(request, *, space, receipt_id):
    receipt = InboundCaptureBundle.objects.filter(
        pk=receipt_id, created_by=request.user, space=space,
    ).select_related("space").first()
    if receipt is None:
        raise NotFound()
    return receipt


def _receipt_item(receipt, capture_id):
    try:
        identifier = UUID(str(capture_id))
    except (ValueError, TypeError, AttributeError):
        raise NotFound()
    capture = receipt.captures.filter(pk=identifier, created_by=receipt.created_by).first()
    if capture is None or receipt.is_expired:
        raise NotFound()
    return capture


def _receipt(request, *, space, receipt_id, projection):
    receipt = _owned_receipt(request, space=space, receipt_id=receipt_id)
    download = request.query_params.get("download_capture")
    if download:
        capture = _receipt_item(receipt, download)
        if (
            capture.source_kind != InboundCaptureSourceKind.FILE
            or capture.status != InboundCaptureStatus.PENDING
            or capture.is_expired or not capture.file
        ):
            raise NotFound()
        try:
            stream = capture.file.open("rb")
        except (OSError, ValueError) as exc:
            raise NotFound() from exc
        response = FileResponse(
            stream, as_attachment=True, filename=capture.original_filename,
            content_type="application/octet-stream",
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
    data = bundle_receipt(receipt)
    if request.query_params.get("inspect") == "1" and not receipt.is_expired:
        data["inspection"] = inspect_receipt(receipt)
    result = Response(projection_envelope(
        projection=projection, data=data,
        generated_at=timezone.now(),
        **({"scope": "space"} if space is not None else {}),
    ))
    result["Cache-Control"] = "private, no-store"
    result["X-Content-Type-Options"] = "nosniff"
    return result


def _recent_receipts(request, *, space, projection):
    """Bounded, actor-scoped history of actual Sharing receipts.

    A locally lost request key must not make a successfully received batch
    undiscoverable. This is not an inbox of interpreted actions.
    """
    batches = list(
        InboundCaptureBundle.objects.filter(
            created_by=request.user, space=space,
        )
        .select_related("space")
        .prefetch_related("captures")
        .order_by("-received_at", "-pk")[:11]
    )
    result = Response(projection_envelope(
        projection=projection,
        data={
            "receipts": [bundle_receipt(bundle) for bundle in batches[:10]],
            "has_more": len(batches) > 10,
        },
        generated_at=timezone.now(),
        **({"scope": "space"} if space is not None else {}),
    ))
    result["Cache-Control"] = "private, no-store"
    result["X-Content-Type-Options"] = "nosniff"
    return result


class PersonalMarkIntakeAPIView(PersonalProjectionAPIView):
    projection_code = "personal.mark.intake"
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        self._guard_personal_scope(request)
        if request.query_params.get("recent") == "1":
            return _recent_receipts(
                request, space=None, projection=self.projection_code,
            )
        key = str(request.query_params.get("request_key") or "")
        if not key or len(key) > 64:
            raise ValidationError({"request_key": "Identifiant requis."})
        bundle = InboundCaptureBundle.objects.filter(
            created_by=request.user, space__isnull=True, request_key=key,
        ).first()
        if bundle is None:
            raise NotFound()
        return _receipt(
            request, space=None, receipt_id=bundle.pk,
            projection=self.projection_code,
        )


    def get_throttles(self):
        checks = super().get_throttles()
        if self.request.method == "POST":
            checks.append(MarkIntakeThrottle())
        return checks

    def post(self, request):
        self._guard_personal_scope(request, include_body=True)
        return _receive(request, space=None, projection=self.projection_code)


class PersonalMarkReceiptAPIView(PersonalProjectionAPIView):
    projection_code = "personal.mark.intake"
    parser_classes = [JSONParser, FormParser]

    def post(self, request, receipt_id):
        self._guard_personal_scope(request, include_body=True)
        if isinstance(request.data, Mapping) and request.data.get("action") == "link_journey_to_dossier":
            if set(request.data) != {"action", "capture_id", "dossier_id"}:
                raise ValidationError("Action non autorisée.")
            receipt = _owned_receipt(request, space=None, receipt_id=receipt_id)
            capture = _receipt_item(receipt, request.data["capture_id"])
            try:
                dossier_id = UUID(str(request.data["dossier_id"]))
            except (TypeError, ValueError, AttributeError):
                raise NotFound()
            try:
                link = link_receipt_journey_to_dossier(
                    actor=request.user, receipt=receipt, capture_id=capture.pk, dossier_id=dossier_id,
                )
            except DomainPermissionDenied as exc:
                raise NotFound() from exc
            except DomainValidationError as exc:
                raise ValidationError({"request": exc.messages}) from exc
            return self._response({
                "state": "completed", "action_confirmed": True,
                "capture_id": str(capture.pk), "dossier_id": str(link.dossier_id),
                "journey_id": str(link.journey_id), "link_id": str(link.pk),
            }, observed_at=timezone.now())
        if (not isinstance(request.data, Mapping)
                or set(request.data) != {"action", "capture_id", "journey_id"}
                or request.data["action"] != "add_to_journey"):
            raise ValidationError("Action non autorisée.")
        receipt = _owned_receipt(request, space=None, receipt_id=receipt_id)
        capture = _receipt_item(receipt, request.data["capture_id"])
        try:
            journey_id = UUID(str(request.data["journey_id"]))
        except (TypeError, ValueError, AttributeError):
            raise NotFound()
        # Scope, current state and file contract are checked again, not inferred
        # from the client-side inspection or its displayed choices.
        if capture.status == InboundCaptureStatus.ABSORBED:
            destination = capture.absorbed_artifact or capture.absorbed_note
            if destination.journey_id != journey_id or destination.journey.beneficiary_id != request.user.pk:
                raise ValidationError("Cet élément a déjà été ajouté à une autre démarche.")
        else:
            if not can_attach_capture(capture, space=None):
                raise ValidationError("Cet élément ne peut pas être ajouté à une démarche.")
            if not eligible_journeys(request.user).filter(pk=journey_id).exists():
                raise NotFound()
        try:
            result = absorb_capture_into_journey(
                actor=request.user, capture_id=capture.pk, journey_id=journey_id, active_only=True,
            )
        except DomainPermissionDenied as exc:
            raise NotFound() from exc
        except DomainValidationError as exc:
            raise ValidationError({"request": exc.messages}) from exc
        return self._response({
            "state": "completed",
            "action_confirmed": True,
            "capture_id": str(capture.pk),
            "journey_id": str(result.journey_id),
        }, observed_at=timezone.now())

    def get(self, request, receipt_id):
        self._guard_personal_scope(request)
        return _receipt(
            request, space=None, receipt_id=receipt_id,
            projection=self.projection_code,
        )


class SpaceMarkIntakeAPIView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request, slug):
        space = self._space(request, slug)
        if request.query_params.get("recent") == "1":
            return _recent_receipts(
                request, space=space, projection="space.mark.intake",
            )
        key = str(request.query_params.get("request_key") or "")
        if not key or len(key) > 64:
            raise ValidationError({"request_key": "Identifiant requis."})
        bundle = InboundCaptureBundle.objects.filter(
            created_by=request.user, space=space, request_key=key,
        ).first()
        if bundle is None:
            raise NotFound()
        return _receipt(
            request, space=space, receipt_id=bundle.pk,
            projection="space.mark.intake",
        )


    def get_throttles(self):
        checks = super().get_throttles()
        if self.request.method == "POST":
            checks.append(MarkIntakeThrottle())
        return checks

    def _space(self, request, slug):
        space = workspace_spaces(request.user).filter(slug=slug).first()
        if space is None:
            raise NotFound()
        if not has_direct_space_permission(request.user, space, PermissionCode.SPACE_MANAGE):
            raise PermissionDenied("Vous ne pouvez pas transmettre une demande pour cet Espace.")
        return space

    def post(self, request, slug):
        space = self._space(request, slug)
        return _receive(request, space=space, projection="space.mark.intake")


class SpaceMarkReceiptAPIView(SpaceMarkIntakeAPIView):
    parser_classes = [JSONParser, FormParser]

    def get(self, request, slug, receipt_id):
        space = self._space(request, slug)
        return _receipt(
            request, space=space, receipt_id=receipt_id,
            projection="space.mark.intake",
        )


    def post(self, request, slug, receipt_id):
        space = self._space(request, slug)
        if isinstance(request.data, Mapping) and request.data.get("action") == "add_to_journey":
            if set(request.data) != {"action", "capture_id", "journey_id"}:
                raise ValidationError("Action non autorisée.")
            receipt = _owned_receipt(request, space=space, receipt_id=receipt_id)
            capture = _receipt_item(receipt, request.data["capture_id"])
            try:
                journey_id = UUID(str(request.data["journey_id"]))
            except (TypeError, ValueError, AttributeError):
                raise NotFound()
            try:
                artifact = absorb_capture_into_space_beneficiary_journey(
                    actor=request.user, space=space, receipt_id=receipt.pk,
                    capture_id=capture.pk, journey_id=journey_id,
                )
            except DomainPermissionDenied as exc:
                raise NotFound() from exc
            except DomainValidationError as exc:
                raise ValidationError({"request": exc.messages}) from exc
            except (OSError, ValueError) as exc:
                raise ValidationError("La pièce n’est plus disponible.") from exc
            response = Response(projection_envelope(
                projection="space.mark.intake", scope="space", generated_at=timezone.now(),
                data={
                    "state": "completed", "action_confirmed": True,
                    "capture_id": str(capture.pk), "journey_id": str(artifact.journey_id),
                    "artifact_id": str(artifact.pk),
                },
            ))
            response["Cache-Control"] = "private, no-store"
            return response
        if (
            not isinstance(request.data, Mapping)
            or set(request.data) != {"action", "capture_id"}
            or request.data["action"] != "save_space_document"
        ):
            raise ValidationError("Action non autorisée.")
        receipt = _owned_receipt(request, space=space, receipt_id=receipt_id)
        capture = _receipt_item(receipt, request.data["capture_id"])
        try:
            document = absorb_capture_into_space_document(
                actor=request.user, space=space, receipt_id=receipt.pk, capture_id=capture.pk,
            )
        except DomainPermissionDenied as exc:
            raise NotFound() from exc
        except DomainValidationError as exc:
            raise ValidationError({"request": exc.messages}) from exc
        except (OSError, ValueError) as exc:
            raise ValidationError("La pièce n’est plus disponible.") from exc
        response = Response(projection_envelope(
            projection="space.mark.intake", scope="space", generated_at=timezone.now(),
            data={
                "state": "completed", "action_confirmed": True,
                "capture_id": str(capture.pk), "space_document_id": str(document.pk),
            },
        ))
        response["Cache-Control"] = "private, no-store"
        return response
