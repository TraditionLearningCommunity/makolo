"""Explicit personal Conversation starts, with the same owner as Web."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404
from rest_framework import permissions, views
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response

from core.api.privacy import PrivateNoStoreMixin
from .contact_models import ContactRequest, ContactRequestStatus
from .contact_start import prepare_contact_start, execute_contact_start, decide_contact_start
from .profile_scope import ConversationProfileScopeMixin


class _PersonalContactAPIView(ConversationProfileScopeMixin, PrivateNoStoreMixin, views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        expected = (request.headers.get("X-Makolo-Profile") if request.method == "GET"
                    else request.data.get("viewer_profile_id"))
        if expected != str(request.user.pk):
            raise PermissionDenied("Le Profile actif doit être confirmé.")

    def result(self, request, payload, status=200):
        return Response({"viewer_profile_id": str(request.user.pk), **payload}, status=status)


class ConversationContactStartAPIView(_PersonalContactAPIView):
    def get(self, request):
        q = request.query_params.get("q", "")
        identifier = request.query_params.get("recipient", "")
        if request.query_params.get("context") != "profile" or len(q) > 80 or len(identifier) > 80:
            raise DRFValidationError("Recherche personnelle invalide.")
        return self.result(request, prepare_contact_start(
            actor=request.user, query=q, identifier=identifier,
        ))

    def post(self, request):
        if request.data.get("context") != "profile":
            raise DRFValidationError("Ce contact concerne le Profile personnel.")
        try:
            result = execute_contact_start(
                actor=request.user, identifier=request.data.get("recipient"),
                action=request.data.get("action"), intent=request.data.get("intent", ""),
                message=request.data.get("message", ""), reference=request.data.get("client_reference", ""),
            )
        except (ValidationError, PermissionDenied):
            raise DRFValidationError("Le contact n’a pas été confirmé.")
        return self.result(request, result)


class ConversationContactRespondAPIView(_PersonalContactAPIView):
    def post(self, request, contact_pk):
        if request.data.get("context") != "profile":
            raise DRFValidationError("Ce contact concerne le Profile personnel.")
        contact = get_object_or_404(ContactRequest, pk=contact_pk, recipient=request.user)
        decision = request.data.get("decision")
        if decision not in ("accept", "decline"):
            raise DRFValidationError("Choisissez Accepter ou Refuser.")
        try:
            result = decide_contact_start(actor=request.user, contact=contact, decision=decision)
        except (ValidationError, PermissionDenied):
            raise DRFValidationError("Ce contact n’est plus disponible.")
        expected = ContactRequestStatus.ACCEPTED if decision == "accept" else ContactRequestStatus.DECLINED
        if result["status"] != expected:
            return self.result(request, {"errors": ["Cette demande a changé."]}, status=409)
        return self.result(request, result)
