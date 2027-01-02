"""A new, inactive draft from an immutable Recognition policy."""
from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse

from authorization.constants import PermissionCode
from authorization.services import can
from recognition.governance_services import (
    PREPARABLE_POLICY_STATUSES, policy_draft_preparation_review, prepare_policy_draft,
)
from recognition.models import RecognitionPolicy

from .platform_web_views import PlatformView


class PlatformRecognitionPrepareView(PlatformView):
    module = "recognition_governance"
    page = "recognition_prepare"
    heading = "Préparer une nouvelle version de politique"
    template_name = "platform/recognition_prepare.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not can(request.user, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE):
            raise PermissionDenied("Autorité de préparation Recognition requise.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        source = get_object_or_404(RecognitionPolicy.objects.filter(
            status__in=PREPARABLE_POLICY_STATUSES
        ), pk=self.kwargs["pk"])
        try:
            review = policy_draft_preparation_review(actor=self.request.user, source=source)
        except ValidationError as exc:
            context.update(source=source, error_message="; ".join(exc.messages), review=None)
        else:
            context.update(source=source, review=review)
        return context

    def post(self, request, *args, **kwargs):
        # As on GET, the source must be a published or historical policy.
        context = self.get_context_data()
        if request.POST.get("confirm") != "1" or not context.get("review"):
            return self.render_to_response({**context, "error_message": "Confirmation explicite requise."},
                                           status=400)
        try:
            draft = prepare_policy_draft(
                actor=request.user, source_id=self.kwargs["pk"],
                confirmation=request.POST.get("confirmation", ""),
                reason=request.POST.get("reason", ""),
            )
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(error_message="; ".join(exc.messages)),
                                           status=409)
        messages.success(request, f"Brouillon {draft.version_key} préparé. Aucune publication.")
        return redirect(reverse("platform_web:recognition") + "?" + urlencode({"policy_q": draft.version_key}))
