"""Makolo Platform presentation for Trust cases. Trust owns every transition.

Platform never reads evidence files, impersonates participants or persists a
parallel case. A human reviewer confirms a current owner-state before mutation.
"""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models.fields.json import KeyTextTransform
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import TemplateView

from authorization.constants import PermissionCode
from authorization.services import can
from operations.services import audit_action
from operations.selectors import get_operations_audit_logs
from trust.forms import DisputeStaffForm, ReportStaffForm, VerificationDecisionForm
from trust.models import (
    Dispute, DisputeStatus, Report, ReportStatus, VerificationClaim, VerificationStatus,
)
from trust.services import (
    close_dispute, decide_dispute, decide_verification, open_dispute,
    request_dispute_information, resolve_report, revoke_verification,
    start_verification_review, triage_report,
)
from core.platform_presentation import platform_modules_for


CASE_TYPES = {
    "verification": (VerificationClaim, VerificationDecisionForm, "Vérification"),
    "report": (Report, ReportStaffForm, "Signalement"),
    "dispute": (Dispute, DisputeStaffForm, "Litige"),
}
CONSEQUENCES = {
    "verification": (
        ("review", "Ouvre l’examen sans accorder la vérification."),
        ("verify", "Établit le résultat de la vérification."),
        ("reject", "La demande n’aboutit pas à une vérification."),
        ("revoke", "Retire la vérification existante."),
    ),
    "report": (
        ("triage", "Enregistre le tri du signalement."),
        ("investigate", "Ouvre l’examen du problème."),
        ("resolve", "Enregistre une résolution finale."),
        ("dismiss", "Termine le signalement sans suite."),
        ("dispute", "Ouvre un litige lié au signalement, sans changer son état."),
    ),
    "dispute": (
        ("request_info", "Place le litige en attente d’information."),
        ("decide", "Enregistre la décision et la mesure demandée ; aucun remboursement n’est exécuté ici."),
        ("close", "Clôture le litige après sa décision."),
    ),
}


def _available_case_actions(case_type, case, actor, related_dispute):
    """Display the owner's current transitions, not a replacement authorization.

    POST still revalidates the current row and calls the owner service; this
    presentation also omits repeated decisions already rejected by Platform.
    """
    state = case.status
    if case_type == "verification":
        if state == VerificationStatus.VERIFIED:
            return {"revoke"}
        if actor.pk in {case.requested_by_id, case.subject_profile_id}:
            return set()
        if state == VerificationStatus.REQUESTED:
            return {"review", "verify", "reject"}
        if state == VerificationStatus.UNDER_REVIEW:
            return {"verify", "reject"}
        return set()
    if case_type == "report":
        actions = set()
        if state not in {ReportStatus.RESOLVED, ReportStatus.DISMISSED}:
            actions = {"triage", "investigate", "resolve", "dismiss"}
            if state == ReportStatus.TRIAGED:
                actions.discard("triage")
            elif state == ReportStatus.INVESTIGATING:
                actions.discard("investigate")
        if related_dispute is None and (case.space_id or (case.activity_id and case.activity.space_id)):
            actions.add("dispute")
        return actions
    if state == DisputeStatus.CLOSED:
        return set()
    if state == DisputeStatus.DECIDED:
        return {"close"}
    if state == DisputeStatus.AWAITING_INFORMATION:
        return {"decide"}
    return {"request_info", "decide"}


def _trust_decision_history(*, actor, case_type, case_id, page):
    """Only recorded Platform actions on this already-authorized exact dossier.

    Trust review alone does not confer Operations journal authority. Do not
    read unrestricted JSON, private case notes, reasons, evidence or links.
    """
    if not (can(actor, PermissionCode.PLATFORM_TRUST_REVIEW)
            and can(actor, PermissionCode.PLATFORM_MANAGE)):
        return None
    _, form_type, _ = CASE_TYPES[case_type]
    action_labels = {
        f"platform.trust.{case_type}.{code}": label
        for code, label in form_type.base_fields["action"].choices
    }
    status_labels = dict({
        "verification": VerificationStatus, "report": ReportStatus, "dispute": DisputeStatus,
    }[case_type].choices)
    queryset = (
        get_operations_audit_logs(actor).filter(
            target_type=f"trust_{case_type}", target_id=str(case_id),
            action__in=action_labels,
        )
        .annotate(before_status=KeyTextTransform("status", "before"),
                  after_status=KeyTextTransform("status", "after"))
        .order_by("-created_at", "-pk")
        .values("id", "action", "created_at", "actor__username", "before_status", "after_status")
    )
    result = Paginator(queryset, 30).get_page(page)
    result.object_list = [
        {
            "id": row["id"], "action": action_labels[row["action"]],
            "date": row["created_at"], "actor": row["actor__username"],
            "before": status_labels.get(str(row["before_status"])),
            "after": status_labels.get(str(row["after_status"])),
        }
        for row in result
    ]
    return result


