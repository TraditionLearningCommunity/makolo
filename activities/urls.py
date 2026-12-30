from django.urls import path

from .views import ActivityCreateView, PersonalActivityListView, PersonalActivityDraftView


app_name = "activities"

urlpatterns = [
    path("personal/", PersonalActivityListView.as_view(), name="personal"),
    path("personal/<uuid:pk>/draft/", PersonalActivityDraftView.as_view(), name="personal-draft"),
    path("new/", ActivityCreateView.as_view(), name="create"),
]
