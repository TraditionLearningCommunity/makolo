import uuid

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView, ListView

from commerce.models import CommerceOrder, CommerceOrderStatus, PaymentMode
from core.participant_selectors import participant_accesses
from tickets.models import TicketOrderStatus
from tickets.selectors import get_orders_visible_to

from .forms import CommercePaymentStartForm, ManualPaymentCompleteForm, PaymentStartForm, RefundForm
from .models import PaymentProvider, PaymentStatus
from .permissions import user_can_manage_payment
from .providers import sandbox_payment_enabled
from .selectors import get_payments_visible_to
from .services import (
    cancel_payment,
    complete_manual_payment,
    complete_sandbox_payment,
    initiate_commerce_payment,
    initiate_payment,
    refund_payment,
)


class PaymentListView(LoginRequiredMixin, ListView):
    template_name = "payments/payment_list.html"
    context_object_name = "payments"
    paginate_by = 20
    login_url = "core:login"

    def get_queryset(self):
        return get_payments_visible_to(self.request.user)


class PaymentDetailView(LoginRequiredMixin, DetailView):
    template_name = "payments/payment_detail.html"
    context_object_name = "payment"
    login_url = "core:login"

    def get_queryset(self):
        return get_payments_visible_to(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_manage_payment"] = user_can_manage_payment(
            self.request.user,
            self.object,
        )
        context["sandbox_enabled"] = self.object.provider == PaymentProvider.SANDBOX and sandbox_payment_enabled()
        context["refund_form"] = RefundForm()
        context["manual_form"] = ManualPaymentCompleteForm()
        context["exact_access"] = None
        if self.object.status == PaymentStatus.SUCCEEDED and self.object.commerce_order_id:
            journey_id = self.object.commerce_order.journey_id
            accesses = list(
                participant_accesses(self.request.user)
                .filter(journey_id=journey_id)
                .order_by("created_at", "id")[:2]
            )
            if len(accesses) == 1:
                context["exact_access"] = accesses[0]
        return context


class PaymentStartView(LoginRequiredMixin, View):
    template_name = "payments/payment_start.html"
    login_url = "core:login"

    def _order(self, request, order_pk):
        return get_object_or_404(get_orders_visible_to(request.user), pk=order_pk)

    def get(self, request, order_pk):
        order = self._order(request, order_pk)
        if order.status != TicketOrderStatus.PENDING or order.total_amount <= 0:
            raise Http404("Cette commande n’est pas en attente d’un paiement.")
        form = PaymentStartForm(order=order, user=request.user)
        return render(
            request,
            self.template_name,
            {
                "order": order,
                "form": form,
                "idempotency_key": uuid.uuid4().hex,
            },
        )

    def post(self, request, order_pk):
        order = self._order(request, order_pk)
        form = PaymentStartForm(request.POST, order=order, user=request.user)
        if form.is_valid():
            try:
                payment = initiate_payment(
                    order=order,
                    actor=request.user,
                    provider=form.cleaned_data["provider"],
                    method=form.cleaned_data["method"],
                    payer_name=form.cleaned_data.get("payer_name", ""),
                    payer_email=form.cleaned_data.get("payer_email", ""),
                    payer_phone=form.cleaned_data.get("payer_phone", ""),
                    idempotency_key=request.POST.get("idempotency_key") or None,
                )
            except (PermissionDenied, ValidationError) as exc:
                messages.error(
                    request,
                    "; ".join(getattr(exc, "messages", [str(exc)])),
                )
            else:
                messages.info(request, "Demande de paiement créée. La confirmation est en attente.")
                return redirect("payments:detail", pk=payment.pk)
        return render(
            request,
            self.template_name,
            {
                "order": order,
                "form": form,
                "idempotency_key": request.POST.get("idempotency_key") or uuid.uuid4().hex,
            },
            status=400,
        )


