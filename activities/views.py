from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.http import Http404
from django import forms
from django.core.paginator import Paginator
from django.views.generic import FormView, TemplateView, View
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from authorization.constants import PermissionCode
from authorization.services import can
from authorization.selectors import has_direct_space_permission
from organizations.models import Organization, SpaceArchetype
from subscriptions.ux_continuation import action_subscription_handoff, is_subscription_denial

from .forms import ActivityCreateForm, PersonalActivityDraftForm
from .models import ActivityStatus
from .services import create_activity, update_personal_activity_draft
from .selectors import personal_operating_activities
from .personal_projection import personal_activity_item, personal_activity_manage_ids
from .personal_occurrence import can_prepare_personal_occurrences
from .personal_publication import (
    StalePersonalActivityDraft, can_manage_personal_generic_activity,
    publish_personal_activity_draft,
)
from commerce.personal_offer_authoring import can_prepare_personal_offers, personal_offer_activity_ids
from services.personal_provider import has_personal_service_operator_scope
from scanner.personal_contexts import personal_scanner_occurrences
from journeys.personal_requests import personal_received_requests
from access.personal_access import personal_managed_accesses
from access.personal_grant import personal_grant_scope_ids


class ActivityCreateView(LoginRequiredMixin, FormView):
    template_name = "activities/activity_form.html"
    form_class = ActivityCreateForm
    login_url = "core:login"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        if self.request.GET.get("personal") == "1":
            form.fields["organization"].queryset = Organization.objects.none()
            form.fields["organization"].widget = forms.HiddenInput()
        space = self._context_space()
        if space is not None and space.archetype == SpaceArchetype.COMMERCE:
            form.fields["organization"].queryset = Organization.objects.filter(pk=space.pk)
            form.fields["organization"].widget = forms.HiddenInput()
        return form

    def _context_space(self):
        """Contextual creation is a suggestion, never a Mandate."""
        if self.request.GET.get("personal") == "1":
            return None
        slug = (self.request.GET.get("space") or "").strip()
        if not slug:
            return None
        space = Organization.objects.filter(slug=slug).first()
        if space is None:
            return None
        if space.archetype == SpaceArchetype.COMMERCE:
            if not has_direct_space_permission(
                self.request.user, space, PermissionCode.SPACE_ACTIVITIES_MANAGE,
            ) or self.request.GET.get("responsibility", "all") != "all":
                raise Http404
            return space
        if not can(self.request.user, PermissionCode.SPACE_ACTIVITIES_MANAGE, space):
            return None
        if space.archetype not in {
            SpaceArchetype.GENERIC, SpaceArchetype.COMMUNITY,
            SpaceArchetype.CREATIVE, SpaceArchetype.MEDIA,
        }:
            return None
        return space

    def get_initial(self):
        initial = super().get_initial()
        space = self._context_space()
        if space is not None:
            initial["organization"] = space.pk
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        space = self._context_space()
        if space is not None:
            context["create_space_context"] = space
            context["create_space_label"] = (
                "Nouvelle initiative"
                if space.archetype == SpaceArchetype.COMMUNITY
                else "Nouvelle création"
                if space.archetype == SpaceArchetype.CREATIVE
                else "Nouvelle production"
                if space.archetype == SpaceArchetype.MEDIA
                else "Préparer une activité commerciale"
                if space.archetype == SpaceArchetype.COMMERCE
                else "Nouvelle activité"
            )
            context["create_space_return"] = True
            context["create_commerce"] = space.archetype == SpaceArchetype.COMMERCE
        if getattr(self, "_subscription_handoff", None):
            context["subscription_handoff"] = self._subscription_handoff
        return context

    def post(self, request, *args, **kwargs):
        # Reject a forged Space context before form validation turns it into a
        # generic invalid choice. The submitted identifier is never trusted as
        # proof of authority.
        raw_space_id = (request.POST.get("organization") or "").strip()
        if request.GET.get("personal") == "1" and raw_space_id:
            raise PermissionDenied("Le contexte personnel ne peut pas changer de porteur.")
        context_space = self._context_space()
        if (
            context_space is not None
            and context_space.archetype == SpaceArchetype.COMMERCE
            and raw_space_id != str(context_space.pk)
        ):
            raise PermissionDenied("L’Espace propriétaire ne peut pas être modifié.")
        if raw_space_id:
            space = get_object_or_404(Organization, pk=raw_space_id)
            if not can(request.user, PermissionCode.SPACE_ACTIVITIES_MANAGE, space):
                raise PermissionDenied("Vous ne pouvez pas organiser une Activity au nom de cet Espace.")
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        space = form.cleaned_data.get("organization")
        if space is not None and not can(
            self.request.user,
            PermissionCode.SPACE_ACTIVITIES_MANAGE,
            space,
        ):
            raise PermissionDenied("Vous ne pouvez pas organiser une Activity au nom de cet Espace.")
        try:
            activity = create_activity(
                space=space,
                owner_profile=self.request.user if space is None else None,
                created_by=self.request.user,
                title=form.cleaned_data["title"],
                short_description=form.cleaned_data["short_description"],
                description=form.cleaned_data["description"],
                visibility=form.cleaned_data["visibility"],
                status=ActivityStatus.DRAFT,
            )
        except ValidationError as exc:
            if is_subscription_denial(exc):
                # Only a confirmed Subscription gate, not any field error,
                # produces a scoped continuation handoff.
                from django.urls import reverse
                from urllib.parse import urlencode
                action_url = reverse("activities:create")
                if space is not None:
                    action_url += "?" + urlencode({"space": space.slug})
                self._subscription_handoff = action_subscription_handoff(
                    self.request, space=space, action_url=action_url,
                )
            form.add_error(None, "; ".join(exc.messages if hasattr(exc, "messages") else [str(exc)]))
            return self.form_invalid(form)
        messages.success(
            self.request,
            f"Activité « {activity.title} » créée en brouillon.",
        )
        context_space = self._context_space()
        if context_space is not None and space == context_space:
            if context_space.archetype == SpaceArchetype.COMMERCE:
                from organizations.space_work_g3_web import g3_depth_url

                return redirect(g3_depth_url(
                    context_space, "activity", activity.pk,
                    responsibility="all", origin_section="preparation",
                ))
            return redirect("organizations:space-work", slug=context_space.slug)
        if space is None:
            return redirect("activities:personal-draft", pk=activity.pk)
        return redirect("core:participant-home")

