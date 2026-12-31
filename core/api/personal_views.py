from django.core import signing
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from core.api.me_views import PersonalProjectionAPIView
from core.api.now_acquisition import NowTraversalChanged, now_title_query, now_category
from core.api.personal_projections import (
    build_personal_ongoing_projection,
    build_personal_now_projection,
    now_continuation_offset,
    ongoing_continuation_offset,
)


class PersonalNowAPIView(PersonalProjectionAPIView):
    projection_code = "personal.now"

    def get(self, request):
        self._guard_personal_scope(request)
        observed_at = timezone.now()
        try:
            title_query = now_title_query(request.query_params.get("q"))
            category = now_category(request.query_params.get("category"))
            offset = now_continuation_offset(
                request.query_params.get("continuation"),
                profile=request.user, title_query=title_query, category=category,
            )
        except (signing.BadSignature, KeyError, TypeError, ValueError) as exc:
            raise ValidationError(
                {"continuation": "Cette suite de résultats n'est plus disponible."}
            ) from exc
        try:
            data = build_personal_now_projection(
                request.user,
                observed_at=observed_at,
                continuation_offset=offset, title_query=title_query, category=category,
            )
        except NowTraversalChanged as exc:
            raise ValidationError(
                {"continuation": "Cette suite de résultats n'est plus disponible."}
            ) from exc
        return self._response(data, observed_at=observed_at)


class PersonalOngoingAPIView(PersonalProjectionAPIView):
    projection_code = "personal.ongoing"

    def get(self, request):
        self._guard_personal_scope(request)
        observed_at = timezone.now()
        try:
            offset = ongoing_continuation_offset(
                request.query_params.get("continuation"),
                profile=request.user,
            )
        except (signing.BadSignature, KeyError, TypeError, ValueError) as exc:
            raise ValidationError(
                {"continuation": "Ce token de continuation est invalide."}
            ) from exc
        data = build_personal_ongoing_projection(
            request.user,
            observed_at=observed_at,
            continuation_offset=offset,
        )
        return self._response(data, observed_at=observed_at)
