from django.urls import path

from .api_views import PersonalServiceIntakeAPIView, ServiceStartAPIView


app_name = "services-api"

urlpatterns = [
    path("<uuid:pk>/start/", ServiceStartAPIView.as_view(), name="start"),
    path("journeys/<uuid:pk>/intake/", PersonalServiceIntakeAPIView.as_view(), name="personal-intake"),
]
