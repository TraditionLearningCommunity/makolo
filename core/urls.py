from django.contrib.auth.views import LogoutView
from django.urls import path
from commerce.order_web_views import PersonalCommerceOrderWebDetailView

from .home_views import MatureParticipantHomeView
from .appuis_web import AppuisWebView
from .appuis_credits_web import AppuisCreditsWebView
from .transverse_search_web import PersonalSearchWebView
from .interoperability_views import PersonalConnectionsView
from .m8c_participant_views import ParticipantJourneyDetailView
from .occurrence_scanner_web import PersonalOccurrenceScannerView
from .occurrence_experience_web import (
    PersonalOccurrenceDayOfView,
    PersonalOccurrenceDepthView,
    PersonalOccurrenceLiveView,
)
from .mature_experience_views import MakoloMarkView, MatureParticipantMeView, MatureParticipantOngoingView, MatureParticipantConsiderationsView
from .participant_views import (
    ParticipantAccessDetailView,
    ParticipantAccessListView,
    ParticipantHistoryView,
    ParticipantInvitationAcceptView,
    ParticipantInvitationDeclineView,
    ParticipantJourneyListView,
)
from .views import DashboardView, PublicHomeView, RateLimitedLoginView
from .legal_views import PrivacyView, TermsView


app_name = "core"

urlpatterns = [
    path("privacy/", PrivacyView.as_view(), name="privacy"),
    path("terms/", TermsView.as_view(), name="terms"),
    path("login/", RateLimitedLoginView.as_view(), name="login"),
    path(
        "logout/",
        LogoutView.as_view(next_page="core:home"),
        name="logout",
    ),
    path("me/", MatureParticipantHomeView.as_view(), name="participant-home"),
    path("me/ongoing/", MatureParticipantOngoingView.as_view(), name="participant-ongoing"),
    path("me/moi/", MatureParticipantMeView.as_view(), name="participant-me"),
    path("me/moi/appuis/", AppuisWebView.as_view(), name="participant-appuis"),
    path("me/moi/appuis/utiliser/", AppuisCreditsWebView.as_view(), name="participant-appuis-use"),
    path("me/moi/choix/", MatureParticipantConsiderationsView.as_view(), name="participant-me-choices"),
    path("me/connections/", PersonalConnectionsView.as_view(), name="participant-connections"),
    path("mark/", MakoloMarkView.as_view(), name="makolo-mark"),
    path("me/journeys/", ParticipantJourneyListView.as_view(), name="participant-journeys"),
    path(
        "me/journeys/<uuid:pk>/",
        ParticipantJourneyDetailView.as_view(),
        name="participant-journey-detail",
    ),
    path(
        "me/journeys/<uuid:pk>/invitation/accept/",
        ParticipantInvitationAcceptView.as_view(),
        name="participant-invitation-accept",
    ),
    path(
        "me/journeys/<uuid:pk>/invitation/decline/",
        ParticipantInvitationDeclineView.as_view(),
        name="participant-invitation-decline",
    ),
    path(
        "me/occurrences/<uuid:pk>/day-of/",
        PersonalOccurrenceDayOfView.as_view(),
        name="participant-occurrence-day-of",
    ),
    path(
        "me/occurrences/<uuid:pk>/live/",
        PersonalOccurrenceLiveView.as_view(),
        name="participant-occurrence-live",
    ),
    path(
        "me/occurrences/<uuid:pk>/depth/<str:kind>/",
        PersonalOccurrenceDepthView.as_view(),
        name="participant-occurrence-depth",
    ),
    path(
        "me/occurrences/<uuid:pk>/scanner/",
        PersonalOccurrenceScannerView.as_view(),
        name="participant-occurrence-scanner",
    ),
    path("me/accesses/", ParticipantAccessListView.as_view(), name="participant-accesses"),
    path(
        "me/accesses/<uuid:pk>/",
        ParticipantAccessDetailView.as_view(),
        name="participant-access-detail",
    ),
    path("me/history/", ParticipantHistoryView.as_view(), name="participant-history"),
    path("me/orders/<uuid:pk>/", PersonalCommerceOrderWebDetailView.as_view(), name="participant-commerce-order-detail"),
    path("me/search/", PersonalSearchWebView.as_view(), name="participant-search"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("", PublicHomeView.as_view(), name="home"),
]
