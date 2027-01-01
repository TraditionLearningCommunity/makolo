"""Prepare a Reward definition; never activate or redeem it."""
from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse

from authorization.constants import PermissionCode
from authorization.services import can
from recognition.models import RewardDefinition
from recognition.reward_preparation import (
    RewardPreparationForm, prepare_reward_version, reward_preparation_review,
)

from .platform_web_views import PlatformView


class PlatformRecognitionRewardPrepareView(PlatformView):
    module = "recognition_governance"
    page = "recognition_reward_prepare"
    heading = "Préparer une nouvelle version de récompense"
    template_name = "platform/recognition_reward_prepare.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not can(request.user, PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE):
            raise PermissionDenied("Autorité de préparation de récompense requise.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        source = get_object_or_404(RewardDefinition, pk=self.kwargs["pk"])
        review = reward_preparation_review(actor=self.request.user, source=source)
        context.update(source=source, review=review,
                       form=kwargs.get("form") or RewardPreparationForm.from_reward(source))
        return context

    def post(self, request, *args, **kwargs):
        form = RewardPreparationForm(request.POST)
        permitted = set(form.fields) | {"csrfmiddlewaretoken", "confirmation", "reason", "confirm"}
        if set(request.POST) - permitted or request.POST.get("confirm") != "1" or not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form,
                error_message="Vérifiez les conditions explicites et la confirmation."), status=400)
        try:
            draft = prepare_reward_version(
                actor=request.user, source_id=self.kwargs["pk"], values=form.cleaned_data,
                confirmation=request.POST.get("confirmation", ""), reason=request.POST.get("reason", ""),
            )
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(form=form, error_message="; ".join(exc.messages)),
                                           status=409)
        messages.success(request, "Nouvelle version préparée et inactive. Aucune mise à disposition.")
        return redirect(reverse("platform_web:recognition") + "?" +
                        urlencode({"reward_q": str(draft.pk)}))
