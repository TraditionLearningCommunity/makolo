"""Opportunity-owned geographic composition; Geography catalogue remains read-only."""
from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView

from authorization.constants import PermissionCode
from authorization.services import can
from core.platform_presentation import platform_modules_for
from geography.models import ZoneType
from geography.selectors import active_administrative_zones
from operations.services import audit_action

from .models import Opportunity, OpportunityPublicationStatus, OpportunityZoneRole
from .services import add_opportunity_zone, remove_opportunity_zone


class ZoneDecisionForm(forms.Form):
    action = forms.ChoiceField(choices=(("attach", "Associer"), ("remove", "Retirer")))
    expected_opportunity_version = forms.CharField(max_length=100)
    zone_id = forms.UUIDField(required=False)
    relation_id = forms.UUIDField(required=False)
    role = forms.ChoiceField(choices=OpportunityZoneRole.choices, required=False)
    reason = forms.CharField(min_length=5, max_length=320)
    confirm = forms.BooleanField()

    def clean(self):
        data = super().clean()
        if data.get("action") == "attach" and not (data.get("zone_id") and data.get("role") and not data.get("relation_id")):
            raise ValidationError("Choisissez une zone et son rôle.")
        if data.get("action") == "remove" and not (data.get("relation_id") and not data.get("zone_id") and not data.get("role")):
            raise ValidationError("Choisissez le rattachement exact à retirer.")
        return data


@method_decorator(never_cache, name="dispatch")
class OpportunityStaffRevisionZonesView(LoginRequiredMixin, TemplateView):
    template_name = "opportunities/staff_revision_zones.html"
    login_url = "core:login"
    http_method_names = ["get", "post", "head", "options"]

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not can(request.user, PermissionCode.OPPORTUNITIES_MANAGE):
            raise PermissionDenied("Autorité de gestion Opportunity requise.")
        return super().dispatch(request, *args, **kwargs)

    def _objects(self):
        opportunity = get_object_or_404(Opportunity, pk=self.kwargs["pk"])
        revision = get_object_or_404(opportunity.revisions, pk=self.kwargs["revision_pk"])
        return opportunity, revision

    @staticmethod
    def _catalogue():
        return active_administrative_zones()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        opportunity, revision = self._objects()
        editable = revision.published_at is None and opportunity.publication_status != OpportunityPublicationStatus.MERGED
        query = self.request.GET.get("q", "").strip()[:100]
        catalogue = self._catalogue().none() if not editable else self._catalogue()
        if query:
            catalogue = catalogue.filter(
                Q(name__icontains=query) | Q(country_code__iexact=query)
                | Q(locality__icontains=query) | Q(administrative_area__icontains=query)
            )
        catalogue = catalogue.order_by("name", "country_code", "administrative_area", "locality", "pk").values(
            "id", "name", "country_code", "administrative_area", "locality",
        )
        # Existing radius links remain registered. Do not expose their Place,
        # coordinates or private zone label in this administrative picker.
        relations = revision.zones.select_related("zone").only(
            "id", "role", "zone__id", "zone__name", "zone__zone_type",
            "zone__country_code", "zone__administrative_area", "zone__locality",
        ).order_by("role", "zone__name", "pk")
        context.update(
            platform_modules=platform_modules_for(self.request.user),
            platform_page="curation", platform_heading="Zones de l’opportunité",
            opportunity=opportunity, revision=revision, editable=editable, query=query,
            version_token=opportunity.updated_at.isoformat(),
            catalogue_page=Paginator(catalogue, 25).get_page(self.request.GET.get("catalogue_page")),
            relation_page=Paginator(relations, 25).get_page(self.request.GET.get("relations_page")),
            zone_roles=OpportunityZoneRole.choices,
            error_message=kwargs.get("error_message", ""),
        )
        return context

    def post(self, request, *args, **kwargs):
        opportunity, revision = self._objects()
        form = ZoneDecisionForm(request.POST)
        if set(request.POST) - set(form.fields) - {"csrfmiddlewaretoken"} or not form.is_valid():
            return self.render_to_response(self.get_context_data(
                error_message="Vérifiez le rattachement, le motif et la confirmation.",
            ), status=400)
        data = form.cleaned_data
        try:
            with transaction.atomic():
                if data["action"] == "attach":
                    zone = get_object_or_404(self._catalogue(), pk=data["zone_id"])
                    relation = add_opportunity_zone(
                        revision=revision, actor=request.user, zone=zone, role=data["role"],
                        expected_opportunity_version=data["expected_opportunity_version"],
                    )
                    action = "attach"
                    relation_id, zone_id, role = relation.pk, relation.zone_id, relation.role
                else:
                    relation = get_object_or_404(revision.zones, pk=data["relation_id"], zone__zone_type=ZoneType.ADMINISTRATIVE)
                    action = "remove"
                    relation_id, zone_id, role = relation.pk, relation.zone_id, relation.role
                    remove_opportunity_zone(
                        revision=revision, relation=relation, actor=request.user,
                        expected_opportunity_version=data["expected_opportunity_version"],
                    )
                audit_action(
                    actor=request.user, action=f"platform.opportunity.zone_{action}",
                    target_type="opportunity", target_id=opportunity.pk,
                    summary="Rattachement géographique de brouillon modifié",
                    after={"revision": str(revision.pk), "relation": str(relation_id), "zone": str(zone_id), "role": role},
                    metadata={"reason": data["reason"]},
                )
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(
                error_message="; ".join(exc.messages),
            ), status=409)
        messages.success(request, "Brouillon mis à jour. La version publiée reste inchangée.")
        return redirect(reverse("opportunities:staff-revision-zones", kwargs=self.kwargs))
