"""Native Google proof exchange. Accounts owns the canonical Web/mobile identity."""
import hashlib
import secrets
from datetime import timedelta
from types import SimpleNamespace

import jwt
from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount, SocialApp
from django.db import IntegrityError, transaction
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.debug import sensitive_post_parameters
from django.utils import timezone
from rest_framework import permissions, serializers
from rest_framework.exceptions import APIException, AuthenticationFailed, Throttled
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.google_identity import GoogleLinkRequired, link_existing_google, verified_google_email
from accounts.identifier_setup import suggested_identifier
from accounts.models import GoogleNativeChallenge, NotificationPreference, User, UserProfile
from accounts.social_adapter import _provisional_username
from core.api.privacy import PrivateNoStoreMixin
from core.web_throttling import allow_web_request, value_rate_identity
from .serializers import MakoloIdentifierChangeSerializer, UserDetailSerializer
from .throttles import LoginThrottle


GOOGLE_KEYS = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", timeout=5)


class GoogleUnavailable(APIException):
    status_code = 503
    default_code = "google_unavailable"
    default_detail = "Connexion Google momentanément indisponible."


def google_audience():
    apps = list(SocialApp.objects.filter(provider="google")[:2])
    if len(apps) != 1 or not apps[0].client_id or not apps[0].secret:
        return None
    return apps[0].client_id


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def issue_challenge(audience, user=None):
    nonce = secrets.token_urlsafe(32)
    GoogleNativeChallenge.objects.create(
        digest=digest(nonce), audience=audience, user=user,
        expires_at=timezone.now() + timedelta(minutes=15 if user else 5),
    )
    return nonce


def valid_challenge(value, *, pending=False, lock=False):
    qs = GoogleNativeChallenge.objects
    if lock:
        qs = qs.select_for_update()
    row = qs.filter(
        pk=digest(value), consumed=False, expires_at__gt=timezone.now(),
        user__isnull=not pending,
    ).first()
    if row is None or row.audience != google_audience():
        raise AuthenticationFailed("Cette demande de connexion a expiré. Reconnectez-vous avec Google.")
    return row


def verify_google_token(token, audience, nonce):
    try:
        key = GOOGLE_KEYS.get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token, key, algorithms=["RS256"], audience=audience,
            issuer=["accounts.google.com", "https://accounts.google.com"],
            options={"require": ["exp", "iat", "iss", "aud", "sub", "nonce"]},
        )
    except jwt.PyJWKClientConnectionError as exc:
        raise GoogleUnavailable() from exc
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise AuthenticationFailed("Connexion Google non valide.") from exc
    sub = claims.get("sub")
    if claims.get("nonce") != nonce or not isinstance(sub, str) or not 0 < len(sub) <= 255:
        raise AuthenticationFailed("Connexion Google non valide.")
    return claims


def resolve_google_user(claims, *, password=None):
    uid = claims["sub"]
    existing = link_existing_google(uid=uid, claims=claims, password=password)
    if existing:
        return User.objects.select_for_update().get(pk=existing.user_id)
    email = verified_google_email(claims)
    if email and EmailAddress.objects.filter(email__iexact=email).exists():
        raise serializers.ValidationError("Cette association Google ne peut pas être effectuée.")
    def name(key):
        value = claims.get(key)
        return value.strip()[:150] if isinstance(value, str) else ""
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                username=_provisional_username(), password=None,
                email=email or None, email_verified=bool(email),
                first_name=name("given_name"), last_name=name("family_name"),
                username_configured=False, username_changed_at=None,
            )
            SocialAccount.objects.create(
                user=user, provider="google", uid=uid,
                extra_data={"sub": uid},
            )
            if email:
                EmailAddress.objects.create(user=user, email=email, verified=True, primary=True)
            UserProfile.objects.get_or_create(user=user)
            NotificationPreference.objects.get_or_create(user=user)
            return user
    except IntegrityError:
        existing = SocialAccount.objects.filter(provider="google", uid=uid).first()
        if existing:
            return User.objects.select_for_update().get(pk=existing.user_id)
        raise serializers.ValidationError("Impossible de créer le compte. Réessayez.")


