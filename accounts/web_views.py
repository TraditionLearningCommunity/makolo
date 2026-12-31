from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import PasswordChangeView
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import FormView, TemplateView

from core.web_throttling import (
    RATE_LIMIT_MESSAGE,
    allow_web_request,
    client_rate_identity,
    value_rate_identity,
)
from trust.selectors import profile_identity_is_verified

from .device_accounts import (
    forget_account_on_device,
    remembered_accounts_for_request,
    remembered_device_for_user,
)
from .deletion_confirmation import can_confirm_deletion_by_email, send_deletion_confirmation
from .forms import (
    AccountDeleteByEmailForm,
    AccountDeleteForm,
    AccountProfileForm,
    AccountRegistrationForm,
    AppearancePreferencesForm,
    MakoloIdentifierWebForm,
    NotificationPreferencesForm,
    PasswordForgotForm,
    PasswordResetWebForm,
)
from .identifier_setup import suggested_identifier
from rest_framework.exceptions import ValidationError as APIValidationError

from .models import NotificationPreference, UserProfile
from .services import (
    delete_account,
    delete_account_with_email_confirmation,
    email_delivery_mode,
    get_account_deletion_blockers,
    request_password_reset,
    reset_password,
)


def _rate_limited_form_response(view):
    form = view.get_form()
    form.add_error(None, RATE_LIMIT_MESSAGE)
    response = view.form_invalid(form)
    response.status_code = 429
    return response


