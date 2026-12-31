"""Platform work on explicitly submitted MPS contributions, never private libraries."""
import hashlib
import json

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect

from presentations.enums import Provenance, VersionStatus
from presentations.library_models import PresentationTemplateModeration
from presentations.library_services import publish_template_version
from presentations.library_views import render_demo_template_version
from presentations.models import PresentationTemplate, PresentationTemplateVersion

from .platform_web_views import PlatformView


def _submitted():
    return PresentationTemplateModeration.objects.filter(
        version__status=VersionStatus.SUBMITTED,
        version__template__provenance__in=(Provenance.USER, Provenance.SPACE),
        reviewed_at__isnull=True,
    ).select_related("version__template")


def _revision(submission, version, template):
    # Bind the review to the submitted version and its currently displayed owner facts.
    payload = [
        str(submission.pk), str(submission.submitted_by_id), submission.submitted_at.isoformat(),
        version.pk, version.version_number, version.status, version.schema_version, version.manifest,
        str(template.pk), template.name, template.description, template.provenance, template.visibility,
        str(template.owner_profile_id), str(template.owner_space_id), template.updated_at.isoformat(),
    ]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class PlatformCommunityQueueView(PlatformView):
    module = "operations"  # existing PLATFORM_MANAGE authority, no new role
    page = "operations"
    heading = "Contributions de présentation"
    template_name = "platform/community_queue.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["submissions"] = Paginator(
            _submitted().order_by("submitted_at", "pk"), 25,
        ).get_page(self.request.GET.get("page"))
        return context


class PlatformCommunityReviewView(PlatformCommunityQueueView):
    template_name = "platform/community_review.html"
    heading = "Examiner une contribution"

    def get_context_data(self, **kwargs):
        # Do not load the queue while reviewing an individual submission.
        context = PlatformView.get_context_data(self, **kwargs)
        submission = get_object_or_404(_submitted(), pk=self.kwargs["pk"])
        context.update(
            submission=submission,
            review_revision=_revision(submission, submission.version, submission.version.template),
        )
        return context

    @transaction.atomic
    def post(self, request, pk):
        submitted = get_object_or_404(_submitted(), pk=pk)
        version = PresentationTemplateVersion.objects.select_for_update().get(pk=submitted.version_id)
        template = PresentationTemplate.objects.select_for_update().get(pk=version.template_id)
        submission = get_object_or_404(_submitted().select_for_update(of=("self",)), pk=pk)
        reason = (request.POST.get("reason") or "").strip()
        revision = request.POST.get("expected_revision") or ""
        if not reason or len(reason) > 500 or request.POST.get("confirmed") != "yes":
            messages.error(request, "Confirmez la publication de la contribution et indiquez sa raison.")
            return redirect("platform_web:community-review", pk=pk)
        if revision != _revision(submission, version, template):
            messages.error(request, "La contribution a changé. Relisez-la avant de décider.")
            return redirect("platform_web:community-review", pk=pk)
        try:
            published = publish_template_version(actor=request.user, version=version, note=reason)
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
            return redirect("platform_web:community-review", pk=pk)
        messages.success(request, f"{published.template.name} a été publiée dans Communauté.")
        return redirect("platform_web:community-queue")


class PlatformCommunityPreviewView(PlatformCommunityQueueView):
    def get(self, request, pk):
        submitted = get_object_or_404(_submitted(), pk=pk)
        return render_demo_template_version(submitted.version)
