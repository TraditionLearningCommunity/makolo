"""Platform governance of existing official public templates, separate from Community."""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect

from presentations.enums import VersionStatus
from presentations.library_services import govern_official_template_version
from presentations.library_views import render_demo_template_version
from presentations.selectors import OFFICIAL_GOVERNED_STATUSES, official_template_versions

from .platform_web_views import PlatformView


class PlatformOfficialTemplateListView(PlatformView):
    module = "operations"
    page = "operations"
    heading = "Modèles officiels Makolo"
    template_name = "platform/official_templates.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = (self.request.GET.get("q") or "").strip()
        status = self.request.GET.get("status") or ""
        qs = official_template_versions().select_related("template").defer("manifest")
        invalid_filter = len(query) > 180 or (status and status not in OFFICIAL_GOVERNED_STATUSES)
        if invalid_filter:
            qs = qs.none()
        else:
            if query:
                qs = qs.filter(Q(template__name__icontains=query) | Q(template__slug__icontains=query))
            if status:
                qs = qs.filter(status=status)
        context.update(versions=Paginator(qs.order_by("template__name", "template_id", "-version_number", "pk"), 25).get_page(self.request.GET.get("page")),
                       query=query[:180], selected_status=status, invalid_filter=invalid_filter,
                       statuses=[(value, label) for value, label in VersionStatus.choices if value in OFFICIAL_GOVERNED_STATUSES])
        return context


class PlatformOfficialTemplateDetailView(PlatformView):
    module = "operations"
    page = "operations"
    heading = "Disponibilité d’un modèle officiel"
    template_name = "platform/official_template_detail.html"

    def _version(self):
        return get_object_or_404(official_template_versions().select_related("template"), pk=self.kwargs["pk"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(version=self._version(), error_message=kwargs.get("error_message", ""))
        return context

    def post(self, request, *args, **kwargs):
        version = self._version()
        reason = (request.POST.get("reason") or "").strip()
        action = request.POST.get("action")
        expected_status = request.POST.get("expected_status")
        if (action not in ("retire", "suspend") or expected_status not in OFFICIAL_GOVERNED_STATUSES
                or not reason or len(reason) > 500 or request.POST.get("confirmed") != "yes"):
            return self.render_to_response(self.get_context_data(error_message="Précisez la décision, sa raison et confirmez-la."), status=400)
        try:
            changed = govern_official_template_version(actor=request.user, version=version,
                action=action, expected_status=expected_status, reason=reason)
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(error_message="; ".join(exc.messages)), status=409)
        messages.success(request, f"{changed.template.name}, version {changed.version_number} : {changed.get_status_display()}. Décision enregistrée.")
        return redirect("platform_web:official-template", pk=changed.pk)


class PlatformOfficialTemplatePreviewView(PlatformOfficialTemplateDetailView):
    # Only a previously published safe version is available for a demo preview.
    # This endpoint never resolves an Activity or renders a suspended version.
    http_method_names = ["get", "head", "options"]

    def get(self, request, *args, **kwargs):
        version = get_object_or_404(official_template_versions().filter(status__in=(VersionStatus.PUBLISHED, VersionStatus.RETIRED)), pk=kwargs["pk"])
        return render_demo_template_version(version)
