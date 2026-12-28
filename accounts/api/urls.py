from django.urls import include, path

from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .public_profile_views import PublicProfileAPIView
from accounts.email_api import EmailVerificationAPIView
from accounts.merge_api import AccountMergePreparationAPIView, WithdrawMergePreparationAPIView
from .google_native import GoogleChallengeView, GoogleExchangeView, GoogleCompleteView
from .views import (
    AccountDeleteAPIView,
    IdentifierAvailabilityAPIView,
    LoginAPIView,
    LogoutAPIView,
    MakoloIdentifierAPIView,
    MeAPIView,
    NotificationPreferencesAPIView,
    PasswordChangeAPIView,
    PasswordForgotAPIView,
    PasswordResetAPIView,
    RegisterAPIView,
    SocialProviderStatusAPIView,
    UpdateProfileAPIView,
    UserViewSet,
)


router = DefaultRouter()
router.register(r"users", UserViewSet, basename="users")

urlpatterns = [
    path("public-profiles/<uuid:profile_id>/", PublicProfileAPIView.as_view(), name="public-profile"),
    path("auth/register/", RegisterAPIView.as_view(), name="register"),
    path(
        "auth/identifier/availability/",
        IdentifierAvailabilityAPIView.as_view(),
        name="identifier-availability",
    ),
    path(
        "auth/identifier/",
        MakoloIdentifierAPIView.as_view(),
        name="identifier",
    ),
    path(
        "auth/providers/",
        SocialProviderStatusAPIView.as_view(),
        name="social-provider-status",
    ),
    path("auth/google/challenge/", GoogleChallengeView.as_view(), name="google-challenge"),
    path("auth/google/exchange/", GoogleExchangeView.as_view(), name="google-exchange"),
    path("auth/google/complete/", GoogleCompleteView.as_view(), name="google-complete"),
    path("auth/login/", LoginAPIView.as_view(), name="login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/logout/", LogoutAPIView.as_view(), name="logout"),
    path("auth/password/forgot/", PasswordForgotAPIView.as_view(), name="password-forgot"),
    path("auth/password/reset/", PasswordResetAPIView.as_view(), name="password-reset"),
    path("auth/password/change/", PasswordChangeAPIView.as_view(), name="password-change"),
    path("auth/email/", EmailVerificationAPIView.as_view(), name="email-verification"),
    path("auth/me/", MeAPIView.as_view(), name="me"),
    path("auth/profile/update/", UpdateProfileAPIView.as_view(), name="profile-update"),
    path(
        "notification-preferences/",
        NotificationPreferencesAPIView.as_view(),
        name="notification-preferences",
    ),
    path("account/merge/preparation/", AccountMergePreparationAPIView.as_view(), name="merge-preparation"),
    path("account/merge/preparation/<uuid:request_id>/withdraw/", WithdrawMergePreparationAPIView.as_view(), name="merge-preparation-withdraw"),
    path("account/delete/", AccountDeleteAPIView.as_view(), name="account-delete"),
    path("", include(router.urls)),
]
