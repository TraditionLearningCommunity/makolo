"""Reuse the operator shell without importing participant navigation or authority."""
from core.platform_presentation import platform_modules_for


class PlatformSubscriptionWorkshopMixin:
    """Presentation context only; domain-owner views still enforce permissions."""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            platform_modules=platform_modules_for(self.request.user),
            platform_page="subscriptions",
            platform_heading="Abonnements",
        )
        return context
