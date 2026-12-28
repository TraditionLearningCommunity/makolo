from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import FormView, TemplateView

from authorization.constants import PermissionCode
from authorization.services import space_ids_with_permission
from organizations.models import Organization

from .forms import PromotionCodeForm, PromotionForm
from .models import Promotion, PromotionCode, PromotionRedemption
from .permissions import (
    user_can_manage_promotions,
    user_can_view_promotion_financials,
    user_can_view_promotions,
)
from .services import create_promotion, create_promotion_code, promotion_metrics, toggle_promotion, toggle_promotion_code


class PromotionsHomeView(LoginRequiredMixin, TemplateView):
    template_name = "promotions/dashboard.html"
    login_url = "core:login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        ids = space_ids_with_permission(self.request.user, PermissionCode.PROMOTIONS_VIEW)
        organizations = Organization.objects.all().order_by("name")
        if ids is not None:
            organizations = organizations.filter(pk__in=ids)
        context["organizations"] = organizations
        context["promotions_count"] = Promotion.objects.filter(organization__in=organizations).count()
        return context


class OrganizationPromotionsView(LoginRequiredMixin, TemplateView):
    template_name = "promotions/organization.html"
    login_url = "core:login"

    def _organization(self):
        organization = get_object_or_404(Organization, slug=self.kwargs["slug"])
        if not user_can_view_promotions(self.request.user, organization):
            raise PermissionDenied("Vous n'avez pas accès aux promotions de cet Espace.")
        return organization

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        organization = self._organization()
        promotions = Promotion.objects.filter(organization=organization).select_related("event", "canonical_targeting__activity", "canonical_targeting__audience").prefetch_related("codes")
        context.update(
            {
                "organization": organization,
                "promotions": promotions,
                "can_manage": user_can_manage_promotions(self.request.user, organization),
                "can_view_financials": user_can_view_promotion_financials(self.request.user, organization),
            }
        )
        return context


class PromotionCreateView(LoginRequiredMixin, FormView):
    template_name = "promotions/promotion_form.html"
    form_class = PromotionForm
    login_url = "core:login"

    def dispatch(self, request, *args, **kwargs):
        self.organization = get_object_or_404(Organization, slug=kwargs["slug"])
        if not user_can_manage_promotions(request.user, self.organization):
            raise PermissionDenied("Vous ne pouvez pas créer d'offre pour cet Espace.")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["organization"] = self.organization
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["organization"] = self.organization
        context["editing"] = False
        return context

    def form_valid(self, form):
        try:
            promotion = create_promotion(actor=self.request.user, organization=self.organization, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, "; ".join(exc.messages))
            return self.form_invalid(form)
        messages.success(self.request, "Offre promotionnelle créée.")
        return redirect("promotions:organization", slug=self.organization.slug)


class PromotionEditView(LoginRequiredMixin, FormView):
    template_name = "promotions/promotion_form.html"
    form_class = PromotionForm
    login_url = "core:login"

    def dispatch(self, request, *args, **kwargs):
        self.promotion = get_object_or_404(
            Promotion.objects.select_related("organization", "event").prefetch_related("eligible_ticket_types"),
            pk=kwargs["pk"],
        )
        self.organization = self.promotion.organization
        if not user_can_manage_promotions(request.user, self.organization):
            raise PermissionDenied("Vous ne pouvez pas modifier cette offre.")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["organization"] = self.organization
        kwargs["instance"] = self.promotion
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"organization": self.organization, "promotion": self.promotion, "editing": True})
        return context

    def form_valid(self, form):
        try:
            with transaction.atomic():
                # Hold the same Promotion lock used by checkout quoting until
                # the rule and its canonical targeting are saved together.
                Promotion.objects.select_for_update().get(pk=self.promotion.pk)
                promotion = form.save(commit=False)
                promotion.full_clean()
                promotion.save()
                form.save_m2m()
        except ValidationError as exc:
            form.add_error(None, "; ".join(exc.messages))
            return self.form_invalid(form)
        messages.success(self.request, "Offre promotionnelle mise à jour. Les anciennes commandes conservent leur remise historique.")
        return redirect("promotions:detail", pk=promotion.pk)