class PersonalActivityListView(LoginRequiredMixin, TemplateView):
    template_name = "activities/personal_list.html"
    login_url = "core:login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = (self.request.GET.get("q") or "").strip()[:120]
        state = self.request.GET.get("state") or ""
        if state and state not in ActivityStatus.values:
            state = ""
        page = Paginator(personal_operating_activities(self.request.user, query=query, state=state), 20).get_page(self.request.GET.get("page"))
        manage_ids = personal_activity_manage_ids(self.request.user)
        offer_ids = personal_offer_activity_ids(self.request.user, page)
        grant_ids = personal_grant_scope_ids(self.request.user)
        context.update(
            page_obj=page,
            items=[personal_activity_item(row, profile=self.request.user, manage_ids=manage_ids, offer_ids=offer_ids, grant_ids=grant_ids) for row in page],
            q=query, state=state, states=ActivityStatus.choices,
            has_personal_service_cases=has_personal_service_operator_scope(self.request.user),
            has_scanner_dates=personal_scanner_occurrences(self.request.user).exists(),
            has_received_requests=personal_received_requests(self.request.user).exists(),
            has_managed_accesses=personal_managed_accesses(self.request.user).exists(),
        )
        return context


class PersonalActivityDraftView(LoginRequiredMixin, FormView):
    template_name = "activities/personal_draft.html"
    form_class = PersonalActivityDraftForm
    login_url = "core:login"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.activity = get_object_or_404(
                personal_operating_activities(request.user), pk=kwargs["pk"], status=ActivityStatus.DRAFT,
            )
            if self.activity.pk not in personal_activity_manage_ids(request.user):
                raise PermissionDenied("Modification non autorisée.")
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        return {key: getattr(self.activity, key) for key in ("title", "short_description", "description", "visibility")}

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            activity=self.activity,
            can_prepare_dates=can_prepare_personal_occurrences(self.request.user, self.activity),
            can_prepare_offers=can_prepare_personal_offers(self.request.user, self.activity),
            can_publish=can_manage_personal_generic_activity(self.request.user, self.activity),
            **kwargs,
        )

    def form_valid(self, form):
        try:
            self.activity = update_personal_activity_draft(
                actor=self.request.user, activity_id=self.activity.pk, **form.cleaned_data,
            )
        except ValidationError as exc:
            form.add_error(None, "; ".join(exc.messages))
            return self.form_invalid(form)
        messages.success(self.request, "Brouillon enregistré.")
        return redirect("activities:personal-draft", pk=self.activity.pk)


@method_decorator(never_cache, name="dispatch")
class PersonalActivityPublishView(LoginRequiredMixin, View):
    template_name = "activities/personal_publish.html"
    login_url = "core:login"

    def _activity(self, request, pk):
        activity = get_object_or_404(personal_operating_activities(request.user), pk=pk)
        if not can_manage_personal_generic_activity(request.user, activity):
            raise PermissionDenied("Publication de cette activité non autorisée.")
        return activity

    def _review(self, request, activity, *, error=None, status=200):
        return render(
            request, self.template_name,
            {"activity": activity, "revision": activity.updated_at.isoformat(), "error": error},
            status=status,
        )

    def get(self, request, pk):
        activity = self._activity(request, pk)
        if activity.status != ActivityStatus.DRAFT:
            raise Http404
        return self._review(request, activity)

    def post(self, request, pk):
        activity = self._activity(request, pk)
        if request.POST.get("confirm") != "1" or not request.POST.get("revision"):
            return self._review(
                request, activity, error="Confirmez explicitement la publication.", status=400,
            )
        try:
            published = publish_personal_activity_draft(
                actor=request.user, activity_id=pk, revision=request.POST["revision"],
            )
        except StalePersonalActivityDraft as exc:
            activity = self._activity(request, pk)
            return self._review(request, activity, error=" ".join(exc.messages), status=409)
        except ValidationError as exc:
            return self._review(request, activity, error=" ".join(exc.messages), status=400)
        messages.success(request, f"Activité « {published.title} » publiée.")
        return redirect("activities:personal")
