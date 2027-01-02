from collections.abc import Mapping

from django.core.exceptions import ValidationError as DomainValidationError
from django.urls import reverse
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .offer_authoring import OfferOwnerForm, offer_options, offer_payload
from .personal_offer_authoring import personal_offer_scope, personal_offer_rows, write_personal_offer


def _row(offer):
    return {
        **offer_payload(offer),
        "links": {"draft": reverse("activities_api:personal-offer-draft",
                                   kwargs={"activity_id": offer.activity_id, "offer_id": offer.pk})},
    }


class PersonalOfferAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def _scope(self, request, activity_id, offer_id):
        return personal_offer_scope(actor=request.user, activity_id=activity_id, offer_id=offer_id)

    def _response(self, data, status=200):
        response = Response(data, status=status)
        response["Cache-Control"] = "private, no-store"
        return response

    def get(self, request, activity_id, offer_id=None):
        activity, offer = self._scope(request, activity_id, offer_id)
        data = {"activity": {"id": str(activity.pk), "title": activity.title},
                "options": offer_options(draft_only=True)}
        if offer:
            data["offer"] = _row(offer)
        else:
            try:
                offset = int(request.query_params.get("offset", 0))
                limit = int(request.query_params.get("limit", 20))
            except (ValueError, TypeError) as exc:
                raise ValidationError("Pagination invalide.") from exc
            if offset < 0 or not 1 <= limit <= 50:
                raise ValidationError("Pagination invalide.")
            rows = personal_offer_rows(activity)
            count = rows.count()
            data.update(items=[_row(row) for row in rows[offset:offset + limit]],
                        page={"count": count, "offset": offset, "limit": limit,
                              "has_more": offset + limit < count})
        return self._response(data)

    def post(self, request, activity_id, offer_id=None):
        activity, _ = self._scope(request, activity_id, offer_id)
        if not isinstance(request.data, Mapping) or set(request.data) - set(OfferOwnerForm.base_fields):
            raise ValidationError({"body": "Champs d'offre attendus, contexte fixé par le serveur."})
        form = OfferOwnerForm(request.data, draft_only=True)
        if not form.is_valid():
            raise ValidationError(form.errors.get_json_data())
        try:
            saved = write_personal_offer(
                actor=request.user, activity_id=activity.pk, offer_id=offer_id, cleaned=form.cleaned_data,
            )
        except DomainValidationError as exc:
            raise ValidationError({"offer": exc.message_dict if hasattr(exc, "message_dict") else exc.messages}) from exc
        return self._response({"offer": _row(saved), "options": offer_options(draft_only=True)},
                              status=200 if offer_id else 201)