class PromotionDetailView(LoginRequiredMixin, TemplateView):
    template_name = "promotions/promotion_detail.html"
    login_url = "core:login"

    def _promotion(self):
        promotion = get_object_or_404(
            Promotion.objects.select_related("organization", "event", "canonical_targeting__activity", "canonical_targeting__audience").prefetch_related("codes", "eligible_ticket_types"),
            pk=self.kwargs["pk"],
        )
        if not user_can_view_promotions(self.request.user, promotion.organization):
            raise PermissionDenied("Vous n'avez pas accès à cette offre.")
        return promotion

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        promotion = self._promotion()
        financials = user_can_view_promotion_financials(self.request.user, promotion.organization)
        recent_redemptions = []
        if financials:
            recent_redemptions = PromotionRedemption.objects.filter(promotion=promotion).select_related("code", "order")[:50]
        context.update(
            {
                "promotion": promotion,
                "metrics": promotion_metrics(promotion, include_financials=financials),
                "recent_redemptions": recent_redemptions,
                "can_manage": user_can_manage_promotions(self.request.user, promotion.organization),
                "can_view_financials": financials,
                "code_form": PromotionCodeForm(promotion=promotion),
            }
        )
        return context


class PromotionCodeCreateView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, pk):
        promotion = get_object_or_404(Promotion.objects.select_related("organization"), pk=pk)
        if not user_can_manage_promotions(request.user, promotion.organization):
            raise PermissionDenied("Vous ne pouvez pas créer de code pour cette offre.")
        form = PromotionCodeForm(request.POST, promotion=promotion)
        if form.is_valid():
            create_promotion_code(actor=request.user, promotion=promotion, **form.cleaned_data)
            messages.success(request, "Code promotionnel créé.")
        else:
            messages.error(request, "; ".join(message for errors in form.errors.values() for message in errors))
        return redirect("promotions:detail", pk=promotion.pk)


class PromotionCodeEditView(LoginRequiredMixin, FormView):
    template_name = "promotions/code_form.html"
    form_class = PromotionCodeForm
    login_url = "core:login"

    def dispatch(self, request, *args, **kwargs):
        self.code = get_object_or_404(
            PromotionCode.objects.select_related("promotion", "promotion__organization", "promotion__event"),
            pk=kwargs["pk"],
        )
        self.promotion = self.code.promotion
        if not user_can_manage_promotions(request.user, self.promotion.organization):
            raise PermissionDenied("Vous ne pouvez pas modifier ce code.")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["promotion"] = self.promotion
        kwargs["instance"] = self.code
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"promotion": self.promotion, "code": self.code})
        return context

    def form_valid(self, form):
        code = form.save(commit=False)
        code.full_clean()
        code.save()
        messages.success(self.request, "Code promotionnel mis à jour.")
        return redirect("promotions:detail", pk=self.promotion.pk)


class PromotionToggleView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, pk):
        promotion = get_object_or_404(Promotion.objects.select_related("organization"), pk=pk)
        try:
            promotion = toggle_promotion(actor=request.user, promotion=promotion)
        except (PermissionDenied, ValidationError) as exc:
            messages.error(request, "; ".join(getattr(exc, "messages", [str(exc)])))
        else:
            messages.success(request, "Offre activée." if promotion.is_active else "Offre mise en pause.")
        return redirect("promotions:detail", pk=promotion.pk)


class PromotionCodeToggleView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, pk):
        code = get_object_or_404(
            PromotionCode.objects.select_related("promotion", "promotion__organization"),
            pk=pk,
        )
        try:
            code = toggle_promotion_code(actor=request.user, code=code)
        except (PermissionDenied, ValidationError) as exc:
            messages.error(request, "; ".join(getattr(exc, "messages", [str(exc)])))
        else:
            messages.success(request, "Code activé." if code.is_active else "Code désactivé.")
        return redirect("promotions:detail", pk=code.promotion_id)
