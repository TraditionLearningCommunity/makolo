import uuid

from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import FormView, TemplateView

from core.platform_presentation import platform_modules_for
from core.web_throttling import (
    RATE_LIMIT_MESSAGE, allow_web_request, client_rate_identity, value_rate_identity,
)

from .forms import _style_form_fields
from .models import PrivacyRequest, PrivacyRequestTopic
from .privacy_services import close_privacy_request, require_privacy_operator, submit_privacy_request


SUBMISSION_SALT = "makolo.accounts.privacy-request"


def _actor_key(user):
    return str(user.pk) if user.is_authenticated else "anonymous"


class PrivacyRequestForm(forms.Form):
    submission = forms.CharField(widget=forms.HiddenInput, max_length=512)
    topic = forms.ChoiceField(label="Objet", choices=PrivacyRequestTopic.choices)
    contact_email = forms.EmailField(label="Adresse e-mail pour la réponse", max_length=254)
    message = forms.CharField(
        label="Votre demande", max_length=2000, required=False,
        widget=forms.Textarea(attrs={"rows": 5}),
    )

    def __init__(self, *args, actor_key, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor_key = actor_key
        _style_form_fields(self)

    def clean_submission(self):
        try:
            payload = signing.loads(
                self.cleaned_data["submission"], salt=SUBMISSION_SALT, max_age=86400,
            )
            if payload["actor"] != self.actor_key:
                raise ValueError
            return uuid.UUID(payload["id"])
        except (signing.BadSignature, ValueError, TypeError, KeyError) as exc:
            raise forms.ValidationError("Ce formulaire a expiré. Rechargez la page.") from exc


class NoStoreMixin:
    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


class PrivacyRequestView(NoStoreMixin, FormView):
    template_name = "legal/privacy_request.html"
    form_class = PrivacyRequestForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["actor_key"] = _actor_key(self.request.user)
        return kwargs

    def get_initial(self):
        initial = super().get_initial()
        initial["submission"] = signing.dumps(
            {"id": str(uuid.uuid4()), "actor": _actor_key(self.request.user)},
            salt=SUBMISSION_SALT,
        )
        topic = self.request.GET.get("topic")
        if topic in PrivacyRequestTopic.values:
            initial["topic"] = topic
        if self.request.user.is_authenticated:
            initial["contact_email"] = self.request.user.email or ""
        return initial

    def post(self, request, *args, **kwargs):
        if not allow_web_request(
            request, scope="privacy-request-ip", limit=10, window_seconds=3600,
            identities=[client_rate_identity(request)],
        ):
            form = self.get_form()
            form.add_error(None, RATE_LIMIT_MESSAGE)
            response = self.form_invalid(form)
            response.status_code = 429
            return response
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        data = form.cleaned_data
        if not allow_web_request(
            self.request, scope="privacy-request-email", limit=5, window_seconds=3600,
            identities=[value_rate_identity("email", data["contact_email"])],
        ):
            form.add_error(None, RATE_LIMIT_MESSAGE)
            response = self.form_invalid(form)
            response.status_code = 429
            return response
        try:
            row = submit_privacy_request(
                submission_id=data["submission"], topic=data["topic"],
                contact_email=data["contact_email"], message=data["message"],
                requester=self.request.user if self.request.user.is_authenticated else None,
            )
        except ValidationError as exc:
            form.add_error(None, exc)
            return self.form_invalid(form)
        messages.success(self.request, f"Demande reçue. Référence : {row.pk}.")
        return redirect("account:deletion-info" if data["topic"] == "deletion" else "core:privacy")


class PrivacyOperatorMixin(NoStoreMixin, LoginRequiredMixin):
    login_url = "core:login"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        require_privacy_operator(request.user)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            platform_modules=platform_modules_for(self.request.user),
            platform_page="privacy_requests",
            platform_heading="Données personnelles",
            **kwargs,
        )


class PrivacyRequestQueueView(PrivacyOperatorMixin, TemplateView):
    template_name = "platform/privacy_requests.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        closed = self.request.GET.get("status") == "closed"
        rows = PrivacyRequest.objects.filter(closed_at__isnull=not closed)
        if closed:
            rows = rows.order_by("-closed_at", "id")
        context["page_obj"] = Paginator(rows, 40).get_page(self.request.GET.get("page"))
        context["closed"] = closed
        return context


class PrivacyResolutionForm(forms.Form):
    resolution = forms.CharField(
        label="Suite donnée", min_length=5, max_length=2000,
        widget=forms.Textarea(attrs={"rows": 4}),
    )
    confirm = forms.BooleanField(label="Je confirme que la demande a été traitée et que la réponse a été communiquée.")


class PrivacyRequestDetailView(PrivacyOperatorMixin, TemplateView):
    template_name = "platform/privacy_request_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["case"] = get_object_or_404(PrivacyRequest, pk=self.kwargs["pk"])
        context.setdefault("form", PrivacyResolutionForm())
        return context

    def post(self, request, *args, **kwargs):
        get_object_or_404(PrivacyRequest, pk=kwargs["pk"])
        form = PrivacyResolutionForm(request.POST)
        if form.is_valid():
            try:
                close_privacy_request(
                    actor=request.user, request_id=kwargs["pk"],
                    resolution=form.cleaned_data["resolution"],
                    confirmed=form.cleaned_data["confirm"],
                )
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(request, "Demande close.")
                return redirect("platform_web:privacy-requests")
        return self.render_to_response(self.get_context_data(form=form), status=400)