def session_response(user, request):
    if not user.is_active or not user.username_configured:
        raise AuthenticationFailed("Connexion Makolo non disponible.")
    refresh = RefreshToken.for_user(user)
    return Response({
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": UserDetailSerializer(user, context={"request": request}).data,
    })


class GoogleNativeView(PrivateNoStoreMixin, APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [LoginThrottle]

    def get_authenticate_header(self, request):
        # This public endpoint exchanges a Google proof rather than requiring
        # an existing Makolo JWT. DRF otherwise rewrites an invalid proof or
        # consumed challenge from AuthenticationFailed (401) to 403.
        return 'Google realm="Makolo"'


class GoogleChallengeView(GoogleNativeView):
    def get(self, request):
        return Response({"available": google_audience() is not None})

    def post(self, request):
        audience = google_audience()
        if not audience:
            raise GoogleUnavailable()
        GoogleNativeChallenge.objects.filter(expires_at__lte=timezone.now()).delete()
        return Response({"client_id": audience, "nonce": issue_challenge(audience)})


class ExchangeInput(serializers.Serializer):
    nonce = serializers.CharField(max_length=128)
    id_token = serializers.CharField(max_length=16384, trim_whitespace=False)
    password = serializers.CharField(required=False, allow_blank=False, max_length=4096, trim_whitespace=False, write_only=True)


@method_decorator(sensitive_post_parameters("password", "id_token", "nonce"), name="dispatch")
class GoogleExchangeView(GoogleNativeView):
    def post(self, request):
        data = ExchangeInput(data=request.data)
        data.is_valid(raise_exception=True)
        nonce = data.validated_data["nonce"]
        challenge = valid_challenge(nonce)
        claims = verify_google_token(data.validated_data["id_token"], challenge.audience, nonce)
        with transaction.atomic():
            challenge = valid_challenge(nonce, lock=True)
            password = data.validated_data.get("password")
            if password is not None and not allow_web_request(
                request, scope="google-link-password", limit=5, window_seconds=900,
                identities=[value_rate_identity("google-sub", claims["sub"]), value_rate_identity("email", verified_google_email(claims))],
            ):
                raise Throttled(detail="Trop de tentatives. Réessayez plus tard.")
            try:
                user = resolve_google_user(claims, password=password)
            except GoogleLinkRequired:
                return Response({"link_required": True})
            except DjangoValidationError as exc:
                raise serializers.ValidationError(getattr(exc, "message_dict", None) or exc.messages) from exc
            if not user.is_active:
                raise AuthenticationFailed("Connexion Makolo non disponible.")
            challenge.consumed = True
            challenge.save(update_fields=["consumed"])
            if user.username_configured:
                return session_response(user, request)
            return Response({
                "identifier_required": True,
                "setup_ticket": issue_challenge(challenge.audience, user=user),
                "suggested_username": suggested_identifier(user),
                "first_name": user.first_name,
            })


class CompleteInput(serializers.Serializer):
    setup_ticket = serializers.CharField(max_length=128)
    username = serializers.CharField(max_length=30)


class GoogleCompleteView(GoogleNativeView):
    def post(self, request):
        data = CompleteInput(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            challenge = valid_challenge(data.validated_data["setup_ticket"], pending=True, lock=True)
            user = User.objects.select_for_update().get(pk=challenge.user_id)
            if not user.is_active:
                raise AuthenticationFailed("Connexion Makolo non disponible.")
            if not user.username_configured:
                serializer = MakoloIdentifierChangeSerializer(
                    data={"username": data.validated_data["username"]},
                    context={"request": SimpleNamespace(user=user)},
                )
                serializer.is_valid(raise_exception=True)
                user = serializer.save()
            challenge.consumed = True
            challenge.save(update_fields=["consumed"])
            return session_response(user, request)
