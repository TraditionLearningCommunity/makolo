"""Manual external transmission: no provider call or implied receipt."""
import json

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache

from . import t33_services
from .models import ServiceJourneyContext, ServiceSubmission, ServiceSubmissionMode, ServiceSubmissionStatus
from .participant_views import _ParticipantServiceJourneyMixin
from .selectors import service_journeys_visible_to

EXTERNAL_MODES = (
    ServiceSubmissionMode.EXTERNAL_WEB, ServiceSubmissionMode.EMAIL,
    ServiceSubmissionMode.IN_PERSON, ServiceSubmissionMode.OTHER,
)


class StaleReview(ValidationError):
    pass


class PrepareForm(forms.Form):
    version = forms.CharField(max_length=64, widget=forms.HiddenInput)
    mode = forms.ChoiceField(
        label="Mode de transmission prévu",
        choices=[("", "Choisissez le mode")] + [(mode.value, mode.label) for mode in EXTERNAL_MODES],
        widget=forms.Select(attrs={"class": "mk-input"}),
    )
    external_reference = forms.CharField(
        label="Référence externe (si connue)", required=False, max_length=240,
        widget=forms.TextInput(attrs={"class": "mk-input"}),
    )
    confirm = forms.BooleanField(label="Je souhaite préparer cette tentative.")


class DeclareForm(forms.Form):
    version = forms.CharField(max_length=64, widget=forms.HiddenInput)
    external_reference = forms.CharField(
        label="Référence externe (si connue)", required=False, max_length=240,
        widget=forms.TextInput(attrs={"class": "mk-input"}),
    )
    confirm = forms.BooleanField(label="Je confirme avoir réellement transmis le dossier au tiers.")


def require_beneficiary(actor, journey):
    if (
        journey.beneficiary_id != actor.pk
        or not service_journeys_visible_to(actor).filter(pk=journey.pk, beneficiary=actor).exists()
    ):
        raise PermissionDenied("Cette tentative n'appartient pas à votre démarche.")


def review_version(actor, context, *, submission=None):
    # Capture actual owner revisions, not a new readiness score or an
    # authorization to transmit. A stale review must be read again.
    owner = ServiceJourneyContext.objects.filter(pk=context.pk).values_list(
        "updated_at", "opportunity_revision_id", "current_outcome",
        "journey__id", "journey__status", "journey__updated_at",
        "journey__activity__updated_at",
    ).get()
    attempts = list(context.submissions.order_by("pk").values_list(
        "pk", "status", "updated_at",
    ))
    assessments = list(context.requirement_assessments.order_by("pk").values_list(
        "pk", "status", "updated_at",
    ))
    state = [
        str(actor.pk), str(context.pk), owner, attempts, assessments,
        context.outcome_events.count(),
        str(submission.pk) if submission else None,
    ]
    return salted_hmac(
        "makolo.services.participant-submission.v2",
        json.dumps(state, default=str, separators=(",", ":")), algorithm="sha256",
    ).hexdigest()


def check_version(actor, context, version, *, submission=None):
    if not constant_time_compare(version, review_version(actor, context, submission=submission)):
        raise StaleReview("La situation a changé. Relisez la démarche avant de confirmer.")


@transaction.atomic
def prepare(*, actor, context, version, mode, external_reference):
    context = (
        ServiceJourneyContext.objects.select_for_update(of=("self",))
        .select_related("journey__activity").order_by().get(pk=context.pk)
    )
    require_beneficiary(actor, context.journey)
    check_version(actor, context, version)
    if mode not in EXTERNAL_MODES:
        raise ValidationError("Mode de transmission externe non disponible.")
    return t33_services.prepare_service_submission(
        context=context, actor=actor, mode=mode, external_reference=external_reference,
    )


@transaction.atomic
def declare(*, actor, submission, version, external_reference):
    # Follow the T33 Submission -> Context lock order for outcome emission.
    submission = (
        ServiceSubmission.objects.select_for_update(of=("self",))
        .select_related("context__journey__activity").order_by().get(pk=submission.pk)
    )
    context = (
        ServiceJourneyContext.objects.select_for_update(of=("self",))
        .select_related("journey__activity").order_by().get(pk=submission.context_id)
    )
    require_beneficiary(actor, context.journey)
    check_version(actor, context, version, submission=submission)
    if submission.status != ServiceSubmissionStatus.PREPARED or submission.mode not in EXTERNAL_MODES:
        raise StaleReview("Cette tentative a changé. Relisez la démarche avant de confirmer.")
    return t33_services.submit_service_submission(
        submission=submission, actor=actor, external_reference=external_reference or None,
    )


@method_decorator(never_cache, name="dispatch")
class ParticipantSubmissionView(_ParticipantServiceJourneyMixin, View):
    template_name = "services/participant_submission.html"

    def _subject(self, request, pk, submission_pk=None):
        journey = self.participant_journey(request, pk)
        context = ServiceJourneyContext.objects.filter(journey=journey).first()
        if context is None:
            raise Http404
        submission = None
        if submission_pk is not None:
            submission = context.submissions.filter(pk=submission_pk).first()
            if submission is None or submission.mode not in EXTERNAL_MODES:
                raise Http404
        return journey, context, submission

    def _render(self, request, journey, submission, form, *, status=200):
        return render(request, self.template_name, {
            "journey": journey, "submission": submission, "form": form,
        }, status=status)

    def get(self, request, pk, submission_pk=None):
        journey, context, submission = self._subject(request, pk, submission_pk)
        initial = {"version": review_version(request.user, context, submission=submission)}
        if submission is not None:
            if submission.status != ServiceSubmissionStatus.PREPARED:
                raise Http404
            initial["external_reference"] = submission.external_reference
        form = (DeclareForm if submission else PrepareForm)(initial=initial)
        return self._render(request, journey, submission, form)

    def post(self, request, pk, submission_pk=None):
        journey, context, submission = self._subject(request, pk, submission_pk)
        form = (DeclareForm if submission else PrepareForm)(request.POST)
        status = 400
        if form.is_valid():
            fields = dict(form.cleaned_data)
            fields.pop("confirm")
            try:
                if submission is None:
                    prepare(actor=request.user, context=context, **fields)
                else:
                    declare(actor=request.user, submission=submission, **fields)
            except StaleReview as exc:
                form.add_error(None, exc)
                status = 409
            except ValidationError as exc:
                form.add_error(None, "; ".join(exc.messages))
            else:
                messages.success(request, (
                    "Transmission déclarée. Ce n'est pas un accusé de réception du tiers."
                    if submission else "Tentative préparée. Aucun dossier n'a été transmis."
                ))
                return redirect("core:participant-journey-detail", pk=journey.pk)
        journey, _, submission = self._subject(request, pk, submission_pk)
        return self._render(request, journey, submission, form, status=status)
