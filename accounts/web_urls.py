from django.urls import path

from topics.web_views import ProfileInterestSettingsView, ProfileOpenToSettingsView

from .activation_views import DismissProfileInterestPromptView, ProfileInterestQuickCaptureView
from .public_views import PublicProfileView
from core.legal_views import AccountDeletionInfoView
from .privacy_web import PrivacyRequestView
from .email_web import EmailSettingsView, EmailConfirmView
from .merge_web import AccountMergePreparationView
from .relation_review_web import AccountRelationReviewView
from .web_views import (
    AccountDeleteView, AccountHomeView, AccountPasswordChangeView, AccountProfileView, AccountRegistrationView,
    AccountSettingsView,
    AccountSwitcherView, AddAccountView, MakoloIdentifierSetupView, PasswordForgotView, PasswordResetConfirmView,
    RemoveRememberedAccountView, SwitchRememberedAccountView,
)

app_name = "account"

urlpatterns = [
    path("", AccountHomeView.as_view(), name="home"),
    path("settings/", AccountSettingsView.as_view(), name="settings"),
    path("register/", AccountRegistrationView.as_view(), name="register"),
    path("identifier/", MakoloIdentifierSetupView.as_view(), name="identifier-setup"),
    path("email/", EmailSettingsView.as_view(), name="email-settings"),
    path("email/confirm/", EmailConfirmView.as_view(), name="email-confirm"),
    path("profile/", AccountProfileView.as_view(), name="profile"),
    path("interests/", ProfileInterestSettingsView.as_view(), name="interests"),
    path("interests/quick-capture/", ProfileInterestQuickCaptureView.as_view(), name="interest-quick-capture"),
    path("interests/prompt/dismiss/", DismissProfileInterestPromptView.as_view(), name="interest-prompt-dismiss"),
    path("open-to/", ProfileOpenToSettingsView.as_view(), name="open-to"),
    path("people/<uuid:profile_id>/", PublicProfileView.as_view(), name="public-profile"),
    path("merge/preparation/", AccountMergePreparationView.as_view(), name="merge-preparation"),
    path("merge/relation-reviews/", AccountRelationReviewView.as_view(), name="relation-reviews"),
    path("merge/relation-reviews/<uuid:review_id>/", AccountRelationReviewView.as_view(), name="relation-review"),
    path("switch/", AccountSwitcherView.as_view(), name="switcher"),
    path("switch/add/", AddAccountView.as_view(), name="add-account"),
    path("switch/<uuid:user_id>/", SwitchRememberedAccountView.as_view(), name="switch-account"),
    path("switch/<uuid:user_id>/remove/", RemoveRememberedAccountView.as_view(), name="remove-account"),
    path("password/", AccountPasswordChangeView.as_view(), name="password-change"),
    path("password/forgot/", PasswordForgotView.as_view(), name="password-forgot"),
    path("password/reset/<str:uid>/<str:token>/", PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("privacy-request/", PrivacyRequestView.as_view(), name="privacy-request"),
    path("deletion/", AccountDeletionInfoView.as_view(), name="deletion-info"),
    path("delete/", AccountDeleteView.as_view(), name="delete"),
]
