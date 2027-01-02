from collections.abc import Mapping

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import View
from rest_framework import serializers
from rest_framework.exceptions import Throttled
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from activities.models import Activity, Occurrence
from core.web_throttling import allow_web_request, client_rate_identity, value_rate_identity
from .personal_access import personal_managed_access_item
from .personal_grant import (
    confirm_personal_grant,
    grant_candidate_rows,
    grant_occurrence_item,
    grant_occurrences,
    personal_grant_activities,
    prepare_personal_grant,
)


class GrantInput(serializers.Serializer):
    action = serializers.ChoiceField(choices=("prepare", "confirm"))
    handle = serializers.CharField(min_length=2, max_length=80, trim_whitespace=False)
    occurrence_id = serializers.UUIDField(allow_null=True, required=False, default=None)
    reason = serializers.CharField(max_length=240, required=False, allow_blank=True, default="")
    expected_version = serializers.CharField(max_length=64, required=False)
    confirmed = serializers.BooleanField(required=False)

    def to_internal_value(self, data):
        if not isinstance(data, Mapping) or set(data) - set(self.fields):
            raise serializers.ValidationError("Commande de délivrance inconnue.")
        return super().to_internal_value(data)

    def validate_reason(self, value):
        return value.replace("\r\n", "\n").replace("\r", "\n")

    def validate(self, attrs):
        if attrs["action"] == "confirm":
            if not attrs.get("confirmed") or not attrs.get("expected_version"):
                raise serializers.ValidationError("Confirmez la délivrance de cet accès.")
        elif "confirmed" in attrs or "expected_version" in attrs:
            raise serializers.ValidationError("Préparez d'abord la délivrance.")
        return attrs


def _allow_lookup(request):
    return allow_web_request(
        request, scope="access-personal-recipient", limit=30, window_seconds=60,
        identities=[value_rate_identity("profile", str(request.user.pk)), client_rate_identity(request)],
    )


def _options(request, activity):
    query = (request.GET.get("q") or "").strip()
    if len(query) > 80:
        raise ValidationError("Recherche trop longue.")
    if query and not _allow_lookup(request):
        raise Throttled(detail="Trop de recherches.")
    page = Paginator(grant_occurrences(activity), 20).get_page(request.GET.get("page"))
    return {
        "activity": {"id": str(activity.pk), "title": activity.title},
        "query": query,
        "candidates": grant_candidate_rows(actor=request.user, query=query) if query else [],
        "occurrences": [grant_occurrence_item(row) for row in page],
        "page": {"number": page.number, "count": page.paginator.count,
                 "pages": page.paginator.num_pages, "has_more": page.has_next()},
        "page_obj": page,
    }


def _execute(request, activity_id, values):
    kwargs = {
        "actor": request.user,
        "activity_id": activity_id,
        "handle": values["handle"],
        "occurrence_id": values["occurrence_id"],
        "reason": values["reason"],
    }
    if values["action"] == "prepare":
        return prepare_personal_grant(**kwargs)
    return confirm_personal_grant(**kwargs, expected_version=values["expected_version"])


class PersonalAccessGrantAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def get(self, request, activity_id):
        activity = get_object_or_404(personal_grant_activities(request.user), pk=activity_id)
        try:
            options = _options(request, activity)
        except ValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        options.pop("page_obj")
        return Response(options)

    def post(self, request, activity_id):
        get_object_or_404(personal_grant_activities(request.user), pk=activity_id)
        if not _allow_lookup(request):
            raise Throttled(detail="Trop de demandes.")
        command = GrantInput(data=request.data)
        command.is_valid(raise_exception=True)
        try:
            result = _execute(request, activity_id, command.validated_data)
        except (Activity.DoesNotExist, Occurrence.DoesNotExist) as exc:
            raise Http404 from exc
        except ValidationError as exc:
            return Response({"detail": "; ".join(exc.messages)}, status=409)
        if command.validated_data["action"] == "prepare":
            return Response({"preview": result})
        return Response({
            "access": personal_managed_access_item(result, actor=request.user),
            "recipient_identifier": result.beneficiary.username,
            "confirmed_by_owner": True,
        }, status=201)


@method_decorator(never_cache, name="dispatch")
class PersonalAccessGrantView(LoginRequiredMixin, View):
    login_url = "core:login"
    template_name = "access/personal_access_grant.html"

    def get(self, request, activity_id):
        activity = get_object_or_404(personal_grant_activities(request.user), pk=activity_id)
        try:
            options = _options(request, activity)
        except ValidationError as exc:
            return render(request, self.template_name, {"error": "; ".join(exc.messages)}, status=400)
        except Throttled:
            return render(request, self.template_name, {"error": "Trop de recherches."}, status=429)
        return render(request, self.template_name, options)

    def post(self, request, activity_id):
        get_object_or_404(personal_grant_activities(request.user), pk=activity_id)
        if not _allow_lookup(request):
            return render(request, self.template_name, {"error": "Trop de demandes."}, status=429)
        data = {key: request.POST[key] for key in GrantInput().fields if key in request.POST}
        if data.get("occurrence_id") == "":
            data["occurrence_id"] = None
        command = GrantInput(data=data)
        if not command.is_valid():
            return render(request, self.template_name, {
                "error": "Reprenez la sélection puis confirmez la délivrance.",
            }, status=400)
        try:
            result = _execute(request, activity_id, command.validated_data)
        except (Activity.DoesNotExist, Occurrence.DoesNotExist) as exc:
            raise Http404 from exc
        except ValidationError as exc:
            return render(request, self.template_name, {"error": "; ".join(exc.messages)}, status=409)
        if command.validated_data["action"] == "prepare":
            return render(request, self.template_name, {"preview": result})
        messages.success(request, "Accès accordé.")
        return redirect("activities:personal-managed-accesses")
