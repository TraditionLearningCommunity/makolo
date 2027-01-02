from urllib.parse import urlencode
from uuid import uuid4

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import FormView

from activities.forms import PersonalOccurrenceTimingForm
from activities.models import OccurrenceStatus
from activities.space_occurrence import prepare_space_occurrence
from .space_occurrence_context import scoped_space_occurrence_activity
from .space_web_views import SpaceWebMixin


class SpaceOccurrenceContext(SpaceWebMixin):
    space_nav_key = "work"
    space_page_title = "Dates"

    def get_activity(self):
        if not hasattr(self, "_date_activity"):
            self._date_activity = scoped_space_occurrence_activity(self.request.user, self.space,
                self.kwargs["activity_id"], self.selected_responsibility["key"])
        return self._date_activity

    def url(self, name, activity, **extra):
        return reverse("organizations:" + name, kwargs={"slug": self.space.slug,
            "activity_id": activity.pk, **extra}) + "?" + urlencode({
                "responsibility": self.selected_responsibility["key"]})

    def common(self, context, activity):
        is_programme = self.space.archetype == "education"
        if is_programme:
            kind = "space-work-depth-g2"
        elif self.space.archetype in {"creative", "media"}:
            kind = "space-work-depth-g4"
        else:
            kind = "space-work-depth"
        context.update(activity=activity, is_programme=is_programme,
            collection_url=self.url("space-work-occurrences", activity),
            owner_url=reverse("organizations:"+kind, kwargs={"slug": self.space.slug, "kind":"activity",
                "owner_id": activity.pk})+"?"+urlencode({"responsibility":self.selected_responsibility["key"]}))
        return context


class SpaceOccurrenceCollectionWeb(SpaceOccurrenceContext):
    template_name = "organizations/space/work_occurrence_dates.html"

    def get_context_data(self, **kwargs):
        activity = self.get_activity()
        rows = activity.occurrences.filter(schedule__isnull=True,
            status__in=[OccurrenceStatus.DRAFT, OccurrenceStatus.CANCELLED])
        page = Paginator(rows, 20).get_page(self.request.GET.get("page"))
        context = self.common(super().get_context_data(**kwargs), activity)
        context.update(page_obj=page, date_rows=[
            {"occurrence": row, "url": self.url("space-work-occurrence-draft", activity, pk=row.pk)
                if row.status == OccurrenceStatus.DRAFT else None} for row in page],
            new_url=self.url("space-work-occurrence-new", activity),
            page_query=urlencode({"responsibility":self.selected_responsibility["key"]}))
        return context


class SpaceOccurrenceFormWeb(SpaceOccurrenceContext, FormView):
    template_name = "organizations/space/work_occurrence_form.html"
    form_class = PersonalOccurrenceTimingForm

    def get_occurrence(self):
        pk = self.kwargs.get("pk")
        return get_object_or_404(self.get_activity().occurrences, pk=pk,
            schedule__isnull=True, status=OccurrenceStatus.DRAFT) if pk else None

    def get_initial(self):
        occurrence = self.get_occurrence()
        return {key: getattr(occurrence,key) for key in self.form_class.base_fields} if occurrence else {}

    def get_context_data(self, **kwargs):
        context = self.common(super().get_context_data(**kwargs), self.get_activity())
        context.update(occurrence=self.get_occurrence(),
            creation_ref=self.request.POST.get("creation_ref") or uuid4())
        return context

    def post(self, request, *args, **kwargs):
        if request.POST.get("action") == "cancel":
            activity = self.get_activity()
            if not kwargs.get("pk"):
                raise PermissionDenied
            try:
                prepare_space_occurrence(actor=request.user, space=self.space, activity_id=activity.pk,
                    occurrence_id=kwargs["pk"], action="cancel")
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
            else:
                messages.success(request, "Date annulée.")
            return redirect(self.url("space-work-occurrences", activity))
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        activity = self.get_activity()
        try:
            prepare_space_occurrence(actor=self.request.user, space=self.space, activity_id=activity.pk,
                action="reschedule" if self.kwargs.get("pk") else "create",
                occurrence_id=self.kwargs.get("pk"), creation_ref=self.request.POST.get("creation_ref"),
                **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, "; ".join(exc.messages))
            return self.form_invalid(form)
        messages.success(self.request, "Brouillon de date enregistré.")
        return redirect(self.url("space-work-occurrences", activity))
