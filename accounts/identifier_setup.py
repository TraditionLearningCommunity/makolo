"""Complete the existing public identifier before entering the Web workspace."""
import re
import unicodedata
from urllib.parse import urlencode, urlsplit

from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from .models import User
from .validators import validate_makolo_username


def suggested_identifier(user):
    from sharing.models import PublicIdentifier

    name = unicodedata.normalize("NFKD", user.full_name)
    name = name.encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", name).strip("-")[:25].rstrip("-")
    if len(base) < 3:
        base = "profil"
    for suffix in ("", *(f"-{n}" for n in range(2, 101))):
        candidate = base + suffix
        try:
            validate_makolo_username(candidate)
        except ValidationError:
            continue
        if not (
            User.objects.filter(username__iexact=candidate).exists()
            or PublicIdentifier.objects.filter(identifier__iexact=candidate).exists()
        ):
            return candidate
    return ""


def needs_identifier(request):
    user = request.user
    return user.is_authenticated and not user.username_configured


def setup_redirect(request, destination=""):
    setup = reverse("account:identifier-setup")
    if destination and url_has_allowed_host_and_scheme(
        destination, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        path = urlsplit(destination).path
        if path not in {setup, reverse("core:dashboard"), reverse("core:login"), reverse("core:participant-home"), "/auth/google/login/callback/"}:
            return redirect(f"{setup}?{urlencode({'next': destination})}")
    return redirect(setup)


class IdentifierSetupMiddleware:
    """Catch both allauth signup and login redirects, including explicit next."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (
            request.path_info == "/auth/google/login/callback/"
            and response.status_code in (301, 302, 303)
            and needs_identifier(request)
        ):
            destination = response.get("Location", "")
            if urlsplit(destination).path == reverse("account:identifier-setup"):
                return response
            return setup_redirect(request, destination)
        return response

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not needs_identifier(request):
            return None
        path = request.path_info
        if path.startswith(("/api/", "/static/", "/media/", "/auth/")):
            return None
        allowed = {
            reverse("account:identifier-setup"),
            reverse("core:logout"),
            reverse("core:privacy"),
            reverse("core:terms"),
            reverse("account:deletion-info"),
            reverse("account:delete"),
            reverse("account:privacy-request"),
            reverse("account:password-forgot"),
            reverse("account:email-confirm"),
        }
        if path in allowed or path.startswith("/account/password/reset/"):
            return None
        destination = request.get_full_path() if request.method in ("GET", "HEAD") else ""
        return setup_redirect(request, destination)
