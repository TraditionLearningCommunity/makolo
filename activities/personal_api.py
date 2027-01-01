from collections.abc import Mapping

from django.core.exceptions import PermissionDenied, ValidationError as DomainValidationError
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.projections import projection_envelope
from commerce.personal_offer_authoring import personal_offer_activity_ids
from services.personal_provider import has_personal_service_operator_scope
from .models import ActivityStatus, ActivityVisibility
from .personal_creation import PersonalCreationConflict, create_referenced_personal_draft
from .personal_projection import personal_activity_item, personal_activity_manage_ids
from .personal_occurrence import can_prepare_personal_occurrences
from .personal_publication import (
    StalePersonalActivityDraft, can_manage_personal_generic_activity,
    publish_personal_activity_draft,
)
from scanner.personal_contexts import personal_scanner_occurrences
from journeys.personal_requests import personal_received_requests
from access.personal_access import personal_managed_accesses
from access.personal_grant import personal_grant_scope_ids
from .selectors import personal_operating_activities
from .services import create_activity, update_personal_activity_draft


class PersonalActivityInput(serializers.Serializer):
    title = serializers.CharField(max_length=220)
    short_description = serializers.CharField(max_length=320, required=False, allow_blank=True, default="")
    description = serializers.CharField(required=False, allow_blank=True, default="")
    visibility = serializers.ChoiceField(choices=ActivityVisibility.choices, default=ActivityVisibility.PRIVATE)

    def to_internal_value(self, data):
        if isinstance(data, Mapping) and set(data) - set(self.fields):
            raise serializers.ValidationError({"non_field_errors": ["Le propriétaire et l'état sont déterminés par le serveur."]})
        return super().to_internal_value(data)


class PersonalActivityCreateInput(PersonalActivityInput):
    creation_id = serializers.UUIDField(required=False)


class PersonalActivitiesAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        query = (request.query_params.get("q") or "").strip()[:120]
        state = request.query_params.get("state") or ""
        if state and state not in ActivityStatus.values:
            raise serializers.ValidationError({"state": "État inconnu."})
        try:
            offset = int(request.query_params.get("offset", 0))
            limit = int(request.query_params.get("limit", 20))
        except (ValueError, TypeError) as exc:
            raise serializers.ValidationError("Pagination invalide.") from exc
        if offset < 0 or not 1 <= limit <= 50:
            raise serializers.ValidationError("Pagination invalide.")
        queryset = personal_operating_activities(request.user, query=query, state=state)
        manage_ids = personal_activity_manage_ids(request.user)
        total = queryset.count()
        rows = list(queryset[offset:offset+limit])
        offer_ids = personal_offer_activity_ids(request.user, rows)
        grant_ids = personal_grant_scope_ids(request.user)
        data = {
            "items": [personal_activity_item(row, profile=request.user, manage_ids=manage_ids, offer_ids=offer_ids, grant_ids=grant_ids) for row in rows],
            "page": {"count": total, "offset": offset, "limit": limit, "has_more": offset+len(rows)<total},
            "links": {"self": reverse("activities_api:personal")},
        }
        if has_personal_service_operator_scope(request.user):
            data["links"]["web_service_cases"] = reverse("services:operator-dashboard") + "?context=personal"
        if personal_scanner_occurrences(request.user).exists():
            data["links"]["scanner_occurrences"] = reverse("personal-scanner-occurrences")
        if personal_received_requests(request.user).exists():
            data["links"]["received_requests"] = reverse("activities_api:personal-received-requests")
        if personal_managed_accesses(request.user).exists():
            data["links"]["managed_accesses"] = reverse("activities_api:personal-managed-accesses")
        response = Response(projection_envelope(projection="activity.personal", data=data, generated_at=timezone.now(), scope="authorized"))
        response["Cache-Control"] = "private, no-store"
        return response

    def post(self, request):
        command = PersonalActivityCreateInput(data=request.data)
        command.is_valid(raise_exception=True)
        fields = dict(command.validated_data)
        creation_id = fields.pop("creation_id", None)
        try:
            if creation_id is None:
                activity = create_activity(
                    created_by=request.user, owner_profile=request.user,
                    status=ActivityStatus.DRAFT, **fields,
                )
                created = True
            else:
                activity, created = create_referenced_personal_draft(
                    actor=request.user, creation_id=creation_id, **fields,
                )
        except PersonalCreationConflict as exc:
            response = Response({"detail": exc.messages}, status=409)
            response["Cache-Control"] = "private, no-store"
            return response
        except DomainValidationError as exc:
            raise serializers.ValidationError({"detail": exc.messages}) from exc
        response = Response(
            personal_activity_item(activity, profile=request.user, manage_ids=personal_activity_manage_ids(request.user)),
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
        response["Cache-Control"] = "private, no-store"
        return response


class PersonalActivityDraftAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        activity = get_object_or_404(personal_operating_activities(request.user), pk=pk, status=ActivityStatus.DRAFT)
        manage_ids = personal_activity_manage_ids(request.user)
        if activity.pk not in manage_ids:
            raise PermissionDenied("Modification non autorisée.")
        return _personal_draft_response(activity, request.user, manage_ids)

    def patch(self, request, pk):
        command = PersonalActivityInput(data=request.data, partial=True)
        command.is_valid(raise_exception=True)
        try:
            activity = update_personal_activity_draft(actor=request.user, activity_id=pk, **command.validated_data)
        except DomainValidationError as exc:
            raise serializers.ValidationError({"detail": exc.messages}) from exc
        return _personal_draft_response(
            activity, request.user, personal_activity_manage_ids(request.user),
        )


def _personal_draft_response(activity, profile, manage_ids):
    item = personal_activity_item(activity, profile=profile, manage_ids=manage_ids)
    item["revision"] = activity.updated_at.isoformat()
    if can_prepare_personal_occurrences(profile, activity):
        item["links"]["occurrences"] = reverse(
            "activities_api:personal-occurrences", kwargs={"activity_id": activity.pk},
        )
    if can_manage_personal_generic_activity(profile, activity) and activity.status == ActivityStatus.DRAFT:
        item["links"]["publish"] = reverse(
            "activities_api:personal-publish", kwargs={"pk": activity.pk},
        )
        item["capabilities"].append("publish_draft")
    else:
        item["links"]["publish"] = None
    response = Response(item)
    response["Cache-Control"] = "private, no-store"
    return response


class PersonalActivityPublishAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        data = request.data
        if (
            not isinstance(data, Mapping)
            or set(data) != {"revision", "confirm"}
            or not isinstance(data.get("revision"), str)
            or data.get("confirm") is not True
        ):
            raise serializers.ValidationError("Confirmez explicitement la publication du brouillon enregistré.")
        try:
            activity = publish_personal_activity_draft(
                actor=request.user, activity_id=pk, revision=data["revision"],
            )
        except StalePersonalActivityDraft as exc:
            response = Response({"detail": exc.messages}, status=409)
            response["Cache-Control"] = "private, no-store"
            return response
        except DomainValidationError as exc:
            raise serializers.ValidationError({"detail": exc.messages}) from exc
        return _personal_draft_response(
            activity, request.user, personal_activity_manage_ids(request.user),
        )
