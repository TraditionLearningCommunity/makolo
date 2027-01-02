"""Support request of an owner-approved staff-only offer; never finalize or bill."""
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import redirect
from django.views.generic import TemplateView

from subscriptions.authorization import get_subscription_for_actor
from subscriptions.staff_transition import (
    can_request_staff_offer, get_staff_offer_review, request_reviewed_staff_offer, staff_offer_catalogue,
)
from .subscription_views import SubscriptionSupportManageMixin


class _StaffOfferSupportView(SubscriptionSupportManageMixin, TemplateView):
    def dispatch(self, request, *args, **kwargs):
        if not can_request_staff_offer(request.user):
            raise PermissionDenied("Autorité de gestion d’abonnement et de lecture du catalogue requise.")
        return super().dispatch(request, *args, **kwargs)


class OperationsStaffOfferListView(_StaffOfferSupportView):
    template_name = "operations/staff_offer_list.html"
    http_method_names = ["get", "head", "options"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        subscription = get_subscription_for_actor(self.request.user, self.kwargs["subscription_id"], manage=True)
        query = self.request.GET.get("q", "").strip()[:120]
        catalogue = staff_offer_catalogue(actor=self.request.user, subscription=subscription)
        if query:
            catalogue = catalogue.filter(Q(name__icontains=query) | Q(plan__code__icontains=query))
        context.update(subscription=subscription, query=query,
            offer_page=Paginator(catalogue.order_by("name", "plan__code", "version", "pk"), 25).get_page(self.request.GET.get("page")))
        return context


class OperationsStaffOfferReviewView(_StaffOfferSupportView):
    template_name = "operations/staff_offer_review.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        subscription, target, review = get_staff_offer_review(
            actor=self.request.user, subscription_id=self.kwargs["subscription_id"],
            target_version_id=self.kwargs["version_id"],
        )
        context.update(subscription=subscription, target=target, review=review,
                       product_preview=review["preview"], error_message=kwargs.get("error_message", ""))
        return context

    def post(self, request, *args, **kwargs):
        if set(request.POST) - {"expected_revision", "reason", "confirmed", "csrfmiddlewaretoken"}:
            return self.render_to_response(self.get_context_data(error_message="Champs de demande non admis."), status=400)
        try:
            transition = request_reviewed_staff_offer(
                actor=request.user, subscription_id=self.kwargs["subscription_id"],
                target_version_id=self.kwargs["version_id"], expected_revision=request.POST.get("expected_revision", ""),
                reason=request.POST.get("reason", ""), confirmed=request.POST.get("confirmed") == "yes",
            )
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(error_message="; ".join(exc.messages)), status=409)
        messages.success(request, f"Demande enregistrée : {transition.get_status_display()}. Le propriétaire conserve les conditions de finalisation et de paiement.")
        return redirect("operations:subscription-detail", subscription_id=self.kwargs["subscription_id"])
