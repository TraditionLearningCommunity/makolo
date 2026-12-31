from collections.abc import Mapping

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView, View
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.projections import projection_envelope
from .models import Access, AccessStatus
from .personal_access import (
    personal_access_manage_ids,
    personal_managed_accesses,
    personal_managed_access_item,
    revoke_personal_managed_access,
)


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
        manage_ids = personal_access_manage_ids(request.user)
        now = timezone.now()
        holder_labels = {}
        items = [personal_managed_access_item(
                    row, actor=request.user, manage_ids=manage_ids, at=now, holder_labels=holder_labels,
                 ) for row in queryset[offset:offset+limit]]
        response = Response(projection_envelope(
            projection="personal.managed_accesses",
            data={"items": items, "page": {"offset": offset, "limit": limit, "count": total,
                   "has_more": offset+len(items)<total}},
            generated_at=timezone.now(), scope="authorized",
        ))
        response["Cache-Control"] = "private, no-store"
        return response


def _personal_access_web_item(access, *, actor, manage_ids, at=None, holder_labels=None):
    item = personal_managed_access_item(access, actor=actor, manage_ids=manage_ids, at=at, holder_labels=holder_labels)
    occurrence = access.occurrence if access.occurrence_id else None
    return {
        **item,
        "display_occurrence_label": occurrence.label if occurrence else "",
        "display_occurrence_date": occurrence.start_date if occurrence else None,
        "display_occurrence_time": occurrence.start_time if occurrence else None,
        "display_occurrence_timezone": occurrence.timezone if occurrence else "",
        "display_valid_from": access.valid_from,
        "display_valid_until": access.valid_until,
    }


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
        manage_ids = personal_access_manage_ids(self.request.user)
        now = timezone.now()
        holder_labels = {}
        return super().get_context_data(
            items=[_personal_access_web_item(
                      row, actor=self.request.user, manage_ids=manage_ids,
                      at=now, holder_labels=holder_labels,
                   ) for row in page],
            page_obj=page, states=AccessStatus.choices, state=state, **kwargs,
        )


class PersonalAccessRevokeInput(serializers.Serializer):
    expected_version = serializers.CharField(max_length=64, trim_whitespace=False)
    confirmed = serializers.BooleanField()

    def to_internal_value(self, data):
        if not isinstance(data, Mapping) or set(data) != set(self.fields):
            raise serializers.ValidationError({"detail": "Confirmez la révocation de cet accès."})
        return super().to_internal_value(data)

    def validate_confirmed(self, value):
        if not value:
            raise serializers.ValidationError("La révocation doit être confirmée.")
        return value


class PersonalAccessRevokeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def post(self, request, pk):
        command = PersonalAccessRevokeInput(data=request.data)
        command.is_valid(raise_exception=True)
        try:
            access = revoke_personal_managed_access(
                actor=request.user, access_id=pk,
                expected_version=command.validated_data["expected_version"],
            )
        except Access.DoesNotExist as exc:
            raise Http404 from exc
        except ValidationError as exc:
            return Response({"detail": "; ".join(exc.messages)}, status=409)
        return Response({**personal_managed_access_item(access, actor=request.user), "confirmed_by_owner": True})


@method_decorator(never_cache, name="dispatch")
class PersonalAccessRevokeView(LoginRequiredMixin, View):
    login_url = "core:login"
    template_name = "access/personal_access_revoke.html"

    def get(self, request, pk):
        access = get_object_or_404(personal_managed_accesses(request.user), pk=pk)
        manage_ids = personal_access_manage_ids(request.user)
        if access.activity_id not in manage_ids:
            raise PermissionDenied("Révocation non autorisée.")
        item = _personal_access_web_item(access, actor=request.user, manage_ids=manage_ids)
        if "revocation" not in item:
            return render(request, self.template_name, {
                "error": "Cet accès ne peut plus être révoqué. Consultez son état actuel.",
            }, status=409)
        return render(request, self.template_name, {"item": item})

    def post(self, request, pk):
        command = PersonalAccessRevokeInput(data={
            "confirmed": request.POST.get("confirmed", False),
            "expected_version": request.POST.get("expected_version", ""),
        })
        if not command.is_valid():
            return render(request, self.template_name, {
                "error": "Confirmez la révocation depuis la fiche de cet accès.",
            }, status=400)
        try:
            revoke_personal_managed_access(
                actor=request.user, access_id=pk,
                expected_version=command.validated_data["expected_version"],
            )
        except Access.DoesNotExist as exc:
            raise Http404 from exc
        except ValidationError as exc:
            return render(request, self.template_name, {
                "error": "; ".join(exc.messages),
            }, status=409)
        messages.success(request, "Accès révoqué.")
        return redirect("activities:personal-managed-accesses")
