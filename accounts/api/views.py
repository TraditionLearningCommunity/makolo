from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework.exceptions import ValidationError as APIValidationError

from rest_framework import permissions, status, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from accounts.models import NotificationPreference
from accounts.social_providers import social_provider_statuses
from core.api.privacy import PrivateNoStoreMixin

from accounts.services import (
    change_password,
    delete_account,
    email_delivery_mode,
    request_password_reset,
    reset_password,
)

from .permissions import IsAdmin, IsSelfOrAdmin
from .selectors import get_users
from .serializers import (
    AccountDeleteSerializer,
    MakoloIdentifierChangeSerializer,
    MakoloIdentifierSerializer,
    MakoloTokenObtainPairSerializer,
    NotificationPreferenceSerializer,
    PasswordChangeSerializer,
    PasswordForgotSerializer,
    PasswordResetSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserDetailSerializer,
    UserListSerializer,
    UserUpdateSerializer,
)
from .throttles import (
    IdentifierAvailabilityThrottle,
    LoginThrottle,
    PasswordResetThrottle,
    RegistrationThrottle,
)

User = get_user_model()



class IdentifierAvailabilityAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [IdentifierAvailabilityThrottle]

    def get(self, request):
        serializer = MakoloIdentifierSerializer(
            data={"username": request.query_params.get("value", "")}
        )
        if not serializer.is_valid():
            return Response(
                {
                    "available": False,
                    "reason": "invalid",
                    "errors": serializer.errors.get("username", []),
                }
            )
        username = serializer.validated_data["username"]
        from sharing.models import PublicIdentifier
        return Response(
            {
                "available": not (
                    User.objects.filter(username__iexact=username).exists()
                    or PublicIdentifier.objects.filter(identifier__iexact=username).exists()
                ),
                "username": username,
            }
        )


class MakoloIdentifierAPIView(PrivateNoStoreMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request):
        serializer = MakoloIdentifierChangeSerializer(
            data={"username": request.data.get("username", "")},
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "message": "Identifiant Makolo mis à jour.",
                "user": UserDetailSerializer(user, context={"request": request}).data,
            }
        )


class SocialProviderStatusAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({"providers": social_provider_statuses(request._request)})


class RegisterAPIView(PrivateNoStoreMixin, APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [RegistrationThrottle]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "message": "Compte créé. Connectez-vous pour obtenir vos jetons d’authentification.",
                "user": UserDetailSerializer(user, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginAPIView(PrivateNoStoreMixin, TokenObtainPairView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [LoginThrottle]
    serializer_class = MakoloTokenObtainPairSerializer


class PrivateTokenRefreshAPIView(PrivateNoStoreMixin, TokenRefreshView):
    """Keep the canonical JWT refresh implementation; do not cache credentials."""


class LogoutAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        from notifications.api.serializers import PushLogoutReceiptSerializer
        from notifications.push import revoke_push_registration

        push_receipt = None
        if "push_registration" in request.data:
            serializer = PushLogoutReceiptSerializer(data=request.data["push_registration"])
            serializer.is_valid(raise_exception=True)
            push_receipt = serializer.validated_data
        refresh_token = request.data.get("refresh")
        if not refresh_token:
            from rest_framework.exceptions import ValidationError

            raise ValidationError({"refresh": "Le refresh token est obligatoire."})

        try:
            token = RefreshToken(refresh_token)
            if str(token.get("user_id")) != str(request.user.pk):
                raise TokenError("Token does not belong to the current user.")
            token.blacklist()
        except (TokenError, TypeError, ValueError) as exc:
            from rest_framework.exceptions import ValidationError

            raise ValidationError({"refresh": "Refresh token invalide."}) from exc

        result = {"message": "Déconnexion effectuée."}
        if push_receipt is not None:
            result["push_revoked"] = revoke_push_registration(
                user=request.user, **push_receipt,
            )
        return Response(result)


class MeAPIView(PrivateNoStoreMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserDetailSerializer(request.user, context={"request": request}).data)


class UserViewSet(PrivateNoStoreMixin, viewsets.ModelViewSet):
    queryset = get_users()
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "patch", "delete", "head", "options"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_serializer_class(self):
        if self.action == "list":
            return UserListSerializer
        if self.action in ["update", "partial_update"]:
            return UserUpdateSerializer
        return UserDetailSerializer

    def get_permissions(self):
        if self.action in ["list", "destroy"]:
            permission_classes = [IsAdmin]
        elif self.action in ["retrieve", "update", "partial_update"]:
            permission_classes = [IsSelfOrAdmin]
        else:
            permission_classes = [IsAdmin]
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        queryset = super().get_queryset()
        if not self.request.user.is_staff:
            return queryset.filter(pk=self.request.user.pk)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(email__icontains=search)
        return queryset


class UpdateProfileAPIView(PrivateNoStoreMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def patch(self, request):
        serializer = ProfileUpdateSerializer(
            request.user,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "message": "Profil mis à jour.",
                "user": UserDetailSerializer(request.user, context={"request": request}).data,
            }
        )


class PasswordForgotAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [PasswordResetThrottle]

    def post(self, request):
        serializer = PasswordForgotSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_password_reset(email=serializer.validated_data["email"])
        return Response(
            {
                "message": (
                    "Si un compte actif possède cette adresse vérifiée, "
                    "la demande de réinitialisation a été traitée."
                ),
                "email_delivery": email_delivery_mode(),
            }
        )


class PasswordResetAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [PasswordResetThrottle]

    def post(self, request):
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            reset_password(
                uid=serializer.validated_data["uid"],
                token=serializer.validated_data["token"],
                new_password=serializer.validated_data["new_password"],
            )
        except DjangoValidationError as exc:
            raise APIValidationError(getattr(exc, "message_dict", None) or exc.messages) from exc
        return Response({"message": "Mot de passe réinitialisé. Connectez-vous à nouveau."})


class PasswordChangeAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        change_password(
            user=request.user,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
        )
        return Response({"message": "Mot de passe modifié. Reconnectez-vous sur vos appareils."})


class NotificationPreferencesAPIView(PrivateNoStoreMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    def _preference(self, request):
        try:
            return request.user.notification_preferences
        except NotificationPreference.DoesNotExist:
            return NotificationPreference(user=request.user)

    def get(self, request):
        return Response(NotificationPreferenceSerializer(self._preference(request)).data)

    def patch(self, request):
        preference = self._preference(request)
        serializer = NotificationPreferenceSerializer(preference, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class AccountDeleteAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = AccountDeleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = delete_account(
            user=request.user,
            current_password=serializer.validated_data["password"],
        )
        return Response(result, status=status.HTTP_200_OK)
