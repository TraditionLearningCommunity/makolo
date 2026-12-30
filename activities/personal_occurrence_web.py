from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import FormView, TemplateView

from .forms import PersonalOccurrenceTimingForm
from .models import OccurrenceStatus
from .personal_occurrence import can_prepare_personal_occurrences, prepare_personal_occurrence
from .selectors import personal_operating_activities


class PersonalOccurrenceContextMixin(LoginRequiredMixin):
    login_url = "core:login"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.activity = get_object_or_404(personal_operating_activities(request.user), pk=kwargs["activity_id"])
            if not can_prepare_personal_occurrences(request.user, self.activity):
                raise PermissionDenied("Préparation de cette date non autorisée.")
        return super().dispatch(request, *args, **kwargs)


class PersonalOccurrenceCollectionView(PersonalOccurrenceContextMixin, TemplateView):
    template_name = "activities/personal_occurrences.html"

    def get_context_data(self, **kwargs):
        rows = self.activity.occurrences.filter(schedule__isnull=True, status__in=[OccurrenceStatus.DRAFT, OccurrenceStatus.CANCELLED])
        return super().get_context_data(
            activity=self.activity, page_obj=Paginator(rows, 20).get_page(self.request.GET.get("page")),
            **kwargs,
        )


class PersonalOccurrenceFormView(PersonalOccurrenceContextMixin, FormView):
    form_class = PersonalOccurrenceTimingForm
    template_name = "activities/personal_occurrence_form.html"

    def get_occurrence(self):
        if self.kwargs.get("pk") is None:
            return None
        return get_object_or_404(self.activity.occurrences, pk=self.kwargs["pk"], schedule__isnull=True, status=OccurrenceStatus.DRAFT)

    def get_initial(self):
        occurrence = self.get_occurrence()
        if occurrence is None:
            return {}
        return {key: getattr(occurrence, key) for key in self.form_class.base_fields}

    def get_context_data(self, **kwargs):
        return super().get_context_data(activity=self.activity, occurrence=self.get_occurrence(), **kwargs)

    def post(self, request, *args, **kwargs):
        if request.POST.get("action") == "cancel":
            if kwargs.get("pk") is None:
                raise PermissionDenied("Date inaccessible.")
            try:
                prepare_personal_occurrence(actor=request.user, activity_id=self.activity.pk, occurrence_id=kwargs["pk"], action="cancel")
            except ValidationError as exc:
                form = self.get_form()
                form.add_error(None, "; ".join(exc.messages))
                return self.form_invalid(form)
            messages.success(request, "Date annulée.")
            return redirect("activities:personal-occurrences", activity_id=self.activity.pk)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        try:
            occurrence = prepare_personal_occurrence(
                actor=self.request.user, activity_id=self.activity.pk, occurrence_id=self.kwargs.get("pk"),
                action="reschedule" if self.kwargs.get("pk") else "create", **form.cleaned_data,
            )
        except ValidationError as exc:
            form.add_error(None, "; ".join(exc.messages))
            return self.form_invalid(form)
        messages.success(self.request, "Date enregistrée en brouillon.")
        return redirect("activities:personal-occurrence-draft", activity_id=self.activity.pk, pk=occurrence.pk)