def _safe_next_url(request, value):
    value = (value or "").strip()
    if value and url_has_allowed_host_and_scheme(
        value,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return value
    return ""


class AccountRegistrationView(FormView):
    template_name = "accounts/register.html"
    form_class = AccountRegistrationForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            next_url = _safe_next_url(request, request.GET.get("next"))
            return redirect(next_url or "core:dashboard")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["next_url"] = _safe_next_url(
            self.request,
            self.request.POST.get("next") or self.request.GET.get("next"),
        )
        return context

    def post(self, request, *args, **kwargs):
        if not allow_web_request(
            request,
            scope="registration",
            limit=5,
            window_seconds=3600,
            identities=[client_rate_identity(request)],
        ):
            return _rate_limited_form_response(self)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        form.save()
        messages.success(self.request, "Compte créé. Vous pouvez maintenant vous connecter.")
        next_url = _safe_next_url(self.request, self.request.POST.get("next"))
        login_url = reverse("core:login")
        query = {"login": f"@{form.cleaned_data['username']}"}
        if next_url:
            query["next"] = next_url
        return redirect(f"{login_url}?{urlencode(query)}")


class MakoloIdentifierSetupView(LoginRequiredMixin, FormView):
    login_url = "core:login"
    template_name = "accounts/identifier_setup.html"
    form_class = MakoloIdentifierWebForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.username_configured:
            return redirect("core:participant-home")
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        return {**super().get_initial(), "username": suggested_identifier(self.request.user)}

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        try:
            form.save()
        except APIValidationError as exc:
            for error in exc.detail.get("username", []):
                form.add_error("username", str(error))
            return self.form_invalid(form)
        next_url = _safe_next_url(self.request, self.request.POST.get("next"))
        return redirect(next_url or "core:participant-home")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["next_url"] = _safe_next_url(
            self.request,
            self.request.POST.get("next") or self.request.GET.get("next"),
        )
        return context


class PasswordForgotView(FormView):
    template_name = "accounts/password_forgot.html"
    form_class = PasswordForgotForm

    def get_initial(self):
        initial = super().get_initial()
        email = (self.request.GET.get("email") or "").strip()
        if "@" in email and not email.startswith("@"):
            initial["email"] = email
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        next_url = _safe_next_url(
            self.request,
            self.request.POST.get("next") or self.request.GET.get("next"),
        )
        identifier = (
            self.request.POST.get("email")
            or self.request.GET.get("email")
            or ""
        ).strip()
        query = {}
        if identifier:
            query["login"] = identifier
        if next_url:
            query["next"] = next_url
        login_url = reverse("core:login")
        context["login_url"] = (
            f"{login_url}?{urlencode(query)}" if query else login_url
        )
        context["next_url"] = next_url
        return context

    def post(self, request, *args, **kwargs):
        email = request.POST.get("email", "")
        if not allow_web_request(
            request,
            scope="password-forgot",
            limit=5,
            window_seconds=3600,
            identities=[client_rate_identity(request), value_rate_identity("email", email)],
        ):
            return _rate_limited_form_response(self)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        request_password_reset(email=form.cleaned_data["email"])
        return render(
            self.request,
            "accounts/password_forgot_done.html",
            self.get_context_data(form=form),
        )


class PasswordResetConfirmView(FormView):
    template_name = "accounts/password_reset_confirm.html"
    form_class = PasswordResetWebForm

    def form_valid(self, form):
        try:
            reset_password(
                uid=self.kwargs["uid"],
                token=self.kwargs["token"],
                new_password=form.cleaned_data["new_password"],
            )
        except ValidationError as exc:
            message_dict = getattr(exc, "message_dict", {})
            messages_list = message_dict.get("token") or exc.messages
            for message in messages_list:
                form.add_error(None, message)
            return self.form_invalid(form)
        messages.success(self.request, "Mot de passe réinitialisé. Connectez-vous avec votre nouveau mot de passe.")
        return redirect("core:login")


class AccountProfileView(LoginRequiredMixin, View):
    login_url = "core:login"
    template_name = "accounts/profile.html"

    def _objects(self, request):
        try:
            profile = request.user.profile
        except UserProfile.DoesNotExist:
            profile = UserProfile(user=request.user)
        try:
            preferences = request.user.notification_preferences
        except NotificationPreference.DoesNotExist:
            preferences = NotificationPreference(user=request.user)
        return profile, preferences

    def _profile_forms(self, request, profile, *, bound_section=None):
        forms = {}
        for section in AccountProfileForm.SECTION_FIELDS:
            kwargs = {"instance": request.user, "profile": profile, "section": section}
            if section == bound_section:
                form = AccountProfileForm(request.POST, request.FILES, **kwargs)
            else:
                form = AccountProfileForm(**kwargs)
            for field in form.fields.values():
                field.widget.attrs["form"] = "profile-master"
            forms[section] = form
        return forms

    def _context(
        self,
        request,
        profile,
        preferences_form,
        appearance_form=None,
        *,
        profile_forms=None,
        profile_error="",
    ):
        if appearance_form is None:
            appearance_form = AppearancePreferencesForm(profile=profile)
        if profile_forms is None:
            profile_forms = self._profile_forms(request, profile)
        return {
            "profile_forms": profile_forms,
            "profile_error": profile_error,
            "preferences_form": preferences_form,
            "appearance_form": appearance_form,
            "deletion_blockers": get_account_deletion_blockers(request.user),
            "identity_verified": profile_identity_is_verified(request.user),
        }

    def get(self, request):
        profile, preferences = self._objects(request)
        return render(
            request,
            self.template_name,
            self._context(request, profile, NotificationPreferencesForm(instance=preferences)),
        )

    def post(self, request):
        profile, preferences = self._objects(request)
        section = request.POST.get("section", "presentation")
        appearance_form = None
        profile_forms = self._profile_forms(request, profile)
        profile_error = ""

        if section == "appearance":
            appearance_form = AppearancePreferencesForm(request.POST, profile=profile)
            preferences_form = NotificationPreferencesForm(instance=preferences)
            if appearance_form.is_valid():
                appearance_form.save()
                messages.success(request, "Apparence mise à jour.")
                return redirect(f"{reverse('account:profile')}#appearance")
        elif section == "notifications":
            preferences_form = NotificationPreferencesForm(request.POST, instance=preferences)
            if preferences_form.is_valid():
                preferences_form.save()
                messages.success(request, "Préférences de notification mises à jour.")
                return redirect(reverse("account:profile"))
        elif section == "profile":
            legacy_form = AccountProfileForm(
                request.POST,
                request.FILES,
                instance=request.user,
                profile=profile,
            )
            preferences_form = NotificationPreferencesForm(instance=preferences)
            if legacy_form.is_valid():
                legacy_form.save()
                messages.success(request, "Profil mis à jour.")
                return redirect(reverse("account:profile"))
            profile_error = "Certaines informations du profil sont invalides."
        elif section in AccountProfileForm.SECTION_FIELDS:
            profile_forms = self._profile_forms(request, profile, bound_section=section)
            preferences_form = NotificationPreferencesForm(instance=preferences)
            section_form = profile_forms[section]
            if section_form.is_valid():
                section_form.save()
                messages.success(request, "Profil mis à jour.")
                return redirect(f"{reverse('account:profile')}#{section}")
        else:
            preferences_form = NotificationPreferencesForm(instance=preferences)
            profile_error = "Section de profil inconnue."

        return render(
            request,
            self.template_name,
            self._context(
                request,
                profile,
                preferences_form,
                appearance_form,
                profile_forms=profile_forms,
                profile_error=profile_error,
            ),
            status=400,
        )


class AccountHomeView(LoginRequiredMixin, TemplateView):
    login_url = "core:login"
    template_name = "accounts/account.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from .merge_relation_review import can_review_account_relation
        context["relation_review_available"] = can_review_account_relation(self.request.user)
        context["deletion_blockers"] = get_account_deletion_blockers(self.request.user)
        context["google_connected"] = self.request.user.socialaccount_set.filter(provider="google").exists()
        context["remembered_accounts"] = [
            row.user for row in remembered_accounts_for_request(self.request)
        ]
        return context


class AccountSettingsView(AccountProfileView):
    template_name = "accounts/settings.html"

    def _settings_profile_forms(self, request, profile, *, bound=False):
        profile_forms = self._profile_forms(
            request,
            profile,
            bound_section="preferences" if bound else None,
        )
        for field in profile_forms["preferences"].fields.values():
            field.widget.attrs.pop("form", None)
        return profile_forms

    def get(self, request):
        profile, preferences = self._objects(request)
        profile_forms = self._settings_profile_forms(request, profile)
        return render(
            request,
            self.template_name,
            self._context(
                request,
                profile,
                NotificationPreferencesForm(instance=preferences),
                profile_forms=profile_forms,
            ),
        )

    def post(self, request):
        profile, preferences = self._objects(request)
        section = request.POST.get("section", "")
        appearance_form = AppearancePreferencesForm(profile=profile)
        preferences_form = NotificationPreferencesForm(instance=preferences)
        profile_forms = self._settings_profile_forms(request, profile)

        if section == "appearance":
            appearance_form = AppearancePreferencesForm(request.POST, profile=profile)
            if appearance_form.is_valid():
                appearance_form.save()
                messages.success(request, "Apparence mise à jour.")
                return redirect(f"{reverse('account:settings')}#appearance")
        elif section == "notifications":
            preferences_form = NotificationPreferencesForm(request.POST, instance=preferences)
            if preferences_form.is_valid():
                preferences_form.save()
                messages.success(request, "Préférences de notification mises à jour.")
                return redirect(f"{reverse('account:settings')}#notifications")
        elif section == "preferences":
            profile_forms = self._settings_profile_forms(request, profile, bound=True)
            form = profile_forms["preferences"]
            if form.is_valid():
                form.save()
                messages.success(request, "Langue et fuseau horaire mis à jour.")
                return redirect(f"{reverse('account:settings')}#regional")
        else:
            return render(
                request,
                self.template_name,
                self._context(
                    request,
                    profile,
                    preferences_form,
                    appearance_form,
                    profile_forms=profile_forms,
                    profile_error="Section de paramètres inconnue.",
                ),
                status=400,
            )

        return render(
            request,
            self.template_name,
            self._context(
                request,
                profile,
                preferences_form,
                appearance_form,
                profile_forms=profile_forms,
            ),
            status=400,
        )


class AccountPasswordChangeView(LoginRequiredMixin, PasswordChangeView):
    login_url = "core:login"
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("account:home")

    def form_valid(self, form):
        messages.success(self.request, "Mot de passe modifié avec succès.")
        return super().form_valid(form)


class AccountSwitcherView(LoginRequiredMixin, TemplateView):
    login_url = "core:login"
    template_name = "accounts/account_switcher.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        devices = remembered_accounts_for_request(self.request)
        context["remembered_accounts"] = [row.user for row in devices]
        return context


class SwitchRememberedAccountView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, user_id):
        device = remembered_device_for_user(request, user_id)
        if device is None:
            raise Http404("Ce compte n'est pas mémorisé sur cet appareil.")
        if device.user_id == request.user.pk:
            return redirect("core:participant-home")
        target_login = device.user.email or f"@{device.user.username}"
        logout(request)
        login_url = reverse("core:login")
        query = urlencode({"login": target_login, "next": reverse("core:participant-home")})
        return redirect(f"{login_url}?{query}")


