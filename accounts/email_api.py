from django.core.exceptions import ValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework import permissions, serializers
from rest_framework.exceptions import Throttled
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.privacy import PrivateNoStoreMixin
from core.web_throttling import allow_web_request, client_rate_identity, value_rate_identity
from .email_verification import EmailRateLimited, email_status, request_verification


class EmailRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False, max_length=4096, write_only=True)


@method_decorator(sensitive_post_parameters("password"), name="dispatch")
class EmailVerificationAPIView(PrivateNoStoreMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(email_status(request.user))

    def post(self, request):
        data = EmailRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        if not allow_web_request(
            request, scope="email-verification", limit=10, window_seconds=3600,
            identities=[client_rate_identity(request), value_rate_identity("email", data.validated_data["email"]), value_rate_identity("user", str(request.user.pk))],
        ):
            raise Throttled()
        try:
            result = request_verification(user=request.user, **data.validated_data)
        except EmailRateLimited as exc:
            raise Throttled(detail=exc.messages[0]) from exc
        except ValidationError as exc:
            raise serializers.ValidationError({"email": exc.messages}) from exc
        return Response(result)
