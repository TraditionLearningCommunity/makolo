from django.urls import path

from .views import ActivityCreateView, PersonalActivityListView, PersonalActivityDraftView, PersonalActivityPublishView


app_name = "activities"

from .personal_occurrence_web import PersonalOccurrenceCollectionView, PersonalOccurrenceFormView

from access.personal_access_views import PersonalManagedAccessView, PersonalAccessRevokeView

from access.personal_grant_views import PersonalAccessGrantView

from commerce.personal_offer_web import PersonalOfferListView, PersonalOfferFormView

urlpatterns = [
    path("personal/<uuid:activity_id>/offers/", PersonalOfferListView.as_view(), name="personal-offers"),
    path("personal/<uuid:activity_id>/offers/new/", PersonalOfferFormView.as_view(), name="personal-offer-new"),
    path("personal/<uuid:activity_id>/offers/<uuid:offer_id>/", PersonalOfferFormView.as_view(), name="personal-offer-draft"),
    path("personal/<uuid:activity_id>/accesses/grant/", PersonalAccessGrantView.as_view(), name="personal-access-grant"),
    path("personal/accesses/", PersonalManagedAccessView.as_view(), name="personal-managed-accesses"),
    path("personal/accesses/<uuid:pk>/revoke/", PersonalAccessRevokeView.as_view(), name="personal-access-revoke"),
    path("personal/<uuid:activity_id>/occurrences/", PersonalOccurrenceCollectionView.as_view(), name="personal-occurrences"),
    path("personal/<uuid:activity_id>/occurrences/new/", PersonalOccurrenceFormView.as_view(), name="personal-occurrence-new"),
    path("personal/<uuid:activity_id>/occurrences/<uuid:pk>/", PersonalOccurrenceFormView.as_view(), name="personal-occurrence-draft"),
    path("personal/", PersonalActivityListView.as_view(), name="personal"),
    path("personal/<uuid:pk>/draft/", PersonalActivityDraftView.as_view(), name="personal-draft"),
    path("personal/<uuid:pk>/publish/", PersonalActivityPublishView.as_view(), name="personal-publish"),
    path("new/", ActivityCreateView.as_view(), name="create"),
]
