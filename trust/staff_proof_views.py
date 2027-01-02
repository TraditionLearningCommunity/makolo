from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.utils.decorators import method_decorator
from django.views.generic import TemplateView, View

from authorization.constants import PermissionCode
from authorization.services import can
from core.platform_presentation import platform_modules_for

from .models import Proof, ProofStatus
from .services import revoke_proof


def _require_reviewer(user):
    if not user.is_authenticated or not can(user, PermissionCode.PLATFORM_TRUST_REVIEW):
        raise PermissionDenied("Autorité Trust plateforme requise.")


def _queue_filters(params):
    status = params.get("status", "")
    if status not in ProofStatus.values:
        status = ""
    query = (params.get("q") or "").strip()[:100]
    return {"status": status, "q": query}


def _queue_return(params):
    filters = _queue_filters(params)
    try:
        page = max(1, int(params.get("page", 1)))
    except (ValueError, TypeError):
        page = 1
    return redirect(f"{reverse('trust:staff-proof-queue')}?{urlencode({**filters, 'page': page})}")


@method_decorator(never_cache, name="dispatch")
class StaffProofQueueView(LoginRequiredMixin, TemplateView):
    template_name = "trust/staff_proof_queue.html"
    login_url = "core:login"

    def get_context_data(self, **kwargs):
        _require_reviewer(self.request.user)
        context = super().get_context_data(**kwargs)
        filters = _queue_filters(self.request.GET)
        # Only the activity title and status already visible in this owner queue.
        proofs = Proof.objects.select_related("journey__activity").order_by("-issued_at", "pk")
        if filters["status"]:
            proofs = proofs.filter(status=filters["status"])
        if filters["q"]:
            proofs = proofs.filter(journey__activity__title__icontains=filters["q"])
        context.update(
            platform_modules=platform_modules_for(self.request.user),
            platform_page="trust",
            platform_heading="Preuves et attestations",
            proof_filters=filters,
            proof_statuses=ProofStatus.choices,
            page_obj=Paginator(proofs, 40).get_page(self.request.GET.get("page")),
        )
        return context


@method_decorator(never_cache, name="dispatch")
class StaffProofRevokeView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, proof_id):
        _require_reviewer(request.user)
        proof = get_object_or_404(Proof, pk=proof_id)
        reason = (request.POST.get("reason") or "").strip()
        if not reason:
            messages.error(request, "Une raison de révocation est requise.")
            return _queue_return(request.POST)
        try:
            revoke_proof(proof=proof, actor=request.user, reason=reason)
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, "; ".join(getattr(exc, "messages", [str(exc)])))
        else:
            messages.success(request, "Attestation révoquée ; son historique reste vérifiable.")
        return _queue_return(request.POST)
