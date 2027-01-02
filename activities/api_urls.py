from django.urls import path

from .api_views import ActivityDetailAPIView
from .personal_api import PersonalActivitiesAPIView, PersonalActivityDraftAPIView, PersonalActivityPublishAPIView
from .personal_occurrence_api import PersonalOccurrenceCollectionAPIView, PersonalOccurrenceDraftAPIView, PersonalOccurrenceCancelAPIView

app_name = "activities_api"

from journeys.personal_requests_api import PersonalReceivedRequestListAPIView, PersonalReceivedRequestAPIView

from access.personal_access_views import PersonalManagedAccessAPIView, PersonalAccessRevokeAPIView

from access.personal_grant_views import PersonalAccessGrantAPIView

from commerce.personal_offer_api import PersonalOfferAPIView

urlpatterns = [
    path("personal/<uuid:activity_id>/offers/", PersonalOfferAPIView.as_view(), name="personal-offers"),
    path("personal/<uuid:activity_id>/offers/<uuid:offer_id>/", PersonalOfferAPIView.as_view(), name="personal-offer-draft"),
    path("personal/<uuid:activity_id>/accesses/grant/", PersonalAccessGrantAPIView.as_view(), name="personal-access-grant"),
    path("personal/accesses/", PersonalManagedAccessAPIView.as_view(), name="personal-managed-accesses"),
    path("personal/accesses/<uuid:pk>/revoke/", PersonalAccessRevokeAPIView.as_view(), name="personal-access-revoke"),
    path("personal/requests/", PersonalReceivedRequestListAPIView.as_view(), name="personal-received-requests"),
    path("personal/requests/<uuid:pk>/", PersonalReceivedRequestAPIView.as_view(), name="personal-received-request"),
    path("personal/<uuid:activity_id>/occurrences/", PersonalOccurrenceCollectionAPIView.as_view(), name="personal-occurrences"),
    path("personal/<uuid:activity_id>/occurrences/<uuid:pk>/", PersonalOccurrenceDraftAPIView.as_view(), name="personal-occurrence-draft"),
    path("personal/<uuid:activity_id>/occurrences/<uuid:pk>/cancel/", PersonalOccurrenceCancelAPIView.as_view(), name="personal-occurrence-cancel"),
    path("personal/", PersonalActivitiesAPIView.as_view(), name="personal"),
    path("personal/<uuid:pk>/draft/", PersonalActivityDraftAPIView.as_view(), name="personal-draft"),
    path("personal/<uuid:pk>/publish/", PersonalActivityPublishAPIView.as_view(), name="personal-publish"),
    path("<uuid:pk>/", ActivityDetailAPIView.as_view(), name="detail"),
]
