from django.urls import path

from . import views
from .personal_requests_web import PersonalReceivedRequestListView, PersonalReceivedRequestView


app_name = "journeys"

urlpatterns = [
    path("personal/requests/", PersonalReceivedRequestListView.as_view(), name="personal-requests"),
    path("personal/requests/<uuid:pk>/", PersonalReceivedRequestView.as_view(), name="personal-request-detail"),
    path("artifacts/<uuid:artifact_id>/download/", views.download_artifact, name="artifact-download"),
]
