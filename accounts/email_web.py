from django import forms
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.shortcuts import render
from django.views import View
from django.views.decorators.cache import never_cache
from django.utils.decorators import method_decorator
from django.views.decorators.debug import sensitive_post_parameters

from core.web_throttling import allow_web_request, client_rate_identity, value_rate_identity
from .email_verification import (
    EmailRateLimited, confirm_email,
    email_status, request_verification,
)


class EmailForm(forms.Form):
    email = forms.EmailField(label="Adresse e-mail", max_length=254, widget=forms.EmailInput(attrs={"class": "mk-input", "autocomplete": "email"}))
    password = forms.CharField(label="Mot de passe actuel", required=False, strip=False, max_length=4096, widget=forms.PasswordInput(attrs={"class": "mk-input", "autocomplete": "current-password"}))


@method_decorator(never_cache, name="dispatch")
@method_decorator(sensitive_post_parameters("password"), name="dispatch")
class EmailSettingsView(LoginRequiredMixin, View):
    login_url = "core:login"

    def get(self, request):
        state = email_status(request.user)
        return render(request, "accounts/email_settings.html", {
            "state": state, "form": EmailForm(initial={"email": state["pending_email"] or state["email"]}),
        })

    def post(self, request):
        form = EmailForm(request.POST)
        code = 200
        sent = None
        if form.is_valid():
            email = form.cleaned_data["email"]
            if not allow_web_request(
                request, scope="email-verification", limit=10, window_seconds=3600,
                identities=[client_rate_identity(request), value_rate_identity("email", email), value_rate_identity("user", str(request.user.pk))],
            ):
                form.add_error(None, "Trop de demandes. Réessayez plus tard.")
                code = 429
            else:
                try:
                    sent = request_verification(user=request.user, **form.cleaned_data)
                    form = EmailForm(initial={"email": email})
                except EmailRateLimited as exc:
                    form.add_error(None, exc)
                    code = 429
                except ValidationError as exc:
                    form.add_error(None, exc)
                    code = 400
        return render(request, "accounts/email_settings.html", {
            "state": email_status(request.user), "form": form, "sent": sent,
        }, status=code)


@method_decorator(never_cache, name="dispatch")
@method_decorator(sensitive_post_parameters("token"), name="dispatch")
class EmailConfirmView(View):
    def _page(self, request, **context):
        response = render(request, "accounts/email_confirm.html", context)
        response["Referrer-Policy"] = "no-referrer"
        return response

    def get(self, request):
        return self._page(request, valid=True)

    def post(self, request):
        token = request.POST.get("token", "")
        if not allow_web_request(request, scope="email-confirmation", limit=30, window_seconds=3600):
            return self._page(request, valid=False, error="Trop de tentatives. Réessayez plus tard.")
        try:
            confirm_email(token)
        except ValidationError as exc:
            return self._page(request, valid=False, error=exc.messages[0])
        return self._page(request, confirmed=True)
