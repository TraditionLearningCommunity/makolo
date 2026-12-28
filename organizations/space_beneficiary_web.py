"""Beneficiary Space Journey depth, distinct from the provider console."""
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from core.api.detail_projections import _service_request, _service_result, serialize_readiness
from journeys.collaboration_services import artifacts_for_actor
from journeys.models import Journey, WorkflowKind
from readiness import resolve_journey_readiness
from services.space_beneficiary import can_read_space_service, can_read_space_service_journey

from .space_web_views import SpaceWebMixin


@method_decorator(never_cache, name="dispatch")
class SpaceBeneficiaryJourneyWebView(SpaceWebMixin):
    template_name = "organizations/space/beneficiary_journey.html"
    space_page_title = "Démarche"
    space_nav_key = ""

    def get_context_data(self, **kwargs):
        actor = self.request.user
        if not can_read_space_service(actor, self.space):
            raise Http404
        journey = get_object_or_404(
            Journey.objects.select_related("activity", "beneficiary_space", "service_context"),
            pk=self.kwargs["journey_id"], beneficiary_space=self.space,
            workflow=WorkflowKind.SERVICE, service_context__isnull=False,
        )
        if not can_read_space_service_journey(actor, journey):
            raise Http404
        try:
            artifacts = list(artifacts_for_actor(actor=actor, journey=journey)
                             .order_by("-created_at", "-version", "id")[:151])
        except PermissionDenied:
            raise Http404 from None
        context = super().get_context_data(**kwargs)
        context.update(
            journey=journey,
            service_request=_service_request(journey),
            service_result=_service_result(journey),
            readiness=serialize_readiness(resolve_journey_readiness(journey, viewer=None)),
            requirements=journey.service_context.requirement_assessments.select_related("requirement")
                .order_by("requirement__position", "created_at", "pk"),
            artifacts=artifacts[:150],
            has_more_artifacts=len(artifacts) > 150,
        )
        return context