class PlatformTrustCaseView(LoginRequiredMixin, TemplateView):
    login_url = "core:login"
    template_name = "platform/trust_case.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not can(request.user, PermissionCode.PLATFORM_TRUST_REVIEW):
            raise PermissionDenied("Permission Platform Trust Review requise.")
        self.case_type = kwargs["case_type"]
        if self.case_type not in CASE_TYPES:
            raise Http404
        response = super().dispatch(request, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def _case(self, lock=False):
        model = CASE_TYPES[self.case_type][0]
        queryset = model.objects.all()
        if self.case_type == "dispute":
            if not lock:
                return get_object_or_404(queryset.select_related("report"), pk=self.kwargs["pk"])
            # Evidence is owned by the linked Report, not a second Dispute attachment.
            # Report -> Dispute matches open_dispute's lock order and serialises upload.
            reference = get_object_or_404(queryset.only("pk", "report_id"), pk=self.kwargs["pk"])
            report = None
            if reference.report_id:
                report = get_object_or_404(Report.objects.select_for_update(of=("self",)), pk=reference.report_id)
            obj = get_object_or_404(queryset.select_for_update(of=("self",)), pk=reference.pk)
            if obj.report_id != reference.report_id:
                raise Http404("Le dossier lié au litige a changé.")
            if report is not None:
                obj.report = report
            return obj
        return get_object_or_404(queryset.select_for_update() if lock else queryset, pk=self.kwargs["pk"])

    def _version_token(self, obj):
        token = obj.updated_at.isoformat()
        if self.case_type == "dispute" and obj.report_id:
            token += "|" + obj.report.updated_at.isoformat()
        return token

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        obj = self._case()
        model, form_type, label = CASE_TYPES[self.case_type]
        related_dispute = getattr(obj, "dispute", None) if self.case_type == "report" else None
        available = _available_case_actions(self.case_type, obj, self.request.user, related_dispute)
        form = kwargs.get("decision_form", form_type())
        choices = [(code, name) for code, name in form.fields["action"].choices if code in available]
        form.fields["action"].choices = choices
        labels = dict(choices)
        context.update(
            platform_modules=platform_modules_for(self.request.user),
            platform_page="trust",
            platform_heading=label,
            case=obj,
            case_type=self.case_type,
            case_status=obj.get_status_display(),
            version_token=self._version_token(obj),
            consequences=tuple((labels[code], description) for code, description in
                               CONSEQUENCES[self.case_type] if code in labels),
            decision_form=form,
            can_decide=bool(choices),
            related_dispute=related_dispute,
            related_report_id=obj.report_id if self.case_type == "dispute" else None,
            error_message=kwargs.get("error_message", ""),
        )
        # Evidence is strictly a protected owner deep-link: no filenames,
        # file storage paths, previews or content in this projection.
        if self.case_type in ("verification", "report"):
            page = Paginator(obj.evidence.order_by("created_at", "pk").values_list("pk", flat=True), 30).get_page(
                self.request.GET.get("evidence_page"),
            )
            context["has_evidence_parent"] = True
            context["evidence_page"] = page
            context["evidence_ids"] = list(page.object_list)
        history = _trust_decision_history(
            actor=self.request.user, case_type=self.case_type, case_id=obj.pk,
            page=self.request.GET.get("history_page"),
        )
        if history is not None:
            context["trust_history"] = history
            context["can_read_trust_history"] = True
        return context

    def post(self, request, *args, **kwargs):
        form_type = CASE_TYPES[self.case_type][1]
        form = form_type(request.POST)
        reason = (request.POST.get("reason") or "").strip()
        if not form.is_valid() or len(reason) < 5 or len(reason) > 2000 or request.POST.get("confirm") != "1":
            return self.render_to_response(
                self.get_context_data(decision_form=form, error_message=(
                    "Choisissez une décision, précisez un motif (5 à 2000 caractères) "
                    "et confirmez ses conséquences."
                )), status=400,
            )
        data = form.cleaned_data
        action = data["action"]
        if self.case_type == "verification" and action in {"verify", "reject", "revoke"} and not data["reason_code"]:
            return self.render_to_response(self.get_context_data(
                decision_form=form, error_message="Un code de motif Trust est obligatoire pour cette décision."
            ), status=400)
        if self.case_type == "report" and action in {"resolve", "dismiss"} and not data["resolution_code"]:
            return self.render_to_response(self.get_context_data(
                decision_form=form, error_message="Un code de résolution est obligatoire."
            ), status=400)
        if self.case_type == "dispute" and action == "decide" and (not data["decision_code"] or not data["decision_summary"]):
            return self.render_to_response(self.get_context_data(
                decision_form=form, error_message="La décision exige un code et un résumé."
            ), status=400)
        with transaction.atomic():
            current = self._case(lock=True)
            if not can(request.user, PermissionCode.PLATFORM_TRUST_REVIEW):
                raise PermissionDenied("Permission Trust révoquée.")
            if self._version_token(current) != request.POST.get("version_token"):
                return self.render_to_response(self.get_context_data(
                    decision_form=form, error_message="Ce dossier a changé. Actualisez-le avant de décider."
                ), status=409)
            before = current.status
            before_version = current.updated_at
            # Owner services are idempotent in isolation; Platform must not
            # present a repeated submission as a new audited decision.
            already_done = (
                (self.case_type == "verification" and (
                    (action == "review" and before == "under_review") or
                    (action == "verify" and before == "verified") or
                    (action == "reject" and before == "rejected") or
                    (action == "revoke" and before == "revoked")
                )) or
                (self.case_type == "report" and (
                    (action == "triage" and before == "triaged") or
                    (action == "investigate" and before == "investigating") or
                    (action == "resolve" and before == "resolved") or
                    (action == "dismiss" and before == "dismissed") or
                    (action == "dispute" and Dispute.objects.filter(report=current).exists())
                )) or
                (self.case_type == "dispute" and (
                    (action == "request_info" and before == "awaiting_information") or
                    (action == "decide" and before == "decided") or
                    (action == "close" and before == "closed")
                ))
            )
            if already_done:
                return self.render_to_response(self.get_context_data(
                    decision_form=form, error_message="Cette action a déjà été appliquée. Aucune nouvelle décision n'a été enregistrée."
                ), status=409)
            try:
                outcome = self._apply(current, action, data, request.user)
            except ValidationError as exc:
                detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
                return self.render_to_response(self.get_context_data(
                    decision_form=form, error_message=str(detail)
                ), status=409)
            current.refresh_from_db()
            # A terminal report triage is an owner-authorized no-op, not a
            # new decision. A distinct returned owner object (e.g. opening a
            # Dispute) remains meaningful even when the original case is unchanged.
            if (type(outcome) is type(current) and outcome.pk == current.pk
                    and current.status == before and current.updated_at == before_version):
                return self.render_to_response(self.get_context_data(
                    decision_form=form,
                    error_message="Le dossier n'a pas changé. Aucune nouvelle décision n'a été enregistrée."
                ), status=409)
            audit_action(
                actor=request.user,
                action=f"platform.trust.{self.case_type}.{action}",
                target_type=f"trust_{self.case_type}", target_id=current.pk,
                summary=f"Décision Trust {action} sur {self.case_type}",
                before={"status": before},
                after={"status": current.status, "related_id": str(outcome.pk) if outcome.pk != current.pk else None},
                metadata={"reason": reason},
            )
        if self.case_type == "report" and isinstance(outcome, Dispute):
            messages.success(request, "Litige ouvert. Le signalement reste accessible dans son dossier.")
            return redirect("platform_web:trust-case", case_type="dispute", pk=outcome.pk)
        messages.success(request, f"Décision enregistrée. État du dossier : {current.get_status_display()}.")
        return redirect(request.path)

    def _apply(self, obj, action, data, actor):
        if self.case_type == "verification":
            if action == "review":
                return start_verification_review(claim=obj, actor=actor)
            if action in {"verify", "reject"}:
                return decide_verification(
                    claim=obj, actor=actor, verified=action == "verify",
                    reason_code=data["reason_code"], private_note=data["private_note"],
                    valid_until=data["valid_until"] if action == "verify" else None,
                )
            return revoke_verification(
                claim=obj, actor=actor, reason_code=data["reason_code"],
                private_note=data["private_note"],
            )
        if self.case_type == "report":
            if action in {"triage", "investigate"}:
                return triage_report(
                    report=obj, actor=actor, investigate=action == "investigate",
                    private_note=data["private_note"],
                )
            if action in {"resolve", "dismiss"}:
                return resolve_report(
                    report=obj, actor=actor, resolution_code=data["resolution_code"],
                    dismissed=action == "dismiss", private_note=data["private_note"],
                )
            return open_dispute(report=obj, actor=actor)
        if action == "request_info":
            return request_dispute_information(dispute=obj, actor=actor)
        if action == "decide":
            return decide_dispute(
                dispute=obj, actor=actor, decision_code=data["decision_code"],
                decision_summary=data["decision_summary"],
                remedy_code=data["remedy_code"] or "no_action",
                private_note=data["private_note"],
            )
        return close_dispute(dispute=obj, actor=actor)
