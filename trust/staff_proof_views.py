from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.utils.decorators import method_decorator
from django.views.generic import TemplateView

from authorization.constants import PermissionCode
from authorization.services import can
from core.platform_presentation import platform_modules_for

from .models import Proof, ProofStatus
from .proof_review import proof_revocation_revision, revoke_reviewed_proof


def _require_reviewer(user):
    if not user.is_authenticated or not can(user, PermissionCode.PLATFORM_TRUST_REVIEW):
        raise PermissionDenied("Autorité Trust plateforme requise.")


def _queue_filters(params):
    status = params.get("status", "")
    if status not in ProofStatus.values:
        status = ""
    query = (params.get("q") or "").strip()[:100]
    return {"status": status, "q": query}


def _queue_destination(params):
    filters = _queue_filters(params)
    try:
        page = max(1, int(params.get("page", 1)))
    except (ValueError, TypeError):
        page = 1
    return filters, page, f"{reverse('trust:staff-proof-queue')}?{urlencode({**filters, 'page': page})}"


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
class StaffProofRevokeView(LoginRequiredMixin, TemplateView):
    login_url = "core:login"
    template_name = "trust/staff_proof_revoke.html"

    def get_context_data(self, **kwargs):
        _require_reviewer(self.request.user)
        context = super().get_context_data(**kwargs)
        proof = get_object_or_404(
            Proof.objects.select_related("journey__activity").only(
                "id", "status", "proof_type", "issued_at", "revoked_at", "updated_at",
                "subject_profile_id", "journey_id", "occurrence_id", "is_public",
                "journey__activity__title",
            ),
            pk=self.kwargs["proof_id"],
        )
        params = self.request.POST if self.request.method == "POST" else self.request.GET
        filters, page, destination = _queue_destination(params)
        context.update(
            platform_modules=platform_modules_for(self.request.user),
            platform_page="trust",
            platform_heading="Examiner une révocation d’attestation",
            proof=proof,
            proof_filters=filters,
            proof_page=page,
            queue_destination=destination,
            revision=proof_revocation_revision(actor=self.request.user, proof=proof)
                if proof.status == ProofStatus.ACTIVE else None,
            error_message=kwargs.get("error_message", ""),
        )
        return context

    def post(self, request, proof_id):
        # Authorization precedes all proof reads, including error responses.
        _require_reviewer(request.user)
        reason = (request.POST.get("reason") or "").strip()
        revision = (request.POST.get("expected_revision") or "").strip()
        permitted = {"csrfmiddlewaretoken", "reason", "confirmed", "expected_revision", "q", "status", "page"}
        if (set(request.POST) - permitted or request.POST.get("confirmed") != "yes" or not revision or not reason
                or len(reason) > Proof._meta.get_field("revoke_reason").max_length):
            return self.render_to_response(self.get_context_data(
                error_message="Relisez l’attestation, indiquez la raison et confirmez la révocation."
            ), status=400)
        try:
            revoke_reviewed_proof(actor=request.user, proof_id=proof_id, reason=reason,
                                  expected_revision=revision, confirmed=True)
        except Proof.DoesNotExist as exc:
            raise Http404 from exc
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(
                error_message=" ".join(exc.messages)
            ), status=409)
        messages.success(request, "Attestation révoquée ; son historique reste vérifiable.")
        return redirect(_queue_destination(request.POST)[2])
