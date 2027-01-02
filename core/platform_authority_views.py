"""Private Platform operator self-inspection; no delegation mutations."""
from authorization.platform_authority import own_platform_authority

from core.platform_web_views import PlatformView


class PlatformOwnAuthorityView(PlatformView):
    template_name = "platform/authority.html"
    page = "self_authority"
    heading = "Mes responsabilités"
    http_method_names = ["get", "head", "options"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["authority"] = own_platform_authority(
            self.request.user, history_page=self.request.GET.get("historique", 1),
        )
        return context
