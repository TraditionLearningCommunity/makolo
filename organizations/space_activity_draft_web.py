from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.urls import reverse
from django.views.generic import FormView

from activities.forms import PersonalActivityDraftForm
from activities.models import ActivityStatus
from activities.space_activity_draft import StaleActivityDraft, prepare_space_activity_draft
from .space_activity_draft_context import scoped_space_activity_draft
from .space_web_views import SpaceWebMixin


class SpaceActivityDraftWeb(SpaceWebMixin, FormView):
    template_name = "organizations/space/work_activity_draft.html"
    form_class = PersonalActivityDraftForm
    space_nav_key = "work"
    space_page_title = "Préparer l’activité"

    def get_activity(self):
        if not hasattr(self, "_draft_activity"):
            self._draft_activity = scoped_space_activity_draft(self.request.user, self.space,
                self.kwargs["activity_id"], self.selected_responsibility["key"])
        return self._draft_activity

    def owner_url(self, activity):
        if self.space.archetype == "commerce":
            name = "space-work-depth-g3"
        elif self.space.archetype == "education":
            name = "space-work-depth-g2"
        elif self.space.archetype in {"creative", "media"}:
            name = "space-work-depth-g4"
        else:
            name = "space-work-depth"
        return reverse("organizations:"+name, kwargs={"slug":self.space.slug,"kind":"activity",
            "owner_id":activity.pk})+"?"+urlencode({"responsibility":self.selected_responsibility["key"]})

    def draft_url(self, activity):
        return reverse("organizations:space-work-activity-draft", kwargs={"slug":self.space.slug,
            "activity_id":activity.pk})+"?"+urlencode({"responsibility":self.selected_responsibility["key"]})

    def get_initial(self):
        activity = self.get_activity()
        return {key:getattr(activity,key) for key in self.form_class.base_fields}

    def get_context_data(self, **kwargs):
        activity = self.get_activity()
        return super().get_context_data(activity=activity, editable=activity.status==ActivityStatus.DRAFT,
            owner_url=self.owner_url(activity), revision=activity.updated_at.isoformat(),
            visibility_label=activity.get_visibility_display(), **kwargs)

    def post(self, request, *args, **kwargs):
        action = request.POST.get("action","edit")
        if action == "publish":
            activity = self.get_activity()
            if request.POST.get("confirm") != "yes":
                messages.error(request,"Confirmez explicitement la publication.")
                return redirect(self.draft_url(activity))
            try:
                updated = prepare_space_activity_draft(actor=request.user,space=self.space,
                    activity_id=activity.pk,action="publish",revision=request.POST.get("revision"))
            except StaleActivityDraft:
                messages.error(request,"Cette activité a changé. Retrouvez son état avant de confirmer.")
                return redirect(self.draft_url(activity))
            except ValidationError as exc:
                messages.error(request,"; ".join(exc.messages))
                return redirect(self.draft_url(activity))
            messages.success(request,"Activité publiée. Les dates et les offres restent distinctes.")
            return redirect(self.owner_url(updated))
        if action != "edit":
            from django.http import HttpResponseBadRequest
            return HttpResponseBadRequest("Action non prise en charge.")
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        activity = self.get_activity()
        try:
            updated = prepare_space_activity_draft(actor=self.request.user, space=self.space,
                activity_id=activity.pk,action="edit",revision=self.request.POST.get("revision"),
                **form.cleaned_data)
        except StaleActivityDraft:
            messages.error(self.request,"Cette activité a changé. Retrouvez son état avant de modifier.")
            return redirect(self.draft_url(activity))
        except ValidationError as exc:
            form.add_error(None,"; ".join(exc.messages))
            return self.form_invalid(form)
        messages.success(self.request,"Brouillon enregistré.")
        return redirect(self.draft_url(updated))