class CommercePaymentStartView(LoginRequiredMixin, View):
    template_name = "payments/commerce_payment_start.html"
    login_url = "core:login"

    def _order(self, request, order_pk):
        queryset = CommerceOrder.objects.select_related(
            "buyer",
            "journey",
            "journey__activity",
        ).filter(buyer=request.user)
        return get_object_or_404(queryset, pk=order_pk)

    def _ensure_payable(self, order):
        if order.status != CommerceOrderStatus.PENDING:
            raise Http404("Cette commande n’est plus en attente de paiement.")
        if order.expires_at and order.expires_at <= timezone.now():
            raise Http404("Cette commande a expiré.")
        if order.total <= 0 or order.payment_mode not in {
            PaymentMode.UPFRONT,
            PaymentMode.AFTER_APPROVAL,
            PaymentMode.LATER,
        }:
            raise Http404("Cette commande ne nécessite pas de paiement en ligne.")

    def get(self, request, order_pk):
        order = self._order(request, order_pk)
        self._ensure_payable(order)
        active_payment = order.payments.filter(
            status__in={PaymentStatus.PENDING, PaymentStatus.PROCESSING}
        ).order_by("-created_at").first()
        if active_payment:
            return redirect("payments:detail", pk=active_payment.pk)
        form = CommercePaymentStartForm(order=order, user=request.user)
        return render(
            request,
            self.template_name,
            {"order": order, "form": form, "idempotency_key": uuid.uuid4().hex},
        )

    def post(self, request, order_pk):
        order = self._order(request, order_pk)
        self._ensure_payable(order)
        form = CommercePaymentStartForm(request.POST, order=order, user=request.user)
        if form.is_valid():
            try:
                payment = initiate_commerce_payment(
                    commerce_order=order,
                    actor=request.user,
                    provider=form.cleaned_data["provider"],
                    method=form.cleaned_data["method"],
                    payer_name=form.cleaned_data.get("payer_name", ""),
                    payer_email=form.cleaned_data.get("payer_email", ""),
                    payer_phone=form.cleaned_data.get("payer_phone", ""),
                    idempotency_key=request.POST.get("idempotency_key") or None,
                )
            except (PermissionDenied, ValidationError) as exc:
                messages.error(request, "; ".join(getattr(exc, "messages", [str(exc)])))
            else:
                messages.info(request, "Demande de paiement créée. La confirmation est en attente.")
                return redirect("payments:detail", pk=payment.pk)
        return render(
            request,
            self.template_name,
            {
                "order": order,
                "form": form,
                "idempotency_key": request.POST.get("idempotency_key") or uuid.uuid4().hex,
            },
            status=400,
        )


class SandboxPaymentCompleteView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, pk):
        payment = get_object_or_404(get_payments_visible_to(request.user), pk=pk)
        try:
            complete_sandbox_payment(payment=payment, actor=request.user)
        except (PermissionDenied, ValidationError) as exc:
            messages.error(request, "; ".join(getattr(exc, "messages", [str(exc)])))
        else:
            messages.success(request, "Paiement sandbox confirmé et accès émis lorsque le parcours le prévoit.")
        return redirect("payments:detail", pk=payment.pk)


class ManualPaymentCompleteView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, pk):
        payment = get_object_or_404(get_payments_visible_to(request.user), pk=pk)
        form = ManualPaymentCompleteForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Référence de paiement invalide.")
            return redirect("payments:detail", pk=payment.pk)
        try:
            complete_manual_payment(
                payment=payment,
                actor=request.user,
                provider_reference=form.cleaned_data.get("provider_reference", ""),
            )
        except (PermissionDenied, ValidationError) as exc:
            messages.error(request, "; ".join(getattr(exc, "messages", [str(exc)])))
        else:
            messages.success(request, "Paiement manuel confirmé.")
        return redirect("payments:detail", pk=payment.pk)


class PaymentCancelView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, pk):
        payment = get_object_or_404(get_payments_visible_to(request.user), pk=pk)
        try:
            cancel_payment(payment=payment, actor=request.user)
        except (PermissionDenied, ValidationError) as exc:
            messages.error(request, "; ".join(getattr(exc, "messages", [str(exc)])))
        else:
            messages.success(request, "Tentative de paiement annulée.")
        return redirect("payments:detail", pk=payment.pk)


class PaymentRefundView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, pk):
        payment = get_object_or_404(get_payments_visible_to(request.user), pk=pk)
        form = RefundForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Demande de remboursement invalide.")
            return redirect("payments:detail", pk=payment.pk)
        try:
            refund_payment(
                payment=payment,
                actor=request.user,
                amount=payment.amount,
                reason=form.cleaned_data.get("reason", ""),
                idempotency_key=request.POST.get("idempotency_key") or None,
            )
        except (PermissionDenied, ValidationError) as exc:
            messages.error(request, "; ".join(getattr(exc, "messages", [str(exc)])))
        else:
            messages.success(request, "Remboursement confirmé.")
        return redirect("payments:detail", pk=payment.pk)