"""Participant-scoped status and withdrawal of preparation; no execution API."""
from django.core.exceptions import PermissionDenied, ValidationError
from rest_framework import permissions, serializers
from rest_framework.exceptions import Throttled
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.privacy import PrivateNoStoreMixin
from core.web_throttling import allow_web_request, client_rate_identity, value_rate_identity

from .merge_consents import withdraw_merge_request
from .merge_preparation import open_merge_requests, participant_preparation_status


class AccountMergeParticipantAPIView(PrivateNoStoreMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        expected = request.headers.get("X-Makolo-Profile")
        if expected and expected != str(request.user.pk):
            raise PermissionDenied("Le profil actif a changé.")


class AccountMergePreparationAPIView(AccountMergeParticipantAPIView):

    def get(self, request):
        return Response({
            "preparations": [
                participant_preparation_status(request.user, row)
                for row in open_merge_requests(request.user)
            ],
            "execution_available": False,
        })


class WithdrawMergePreparationAPIView(AccountMergeParticipantAPIView):

    def post(self, request, request_id):
        if not allow_web_request(
            request, scope="account-merge-withdraw", limit=10, window_seconds=3600,
            identities=[client_rate_identity(request), value_rate_identity("user", str(request.user.pk))],
        ):
            raise Throttled()
        try:
            row = withdraw_merge_request(actor=request.user, request_id=request_id)
        except ValidationError as exc:
            raise serializers.ValidationError({"detail": exc.messages}) from exc
        return Response(participant_preparation_status(request.user, row))
