from django.urls import path

from .views import ActivityCreateView, PersonalActivityListView, PersonalActivityDraftView


app_name = "activities"

from .personal_occurrence_web import PersonalOccurrenceCollectionView, PersonalOccurrenceFormView

from access.personal_access_views import PersonalManagedAccessView

urlpatterns = [
    path("personal/accesses/", PersonalManagedAccessView.as_view(), name="personal-managed-accesses"),
    path("personal/<uuid:activity_id>/occurrences/", PersonalOccurrenceCollectionView.as_view(), name="personal-occurrences"),
    path("personal/<uuid:activity_id>/occurrences/new/", PersonalOccurrenceFormView.as_view(), name="personal-occurrence-new"),
    path("personal/<uuid:activity_id>/occurrences/<uuid:pk>/", PersonalOccurrenceFormView.as_view(), name="personal-occurrence-draft"),
    path("personal/", PersonalActivityListView.as_view(), name="personal"),
    path("personal/<uuid:pk>/draft/", PersonalActivityDraftView.as_view(), name="personal-draft"),
    path("new/", ActivityCreateView.as_view(), name="create"),
]
