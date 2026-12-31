from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.projections import projection_envelope
from .models import AccessStatus
from .personal_access import personal_managed_accesses, personal_managed_access_item


class PersonalManagedAccessAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        state = request.query_params.get("state", "")
        if state and state not in AccessStatus.values:
            raise serializers.ValidationError({"state": "État inconnu."})
        try:
            offset = int(request.query_params.get("offset", 0))
            limit = int(request.query_params.get("limit", 20))
        except (ValueError, TypeError) as exc:
            raise serializers.ValidationError("Pagination invalide.") from exc
        if offset < 0 or not 1 <= limit <= 50:
            raise serializers.ValidationError("Pagination invalide.")
        queryset = personal_managed_accesses(request.user)
        if state:
            queryset = queryset.filter(status=state)
        total = queryset.count()
        items = [personal_managed_access_item(row) for row in queryset[offset:offset+limit]]
        response = Response(projection_envelope(
            projection="personal.managed_accesses",
            data={"items": items, "page": {"offset": offset, "limit": limit, "count": total,
                   "has_more": offset+len(items)<total}},
            generated_at=timezone.now(), scope="authorized",
        ))
        response["Cache-Control"] = "private, no-store"
        return response


@method_decorator(never_cache, name="dispatch")
class PersonalManagedAccessView(LoginRequiredMixin, TemplateView):
    login_url = "core:login"
    template_name = "access/personal_managed_accesses.html"

    def get_context_data(self, **kwargs):
        state = self.request.GET.get("state", "")
        if state and state not in AccessStatus.values:
            state = ""
        queryset = personal_managed_accesses(self.request.user)
        if state:
            queryset = queryset.filter(status=state)
        page = Paginator(queryset, 20).get_page(self.request.GET.get("page"))
        return super().get_context_data(
            items=[{**personal_managed_access_item(row),
                    "display_start_at": row.occurrence.start_at if row.occurrence_id else None,
                    "display_valid_from": row.valid_from, "display_valid_until": row.valid_until}
                   for row in page],
            page_obj=page, states=AccessStatus.choices, state=state, **kwargs,
        )
