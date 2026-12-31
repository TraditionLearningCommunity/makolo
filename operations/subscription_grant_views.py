"""Grant operator work using its existing authority, independent of support."""
from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import TemplateView

from authorization.constants import PermissionCode
from authorization.services import can
from core.platform_workshop import PlatformSubscriptionWorkshopMixin
from subscriptions.authorization import (
    entitlement_grants_visible_to_actor, get_entitlement_grant_for_actor,
)
from subscriptions.security_services import revoke_entitlement_grant_for_actor


class GrantDecisionForm(forms.Form):
    reason = forms.CharField(label="Motif du retrait", min_length=1, max_length=320,
                             widget=forms.Textarea(attrs={"rows": 3}))
    version_token = forms.CharField(widget=forms.HiddenInput)
    confirm = forms.BooleanField(label="Je confirme le retrait de ce droit exceptionnel.")


class _GrantView(PlatformSubscriptionWorkshopMixin, LoginRequiredMixin, TemplateView):
    login_url = "core:login"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not can(request.user, PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE):
            raise PermissionDenied("Autorité de gestion des droits exceptionnels requise.")
        response = super().dispatch(request, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


class OperationsGrantQueueView(_GrantView):
    template_name = "operations/subscription_grants.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        scope = self.request.GET.get("scope")
        if scope not in {"open", "revoked", "all"}:
            scope = "open"
        queryset = entitlement_grants_visible_to_actor(self.request.user)
        if scope == "open":
            queryset = queryset.filter(revoked_at__isnull=True)
        elif scope == "revoked":
            queryset = queryset.filter(revoked_at__isnull=False)
        queryset = queryset.only(
            "id", "profile_id", "space_id", "feature_id", "value", "valid_from",
            "valid_until", "revoked_at", "granted_at", "profile__username",
            "profile__first_name", "profile__last_name", "space__name", "feature__name",
        ).order_by("-granted_at", "pk")
        context.update(grant_scope=scope, page_obj=Paginator(queryset, 30).get_page(self.request.GET.get("page")))
        return context


class OperationsGrantDecisionView(_GrantView):
    template_name = "operations/subscription_grant_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        grant = get_entitlement_grant_for_actor(self.request.user, self.kwargs["grant_id"])
        context.update(
            grant=grant,
            form=kwargs.get("form") or GrantDecisionForm(initial={"version_token": grant.updated_at.isoformat()}),
            error_message=kwargs.get("error_message", ""),
        )
        return context

    def post(self, request, *args, **kwargs):
        form = GrantDecisionForm(request.POST)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(
                form=form, error_message="Confirmez le droit concerné et indiquez un motif."
            ), status=400)
        with transaction.atomic():
            # Lock the owner record only, not nullable related identity rows.
            grant = get_object_or_404(
                entitlement_grants_visible_to_actor(request.user).select_for_update(of=("self",)),
                pk=self.kwargs["grant_id"],
            )
            if not can(request.user, PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE):
                raise PermissionDenied("L’autorité de gestion a changé.")
            if grant.revoked_at is not None or grant.updated_at.isoformat() != form.cleaned_data["version_token"]:
                return self.render_to_response(self.get_context_data(
                    error_message="Ce droit a changé ou a déjà été retiré. Aucune nouvelle décision n’a été enregistrée."
                ), status=409)
            try:
                result = revoke_entitlement_grant_for_actor(
                    actor=request.user, grant_id=grant.pk, reason=form.cleaned_data["reason"],
                )
            except ValidationError as exc:
                return self.render_to_response(self.get_context_data(
                    form=form, error_message="; ".join(exc.messages)
                ), status=409)
            if result.revoked_at is None:
                return self.render_to_response(self.get_context_data(
                    error_message="Le retrait n’a pas été établi."
                ), status=409)
        messages.success(request, "Droit exceptionnel retiré. L’historique est conservé.")
        return redirect("operations:subscription-grant-detail", grant_id=grant.pk)