class AddAccountView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request):
        logout(request)
        login_url = reverse("core:login")
        query = urlencode({"next": reverse("core:participant-home")})
        return redirect(f"{login_url}?{query}")


class RemoveRememberedAccountView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, user_id):
        if not forget_account_on_device(request, user_id):
            raise Http404("Ce compte n'est pas mémorisé sur cet appareil.")
        messages.success(request, "Compte retiré de cet appareil.")
        return redirect("account:switcher")


class AccountDeleteView(LoginRequiredMixin, FormView):
    login_url = "core:login"
    template_name = "accounts/delete_account.html"
    form_class = AccountDeleteForm

    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def get_form_class(self):
        if self.request.user.has_usable_password():
            return AccountDeleteForm
        return AccountDeleteByEmailForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["deletion_blockers"] = get_account_deletion_blockers(self.request.user)
        context["email_confirmation_available"] = (
            can_confirm_deletion_by_email(self.request.user)
            and email_delivery_mode() == "external"
        )
        return context

    def post(self, request, *args, **kwargs):
        identities = [
            client_rate_identity(request),
            value_rate_identity("profile", str(request.user.pk)),
        ]
        if not allow_web_request(
            request, scope="account-deletion", limit=10, window_seconds=600,
            identities=identities,
        ):
            return _rate_limited_form_response(self)
        if request.POST.get("action") == "send_code":
            if not allow_web_request(
                request, scope="account-deletion-code", limit=3, window_seconds=3600,
                identities=identities,
            ):
                messages.error(request, RATE_LIMIT_MESSAGE)
            else:
                try:
                    send_deletion_confirmation(request.user)
                except ValidationError as exc:
                    messages.error(request, exc.messages[0])
                else:
                    messages.success(request, "Un code de confirmation a été envoyé à votre adresse e-mail vérifiée.")
            return redirect("account:delete")
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        try:
            if self.request.user.has_usable_password():
                delete_account(user=self.request.user, current_password=form.cleaned_data["password"])
            else:
                delete_account_with_email_confirmation(
                    user=self.request.user, confirmation_code=form.cleaned_data["confirmation_code"],
                )
        except ValidationError as exc:
            message_dict = getattr(exc, "message_dict", {})
            if message_dict:
                for field, errors in message_dict.items():
                    for message in errors:
                        form.add_error(field if field in form.fields else None, message)
            else:
                for message in exc.messages:
                    form.add_error(None, message)
            return self.form_invalid(form)

        logout(self.request)
        messages.success(self.request, "Votre compte Makolo a été désactivé et anonymisé.")
        return redirect("core:home")
