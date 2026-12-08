from django.http import FileResponse

from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .space_pilot_projection import build_space_pilot_projection
from .space_relationships_projection import build_space_relationships_projection
from .space_us_projection import build_space_us_projection
from .space_us_authority import build_space_us_authority
from authorization.constants import PermissionCode
from authorization.services import can
from presentations.asset_models import PresentationAsset

from .space_us_resources_projection import build_space_us_resources_projection
from .workspace_projection import workspace_spaces


class _SpaceProjectionAPIView(APIView):
    permission_classes = [IsAuthenticated]
    builder = None

    def get(self, request, slug):
        space = workspace_spaces(request.user).filter(slug=slug).first()
        if space is None:
            raise NotFound()
        payload = self.builder(profile=request.user, space=space)
        if payload is None:
            raise NotFound()
        response = Response(payload)
        response["Cache-Control"] = "private, no-store"
        return response


class SpaceUsAPIView(_SpaceProjectionAPIView):
    builder = staticmethod(build_space_us_projection)


class SpaceUsAuthorityAPIView(_SpaceProjectionAPIView):
    builder = staticmethod(build_space_us_authority)


class SpaceUsResourcesAPIView(_SpaceProjectionAPIView):
    """Private, page-bounded Resource owner composition for a Space."""

    def get(self, request, slug):
        space = workspace_spaces(request.user).filter(slug=slug).first()
        if space is None:
            raise NotFound()
        kind = request.query_params.get("kind") or "document"
        try:
            offset = int(request.query_params.get("offset", "0"))
            payload = build_space_us_resources_projection(
                profile=request.user, space=space, kind=kind, offset=offset,
            )
        except (ValueError, TypeError) as exc:
            raise ValidationError({"resources": "Filtres de ressources invalides."}) from exc
        if payload is None:
            raise NotFound()
        response = Response(payload)
        response["Cache-Control"] = "private, no-store"
        return response


class SpaceUsResourceAssetFileAPIView(APIView):
    """Private owner-gated preview for a Space PresentationAsset."""

    permission_classes = [IsAuthenticated]

    def get(self, request, slug, asset_id):
        space = workspace_spaces(request.user).filter(slug=slug).first()
        if space is None or not can(
            request.user, PermissionCode.SPACE_MANAGE, space=space
        ):
            raise NotFound()
        asset = PresentationAsset.objects.filter(
            pk=asset_id,
            owner_space=space,
            mime_type__in=("image/jpeg", "image/png"),
        ).first()
        if asset is None:
            raise NotFound()
        stored = asset.private_file if asset.private_file else asset.file
        if not stored:
            raise NotFound()
        try:
            if not stored.storage.exists(stored.name):
                raise NotFound()
            stream = stored.open("rb")
        except (OSError, ValueError):
            raise NotFound() from None
        response = FileResponse(stream, content_type=asset.mime_type)
        response["Content-Disposition"] = "inline"
        response["Cache-Control"] = "private, no-store, max-age=0"
        response["X-Content-Type-Options"] = "nosniff"
        response["Cross-Origin-Resource-Policy"] = "same-site"
        return response


class SpaceRelationshipsAPIView(_SpaceProjectionAPIView):
    builder = staticmethod(build_space_relationships_projection)

    def get(self, request, slug):
        space = workspace_spaces(request.user).filter(slug=slug).first()
        if space is None:
            raise NotFound()
        payload = self.builder(
            profile=request.user,
            space=space,
            query=request.query_params.get('q', '')[:120],
            relation_kind=request.query_params.get('kind', '')[:40],
            relation_id=request.query_params.get('id', '')[:80],
        )
        if payload is None:
            raise NotFound()
        response = Response(payload)
        response['Cache-Control'] = 'private, no-store'
        return response


class SpacePilotAPIView(_SpaceProjectionAPIView):
    builder = staticmethod(build_space_pilot_projection)
