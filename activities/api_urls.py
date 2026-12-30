from django.urls import path

from .api_views import ActivityDetailAPIView
from .personal_api import PersonalActivitiesAPIView, PersonalActivityDraftAPIView

app_name = "activities_api"

urlpatterns = [
    path("personal/", PersonalActivitiesAPIView.as_view(), name="personal"),
    path("personal/<uuid:pk>/draft/", PersonalActivityDraftAPIView.as_view(), name="personal-draft"),
    path("<uuid:pk>/", ActivityDetailAPIView.as_view(), name="detail"),
]
