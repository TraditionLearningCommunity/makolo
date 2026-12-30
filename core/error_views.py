import logging
import secrets

from django.shortcuts import render

from .web.request_context import diagnostic_route_name


logger = logging.getLogger(__name__)


def error_403(request, exception=None):
    base_template = (
        "base/app.html"
        if getattr(getattr(request, "user", None), "is_authenticated", False)
        else "base/public.html"
    )
    return render(
        request,
        "errors/403.html",
        {"error_base_template": base_template},
        status=403,
    )


def error_404(request, exception=None):
    return render(request, "errors/404.html", status=404)


def error_500(request):
    incident_id = f"MKL-{secrets.token_hex(3).upper()}"
    logger.error(
        "Unhandled Makolo server error [%s] route=%s",
        incident_id,
        diagnostic_route_name(request),
    )
    return render(
        request,
        "errors/500.html",
        {"incident_id": incident_id},
        status=500,
    )