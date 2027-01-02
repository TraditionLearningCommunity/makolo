"""Recognition draft editing through the owner service, never activation."""
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone

from authorization.constants import PermissionCode
from authorization.services import can
from recognition.draft_edit_forms import DraftPolicyForm, DraftRuleForm, DraftRuleCopyForm, DraftPolicyScheduleForm
from recognition.draft_edit_services import (draft_edit_review, edit_policy_draft, copy_draft_rule, rule_copy_confirmation,
    remove_draft_rule, rule_removal_confirmation, schedule_confirmation_for_review, edit_policy_requested_start)
from recognition.models import PolicyStatus, RecognitionPolicy

from .platform_web_views import PlatformView


class PlatformRecognitionEditView(PlatformView):
    module = "recognition_governance"
    page = "recognition_edit"
    heading = "Modifier le brouillon Recognition"
    template_name = "platform/recognition_edit.html"
    editable_statuses = (PolicyStatus.DRAFT, PolicyStatus.SIMULATED)

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not can(request.user, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE):
            raise PermissionDenied("Autorité de préparation Recognition requise.")
        return super().dispatch(request, *args, **kwargs)

    def _targets(self):
        policy = get_object_or_404(RecognitionPolicy.objects.filter(status__in=self.editable_statuses),
                                   pk=self.kwargs["pk"])
        rule = None
        if self.kwargs.get("rule_pk"):
            rule = get_object_or_404(policy.rules, pk=self.kwargs["rule_pk"])
        return policy, rule

    @staticmethod
    def _form(policy, rule, data=None):
        if rule is not None:
            return DraftRuleForm(data=data, instance=rule)
        return DraftPolicyForm(data=data, instance=policy)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        policy, rule = self._targets()
        review = draft_edit_review(actor=self.request.user, policy=policy, rule=rule, allow_simulated=True)
        context.update(policy=policy, rule=rule,
            form=kwargs.get("form") or self._form(policy, rule),
            confirmation=review["confirmation"], simulation_current=review["simulation_current"])
        if rule is None:
            context.update(schedule_form=kwargs.get("schedule_form") or DraftPolicyScheduleForm(),
                schedule_confirmation=schedule_confirmation_for_review(review), schedule_timezone=timezone.get_current_timezone_name())
            context["rules"] = Paginator(policy.rules.order_by("priority", "code", "pk"), 40).get_page(
                self.request.GET.get("rule_page"))
        return context

    def post(self, request, *args, **kwargs):
        policy, rule = self._targets()
        if request.POST.get("action") == "requested_start" and rule is None:
            return self._edit_requested_start(request, policy)
        form = self._form(policy, rule, data=request.POST)
        if request.POST.get("confirm") != "1" or not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form,
                error_message="Vérifiez les champs et la confirmation."), status=400)
        # No undeclared POST controls enter the owner service.
        permitted = set(form.fields) | {"csrfmiddlewaretoken", "confirm", "reason", "confirmation"}
        if set(request.POST) - permitted:
            return self.render_to_response(self.get_context_data(form=form,
                error_message="Champs d’édition non admis."), status=400)
        try:
            edited = edit_policy_draft(actor=request.user, policy_id=policy.pk, rule_id=rule.pk if rule else None,
                values=form.cleaned_data, confirmation=request.POST.get("confirmation", ""),
                reason=request.POST.get("reason", ""))
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(form=form, error_message="; ".join(exc.messages)),
                                           status=409)
        messages.success(request, "Brouillon modifié. Une simulation et une décision séparées restent nécessaires.")
        return redirect("platform_web:recognition-edit", pk=edited.pk)

    def _edit_requested_start(self, request, policy):
        form = DraftPolicyScheduleForm(request.POST)
        permitted = set(form.fields) | {"csrfmiddlewaretoken", "action", "schedule_confirm",
            "schedule_reason", "schedule_confirmation"}
        if (set(request.POST) - permitted or request.POST.get("schedule_confirm") != "1"
                or not form.is_valid()):
            return self.render_to_response(self.get_context_data(schedule_form=form,
                error_message="Vérifiez la date souhaitée et sa confirmation."), status=400)
        try:
            edit_policy_requested_start(actor=request.user, policy_id=policy.pk,
                effective_from=form.cleaned_data["effective_from"], confirmation=request.POST.get("schedule_confirmation", ""),
                reason=request.POST.get("schedule_reason", ""))
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(schedule_form=form,
                error_message="; ".join(exc.messages)), status=409)
        messages.success(request, "Date souhaitée enregistrée. Simulez de nouveau avant toute publication.")
        return redirect("platform_web:recognition-edit", pk=policy.pk)


class PlatformRecognitionRuleCopyView(PlatformRecognitionEditView):
    editable_statuses = (PolicyStatus.DRAFT,)
    heading = "Préparer une règle à partir d’une règle du brouillon"
    template_name = "platform/recognition_rule_copy.html"

    def get_context_data(self, **kwargs):
        context = PlatformView.get_context_data(self, **kwargs)
        policy, source = self._targets()
        context.update(policy=policy, rule=source,
                       form=kwargs.get("form") or DraftRuleCopyForm(initial={"name": source.name}),
                       confirmation=rule_copy_confirmation(actor=self.request.user, policy=policy, rule=source))
        return context

    def post(self, request, *args, **kwargs):
        policy, source = self._targets()
        form = DraftRuleCopyForm(request.POST)
        permitted = set(form.fields) | {"csrfmiddlewaretoken", "confirm", "reason", "confirmation"}
        if (set(request.POST) - permitted or request.POST.get("confirm") != "1" or not form.is_valid()):
            return self.render_to_response(self.get_context_data(form=form,
                error_message="Vérifiez les champs et la confirmation."), status=400)
        try:
            copy = copy_draft_rule(actor=request.user, policy_id=policy.pk, source_rule_id=source.pk,
                                   **form.cleaned_data, confirmation=request.POST.get("confirmation", ""),
                                   reason=request.POST.get("reason", ""))
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(form=form, error_message="; ".join(exc.messages)),
                                           status=409)
        messages.success(request, "Règle préparée et désactivée. Vérifiez-la avant toute activation, simulation ou publication.")
        return redirect("platform_web:recognition-rule-edit", pk=policy.pk, rule_pk=copy.pk)


class PlatformRecognitionRuleRemovalView(PlatformRecognitionEditView):
    editable_statuses = (PolicyStatus.DRAFT,)
    heading = "Retirer une règle du brouillon"
    template_name = "platform/recognition_rule_remove.html"

    def get_context_data(self, **kwargs):
        context = PlatformView.get_context_data(self, **kwargs)
        policy, rule = self._targets()
        context.update(policy=policy, rule=rule,
                       confirmation=rule_removal_confirmation(actor=self.request.user, policy=policy, rule=rule))
        return context

    def post(self, request, *args, **kwargs):
        policy, rule = self._targets()
        permitted = {"csrfmiddlewaretoken", "confirm", "reason", "confirmation"}
        if set(request.POST) - permitted or request.POST.get("confirm") != "1":
            return self.render_to_response(self.get_context_data(
                error_message="Vérifiez la confirmation."), status=400)
        try:
            removed_from = remove_draft_rule(actor=request.user, policy_id=policy.pk, rule_id=rule.pk,
                confirmation=request.POST.get("confirmation", ""), reason=request.POST.get("reason", ""))
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(error_message="; ".join(exc.messages)),
                                           status=409)
        messages.success(request, "Règle retirée du brouillon. La politique en vigueur n’a pas changé.")
        return redirect("platform_web:recognition-edit", pk=removed_from.pk)
