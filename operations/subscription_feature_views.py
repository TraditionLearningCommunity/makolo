"""Read-only owner catalogue of defined capabilities, not proof of enforcement."""
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.views.generic import TemplateView

from subscriptions.contracts import SubscriptionSubjectType
from subscriptions.models import FeatureDefinition, PlanEntitlement
from .subscription_views import SubscriptionCatalogViewMixin


class OperationsSubscriptionFeaturesView(SubscriptionCatalogViewMixin, TemplateView):
    template_name = "operations/subscription_features.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET
        query = (params.get("q") or "").strip()[:120]
        subject = params.get("subject", "")
        status = params.get("status", "")
        rows = FeatureDefinition.objects.order_by("name", "code", "pk")
        if query:
            rows = rows.filter(Q(name__icontains=query) | Q(code__icontains=query))
        if subject == SubscriptionSubjectType.PROFILE:
            rows = rows.filter(supports_profile=True)
        elif subject == SubscriptionSubjectType.SPACE:
            rows = rows.filter(supports_space=True)
        else:
            subject = ""
        if status == "active":
            rows = rows.filter(is_active=True)
        elif status == "inactive":
            rows = rows.filter(is_active=False)
        else:
            status = ""
        context.update(
            feature_page=Paginator(rows, 25).get_page(params.get("page")),
            feature_query=query,
            feature_subject=subject,
            feature_status=status,
        )
        return context


class OperationsSubscriptionFeatureDetailView(SubscriptionCatalogViewMixin, TemplateView):
    template_name = "operations/subscription_feature_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        feature = get_object_or_404(FeatureDefinition, pk=self.kwargs["feature_id"])
        # Offer compositions only: no lookup or projection of any subscriber.
        uses = PlanEntitlement.objects.filter(feature=feature).select_related(
            "plan_version__plan"
        ).order_by("plan_version__plan__code", "-plan_version__version", "pk")
        context.update(
            feature=feature,
            feature_uses=Paginator(uses, 25).get_page(self.request.GET.get("page")),
        )
        return context
