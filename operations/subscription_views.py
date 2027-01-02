from __future__ import annotations

from urllib.parse import urlencode
from uuid import UUID

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView

from authorization.constants import PermissionCode
from authorization.services import can
from core.platform_workshop import PlatformSubscriptionWorkshopMixin
from subscriptions.catalog_comparison import build_catalog_comparison
from subscriptions.catalog_creation import (
    catalog_version_creation_review, create_catalog_draft, create_catalog_plan,
)
from subscriptions.catalog_addition import (BENEFIT_FIELDS, REQUIREMENT_FIELDS, PLAN_REQUIREMENT_FIELDS, add_draft_catalog_content)
from subscriptions.catalog_draft_edit import edit_catalog_draft_billing, edit_catalog_draft_metadata
from subscriptions.catalog_usage import catalog_version_usage
from subscriptions.staff_transition import can_request_staff_offer
from subscriptions.ongoing_selectors import operator_ongoing_observation
from subscriptions.grant_review import grant_attribution_review, create_reviewed_grant
from subscriptions.catalog_removal import draft_content_removal_review, remove_draft_catalog_content
from subscriptions.authorization import get_subscription_for_actor, subscriptions_visible_to_actor
from subscriptions.contracts import (PlanVersionStatus, SubscriptionItemStatus, SubscriptionPlanType,
    SubscriptionSubjectType, SubscriptionTransitionStatus)
from subscriptions.eligibility_models import EntitlementRequirement, PlanRequirement
from subscriptions.billing_models import SubscriptionBillingObligation
from subscriptions.models import FeatureDefinition, PlanBenefit, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.product_read import billing_terms_display, build_offer_preparation_preview, build_subscription_product_view
from subscriptions.review_services import (pending_platform_reviews, platform_review_revision,
    review_subscription_requirement, review_decisions_for_subscription)
from subscriptions.runtime_models import EntitlementGrant, Subscription
from subscriptions.security_services import (
    cancel_subscription_transition_for_actor,
    complete_subscription_transition_for_actor,
)
from subscriptions.services import CatalogTransitionError, catalog_revision, edit_draft_plan_benefit, edit_draft_requirement, prepare_plan_replacement, publish_plan_version, remove_draft_plan_version_billing_terms, retire_plan_version, update_draft_entitlement_value
from subscriptions.transition_models import OPEN_TRANSITION_STATUSES, SubscriptionRequirementAssessment, SubscriptionTransition

from .services import audit_action
from .subscription_forms import (
    EntitlementGrantForm,
    EntitlementRequirementForm,
    PlanBenefitForm,
    PlanBillingTermsForm,
    PlanEntitlementForm,
    PlanRequirementForm,
    PlanVersionForm,
    PlanVersionCreateForm,
    SubscriptionPlanForm,
    SubscriptionReviewForm,
    _parse_entitlement_value,
)


CATALOG_VIEW_PERMISSIONS = (
    PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_VIEW,
    PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE,
)
SUPPORT_VIEW_PERMISSIONS = (
    PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW,
    PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE,
)
SUBSCRIPTION_OPERATIONS_PERMISSIONS = (
    *CATALOG_VIEW_PERMISSIONS,
    *SUPPORT_VIEW_PERMISSIONS,
    PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE,
    PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE,
)


class SubscriptionOperationsPermissionMixin(PlatformSubscriptionWorkshopMixin, LoginRequiredMixin):
    login_url = "core:login"
    required_permissions = SUBSCRIPTION_OPERATIONS_PERMISSIONS

    def dispatch(self, request, *args, **kwargs):
        if not any(can(request.user, code) for code in self.required_permissions):
            raise PermissionDenied("Permission plateforme Subscription requise.")
        response = super().dispatch(request, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


class SubscriptionCatalogViewMixin(SubscriptionOperationsPermissionMixin):
    required_permissions = CATALOG_VIEW_PERMISSIONS


class SubscriptionCatalogManageMixin(SubscriptionOperationsPermissionMixin):
    required_permissions = (PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE,)


class SubscriptionSupportViewMixin(SubscriptionOperationsPermissionMixin):
    required_permissions = SUPPORT_VIEW_PERMISSIONS


class SubscriptionSupportManageMixin(SubscriptionOperationsPermissionMixin):
    required_permissions = (PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE,)


class OperationsSubscriptionHubView(SubscriptionOperationsPermissionMixin, TemplateView):
    template_name = "operations/subscription_hub.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context.update(
            {
                "can_catalog_view": any(can(user, code) for code in CATALOG_VIEW_PERMISSIONS),
                "can_catalog_manage": can(user, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE),
                "can_support_view": any(can(user, code) for code in SUPPORT_VIEW_PERMISSIONS),
                "can_grants_manage": can(user, PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE),
                "can_reviews_manage": can(user, PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE),
            }
        )
        return context


class OperationsSubscriptionCatalogView(SubscriptionCatalogViewMixin, TemplateView):
    template_name = "operations/subscription_catalog.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        plans = SubscriptionPlan.objects.select_related("current_version").order_by(
            "subject_type", "plan_type", "code", "pk"
        )
        query = (self.request.GET.get("q") or "").strip()[:120]
        subject = self.request.GET.get("subject", "")
        plan_type = self.request.GET.get("type", "")
        status = self.request.GET.get("status", "")
        if subject in SubscriptionSubjectType.values:
            plans = plans.filter(subject_type=subject)
        else:
            subject = ""
        if plan_type in SubscriptionPlanType.values:
            plans = plans.filter(plan_type=plan_type)
        else:
            plan_type = ""
        if status in PlanVersionStatus.values:
            plans = plans.filter(Exists(PlanVersion.objects.filter(
                plan_id=OuterRef("pk"), status=status,
            )))
        else:
            status = ""
        if query:
            names = PlanVersion.objects.filter(plan_id=OuterRef("pk")).filter(
                Q(name__icontains=query) | Q(short_description__icontains=query)
            )
            plans = plans.filter(Q(code__icontains=query) | Exists(names))
        page = Paginator(plans, 25).get_page(self.request.GET.get("page"))
        context.update({
            "plans": page.object_list,
            "page_obj": page,
            "query": query,
            "subject_filter": subject,
            "type_filter": plan_type,
            "status_filter": status,
            "subject_choices": SubscriptionSubjectType.choices,
            "type_choices": SubscriptionPlanType.choices,
            "status_choices": PlanVersionStatus.choices,
        })
        context["can_manage"] = can(self.request.user, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE)
        context["plan_form"] = SubscriptionPlanForm()
        return context


class OperationsSubscriptionPlanCreateView(SubscriptionCatalogManageMixin, View):
    def post(self, request):
        form = SubscriptionPlanForm(request.POST)
        permitted = set(form.fields) | {"csrfmiddlewaretoken"}
        if not set(request.POST) - permitted and form.is_valid():
            values = dict(form.cleaned_data)
            reason = values.pop("reason")
            try:
                plan = create_catalog_plan(actor=request.user, values=values, reason=reason)
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
            else:
                messages.success(request, "Identité d’offre préparée. Aucune version publiée.")
                return redirect("operations:subscription-plan", plan_id=plan.pk)
        else:
            messages.error(request, "L’offre n’a pas été créée : vérifiez les champs et le motif.")
        return redirect("operations:subscription-catalog")


class OperationsSubscriptionPlanView(SubscriptionCatalogViewMixin, TemplateView):
    template_name = "operations/subscription_plan.html"

    def get_plan(self):
        return get_object_or_404(
            SubscriptionPlan.objects.select_related("current_version").prefetch_related("versions"),
            pk=self.kwargs["plan_id"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        plan = self.get_plan()
        can_manage = can(self.request.user, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE)
        review = catalog_version_creation_review(actor=self.request.user, plan=plan) if can_manage else None
        context.update(
            {
                "plan": plan,
                "can_manage": can_manage,
                "version_form": PlanVersionCreateForm(),
                "version_creation_revision": review["revision"] if review else None,
                "next_version_number": review["next_version"] if review else None,
            }
        )
        return context


class OperationsPlanVersionCreateView(SubscriptionCatalogManageMixin, View):
    def post(self, request, plan_id):
        plan = get_object_or_404(SubscriptionPlan, pk=plan_id)
        form = PlanVersionCreateForm(request.POST)
        permitted = set(form.fields) | {"csrfmiddlewaretoken", "expected_revision"}
        if not set(request.POST) - permitted and form.is_valid():
            values = dict(form.cleaned_data)
            reason = values.pop("reason")
            try:
                version = create_catalog_draft(actor=request.user, plan_id=plan.pk, values=values,
                    expected_revision=request.POST.get("expected_revision", ""), reason=reason)
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
            else:
                messages.success(request, f"Brouillon v{version.version} créé. Aucune publication.")
                return redirect("operations:subscription-version", version_id=version.pk)
        else:
            messages.error(request, "Le brouillon n’a pas été créé : vérifiez les champs et le motif.")
        return redirect("operations:subscription-plan", plan_id=plan.pk)


class OperationsPlanVersionView(SubscriptionCatalogViewMixin, TemplateView):
    template_name = "operations/subscription_version.html"

    def get_version(self):
        return get_object_or_404(
            PlanVersion.objects.select_related("plan", "billing_terms")
            .prefetch_related(
                "benefits",
                "entitlements__feature",
                "entitlements__requirements",
                "requirements",
            ),
            pk=self.kwargs["version_id"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        version = self.get_version()
        can_manage = can(self.request.user, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE)
        editable = can_manage and version.status == PlanVersionStatus.DRAFT
        billing_terms = getattr(version, "billing_terms", None)
        context.update(
            {
                "version": version,
                "plan": version.plan,
                "can_manage": can_manage,
                "can_follow_version_usage": version.status in {PlanVersionStatus.PUBLISHED, PlanVersionStatus.RETIRED}
                    and any(can(self.request.user, code) for code in SUPPORT_VIEW_PERMISSIONS),
                "editable": editable,
                "version_form": PlanVersionForm(instance=version),
                "billing_terms": billing_terms,
                "billing_display": billing_terms_display(version),
                "offer_preview": build_offer_preparation_preview(version),
                "catalog_comparison": build_catalog_comparison(actor=self.request.user, version=version),
                "billing_form": PlanBillingTermsForm(terms=billing_terms),
                "publication_revision": catalog_revision(version) if editable else None,
                "retirement_revision": catalog_revision(version) if (
                    can_manage and version.status == PlanVersionStatus.PUBLISHED
                    and version.plan.current_version_id != version.pk
                ) else None,
                "benefit_form": PlanBenefitForm(),
                "entitlement_form": PlanEntitlementForm(plan_version=version),
                "requirement_form": PlanRequirementForm(),
            }
        )
        return context


class OperationsPlanVersionPrepareView(SubscriptionCatalogManageMixin, TemplateView):
    template_name = "operations/subscription_version_prepare.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        source = get_object_or_404(PlanVersion.objects.select_related("plan"), pk=self.kwargs["version_id"])
        eligible = (source.status == PlanVersionStatus.PUBLISHED and source.plan.is_active
                    and source.plan.current_version_id == source.pk)
        next_version = source.plan.versions.filter(version=source.version + 1).first() if eligible else None
        context.update(
            source=source, eligible=eligible, next_version=next_version,
            expected_revision=catalog_revision(source) if eligible and not next_version else None,
            billing_display=billing_terms_display(source),
        )
        return context

    @transaction.atomic
    def post(self, request, version_id):
        source = get_object_or_404(PlanVersion, pk=version_id)
        reason = (request.POST.get("reason") or "").strip()
        revision = (request.POST.get("expected_revision") or "").strip()
        if request.POST.get("confirmed") != "yes" or not revision or not reason or len(reason) > 500:
            return self.render_to_response(self.get_context_data(
                error_message="Confirmez la préparation de la prochaine version et indiquez sa raison."
            ), status=400)
        try:
            draft = prepare_plan_replacement(source, actor=request.user, expected_revision=revision)
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(error_message="; ".join(exc.messages)), status=409)
        audit_action(
            actor=request.user, action="subscription.plan_version.prepare", target_type="plan_version",
            target_id=draft.pk, summary="Brouillon de remplacement préparé",
            before={"current_version_id": str(source.pk), "status": source.status},
            after={"current_version_id": str(source.pk), "status": draft.status, "version": draft.version},
            metadata={"reason": reason, "source_version_id": str(source.pk)},
        )
        messages.success(request, f"Brouillon v{draft.version} préparé. Aucune publication.")
        return redirect("operations:subscription-version", version_id=draft.pk)


class OperationsPlanVersionUpdateView(SubscriptionCatalogManageMixin, View):
    @transaction.atomic
    def post(self, request, version_id):
        version = get_object_or_404(PlanVersion.objects.select_for_update(), pk=version_id, status=PlanVersionStatus.DRAFT)
        if request.POST.get("section") == "billing-remove":
            revision = (request.POST.get("expected_revision") or "").strip()
            reason = (request.POST.get("reason") or "").strip()
            if request.POST.get("confirmed") != "yes" or not revision or not reason or len(reason) > 500:
                messages.error(request, "Confirmez le retrait des conditions du brouillon et indiquez sa raison.")
                return redirect("operations:subscription-version", version_id=version.pk)
            try:
                before = remove_draft_plan_version_billing_terms(version, actor=request.user, expected_revision=revision)
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
            else:
                audit_action(
                    actor=request.user,
                    action="subscription.plan_version.billing_terms_removed",
                    target_type="plan_version",
                    target_id=version.pk,
                    summary="Retrait des conditions tarifaires du brouillon",
                    before={"billing_terms": before},
                    after={"billing_terms": None},
                    metadata={"reason": reason},
                )
                messages.success(request, "Les conditions du brouillon ont été retirées.")
            return redirect("operations:subscription-version", version_id=version.pk)
        section = request.POST.get("section", "")
        if section not in ("", "billing"):
            messages.error(request, "Section du brouillon inconnue.")
            return redirect("operations:subscription-version", version_id=version.pk)
        billing = section == "billing"
        form = PlanBillingTermsForm(request.POST) if billing else PlanVersionForm(request.POST, instance=version)
        permitted = set(form.fields) | {"csrfmiddlewaretoken", "section", "expected_revision", "reason"}
        if not set(request.POST) - permitted and form.is_valid():
            editor = edit_catalog_draft_billing if billing else edit_catalog_draft_metadata
            try:
                changed = editor(actor=request.user, version_id=version.pk, values=form.cleaned_data,
                    expected_revision=request.POST.get("expected_revision", ""),
                    reason=request.POST.get("reason", ""))
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
            else:
                if changed:
                    messages.success(request, "Conditions tarifaires du brouillon enregistrées." if billing
                                     else "Présentation du brouillon enregistrée.")
                else:
                    messages.info(request, "Le brouillon est inchangé.")
        else:
            messages.error(request, "Vérifiez les champs du brouillon et le motif de modification.")
        return redirect("operations:subscription-version", version_id=version.pk)


class OperationsCoverageBillingTermsUpdateView(OperationsPlanVersionUpdateView):
    """Legacy route delegates to the reviewed owner path; no direct ModelForm save."""

    def post(self, request, version_id):
        if request.POST.get("section", "billing") != "billing":
            messages.error(request, "Section des conditions tarifaires inconnue.")
            return redirect("operations:subscription-version", version_id=version_id)
        request.POST = request.POST.copy()
        request.POST["section"] = "billing"
        return super().post(request, version_id)


class OperationsDraftContentCreateView(SubscriptionCatalogManageMixin, View):
    kind = None
    form_class = None

    def post(self, request, version_id, entitlement_id=None):
        version = get_object_or_404(PlanVersion, pk=version_id, status=PlanVersionStatus.DRAFT)
        if entitlement_id is not None:
            get_object_or_404(PlanEntitlement, pk=entitlement_id, plan_version=version)
        form_args = {"plan_version": version} if self.kind == "entitlement" else {}
        form = self.form_class(request.POST, **form_args)
        if form.is_valid():
            data = form.cleaned_data
            if self.kind == "entitlement":
                values = {"feature": data["feature"], "value": data["normalized_value"]}
            elif self.kind == "benefit":
                values = {field: data[field] for field in BENEFIT_FIELDS}
            else:
                fields = PLAN_REQUIREMENT_FIELDS if self.kind == "plan_requirement" else REQUIREMENT_FIELDS
                values = {field: data["mandatory" if field == "is_mandatory" else field] for field in fields}
            try:
                add_draft_catalog_content(actor=request.user, version_id=version.pk, kind=self.kind,
                    values=values, entitlement_id=entitlement_id,
                    expected_revision=request.POST.get("expected_revision", ""), reason=request.POST.get("reason", ""))
            except (PlanVersion.DoesNotExist, PlanEntitlement.DoesNotExist, FeatureDefinition.DoesNotExist) as exc:
                raise Http404 from exc
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
            else:
                messages.success(request, "Contenu ajouté au brouillon.")
        else:
            messages.error(request, "Vérifiez les champs du contenu à ajouter au brouillon.")
        return redirect("operations:subscription-version", version_id=version.pk)


class OperationsPlanBenefitCreateView(OperationsDraftContentCreateView):
    kind = "benefit"
    form_class = PlanBenefitForm


class OperationsPlanBenefitEditView(SubscriptionCatalogManageMixin, TemplateView):
    template_name = "operations/subscription_benefit_edit.html"

    @transaction.atomic
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        version = get_object_or_404(PlanVersion.objects.select_for_update(), pk=self.kwargs["version_id"], status=PlanVersionStatus.DRAFT)
        benefit = get_object_or_404(PlanBenefit, pk=self.kwargs["benefit_id"], plan_version=version)
        form = kwargs.get("bound_form") or PlanBenefitForm(instance=benefit)
        for field, label in (("title", "Intitulé"), ("description", "Description"), ("icon", "Icône"),
                             ("position", "Position"), ("is_highlighted", "Mettre en avant")):
            form.fields[field].label = label
        context.update(version=version, benefit=benefit, form=form,
                       expected_revision=kwargs.get("review_token", catalog_revision(version)),
                       positions=list(version.benefits.values_list("position", "title")))
        return context

    @transaction.atomic
    def post(self, request, **kwargs):
        context = self.get_context_data()
        version, benefit = context["version"], context["benefit"]
        token = (request.POST.get("expected_revision") or "").strip()
        reason = (request.POST.get("reason") or "").strip()
        # Use the existing field validation; the owner validates the final
        # unique positions after an explicitly requested swap.
        form = PlanBenefitForm(request.POST)
        if not token or not reason or len(reason) > 500 or not form.is_valid():
            return self.render_to_response(self.get_context_data(bound_form=form, review_token=token,
                error_message="Vérifiez cet avantage et son motif."), status=400)
        try:
            change = edit_draft_plan_benefit(version, benefit.pk, actor=request.user,
                expected_revision=token, changes=form.cleaned_data)
        except ValidationError as exc:
            stale = catalog_revision(PlanVersion.objects.get(pk=version.pk)) != token
            return self.render_to_response(self.get_context_data(bound_form=form, review_token=token,
                error_message="; ".join(exc.messages)), status=409 if stale else 400)
        if change is not None:
            before, after = change
            audit_action(actor=request.user, action="subscription.benefit.edited",
                target_type="plan_benefit", target_id=benefit.pk,
                summary="Avantage de présentation modifié dans le brouillon", before=before, after=after,
                metadata={"reason": reason, "plan_version_id": str(version.pk)})
            messages.success(request, "Avantage enregistré dans le brouillon.")
        else:
            messages.info(request, "L’avantage est inchangé.")
        return redirect("operations:subscription-version", version_id=version.pk)


class OperationsDraftContentDeleteView(SubscriptionCatalogManageMixin, TemplateView):
    template_name = "operations/subscription_content_remove.html"
    kind = ""
    object_kwarg = ""

    def _arguments(self):
        return {
            "actor": self.request.user, "version_id": self.kwargs["version_id"],
            "kind": self.kind, "object_id": self.kwargs[self.object_kwarg],
            "entitlement_id": self.kwargs.get("entitlement_id") if self.kind == "entitlement_requirement" else None,
        }

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Historical and foreign references remain unavailable at these routes.
        get_object_or_404(PlanVersion, pk=self.kwargs["version_id"], status=PlanVersionStatus.DRAFT)
        try:
            review = draft_content_removal_review(**self._arguments())
        except (ObjectDoesNotExist, CatalogTransitionError) as exc:
            raise Http404 from exc
        context.update(review=review, version=review["version"],
                       expected_revision=review["expected_revision"],
                       kind=self.kind, error_message=kwargs.get("error_message", ""))
        return context

    def post(self, request, **kwargs):
        context = self.get_context_data()
        revision = (request.POST.get("expected_revision") or "").strip()
        reason = (request.POST.get("reason") or "").strip()
        confirmed = request.POST.get("confirmed") == "yes"
        if not revision or not reason or len(reason)>500 or not confirmed:
            context["error_message"] = "Confirmez le retrait et indiquez sa raison."
            return self.render_to_response(context, status=400)
        try:
            remove_draft_catalog_content(**self._arguments(), expected_revision=revision,
                                         reason=reason, confirmed=confirmed)
        except ObjectDoesNotExist as exc:
            raise Http404 from exc
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(error_message="; ".join(exc.messages)), status=409)
        messages.success(request, "Contenu retiré du brouillon. Aucune publication.")
        return redirect("operations:subscription-version", version_id=context["version"].pk)


class OperationsPlanBenefitDeleteView(OperationsDraftContentDeleteView):
    kind = "benefit"
    object_kwarg = "benefit_id"


class OperationsPlanEntitlementCreateView(OperationsDraftContentCreateView):
    kind = "entitlement"
    form_class = PlanEntitlementForm


class OperationsPlanEntitlementEditView(SubscriptionCatalogManageMixin, View):
    @transaction.atomic
    def post(self, request, version_id, entitlement_id):
        version = get_object_or_404(PlanVersion.objects.select_for_update(), pk=version_id, status=PlanVersionStatus.DRAFT)
        entitlement = get_object_or_404(PlanEntitlement.objects.select_related("feature"), pk=entitlement_id, plan_version=version)
        reason = (request.POST.get("reason") or "").strip()
        revision = (request.POST.get("expected_revision") or "").strip()
        raw = request.POST.get("value", "")
        destination = redirect("operations:subscription-version", version_id=version.pk)
        if not reason or len(reason) > 500 or not revision or len(raw) > 240:
            messages.error(request, "Indiquez la nouvelle valeur et sa raison après avoir relu le brouillon.")
            return destination
        try:
            value = _parse_entitlement_value(entitlement.feature, raw)
            change = update_draft_entitlement_value(version, entitlement.pk, actor=request.user,
                                                     expected_revision=revision, value=value)
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
        else:
            if change is not None:
                before, after = change
                audit_action(
                    actor=request.user, action="subscription.plan_entitlement.value_changed",
                    target_type="plan_entitlement", target_id=entitlement.pk,
                    summary="Valeur d’une fonctionnalité modifiée dans le brouillon",
                    before={"value": before}, after={"value": after},
                    metadata={"reason": reason, "plan_version_id": str(version.pk)},
                )
                messages.success(request, "Valeur enregistrée. Les conditions existantes sont conservées.")
            else:
                messages.info(request, "La valeur est inchangée.")
        return destination



class OperationsPlanEntitlementDeleteView(OperationsDraftContentDeleteView):
    kind = "entitlement"
    object_kwarg = "entitlement_id"


class OperationsPlanRequirementCreateView(OperationsDraftContentCreateView):
    kind = "plan_requirement"
    form_class = PlanRequirementForm


class OperationsRequirementEditView(SubscriptionCatalogManageMixin, TemplateView):
    template_name = "operations/subscription_requirement_edit.html"

    @transaction.atomic
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        version = get_object_or_404(PlanVersion.objects.select_for_update(), pk=self.kwargs["version_id"], status=PlanVersionStatus.DRAFT)
        entitlement_id = self.kwargs.get("entitlement_id")
        if entitlement_id is None:
            requirement = get_object_or_404(PlanRequirement, pk=self.kwargs["requirement_id"], plan_version=version)
            form_class = PlanRequirementForm
        else:
            entitlement = get_object_or_404(PlanEntitlement, pk=entitlement_id, plan_version=version)
            requirement = get_object_or_404(EntitlementRequirement, pk=self.kwargs["requirement_id"], plan_entitlement=entitlement)
            form_class = EntitlementRequirementForm
        form = form_class(requirement=requirement)
        # Only offer configurations that the existing form can represent faithfully.
        config = requirement.config
        editable = (not requirement.evaluator_key or requirement.evaluator_key in dict(form.fields["evaluator_key"].choices))
        editable = editable and set(config) <= {"operator", "value"}
        context.update(version=version, requirement=requirement, editable=editable,
                       form=kwargs.get("bound_form", form),
                       expected_revision=kwargs.get("review_token", catalog_revision(version)))
        return context

    @transaction.atomic
    def post(self, request, **kwargs):
        context = self.get_context_data()
        version, requirement = context["version"], context["requirement"]
        token = (request.POST.get("expected_revision") or "").strip()
        reason = (request.POST.get("reason") or "").strip()
        form = type(context["form"])(request.POST, requirement=requirement)
        if not context["editable"] or not token or not reason or len(reason) > 500 or not form.is_valid():
            return self.render_to_response(self.get_context_data(bound_form=form, review_token=token,
                error_message="Vérifiez cette condition et son motif."), status=400)
        fields = ("title", "description", "mode", "evaluator_key", "config", "position", "disclosure")
        if kwargs.get("entitlement_id") is None:
            fields += ("phase", "failure_policy", "grace_period_days")
        changes = {field: form.cleaned_data[field] for field in fields}
        changes["is_mandatory"] = form.cleaned_data["mandatory"]
        try:
            result = edit_draft_requirement(version, requirement.pk, actor=request.user,
                expected_revision=token, changes=changes, entitlement_id=kwargs.get("entitlement_id"))
        except ValidationError as exc:
            stale = catalog_revision(PlanVersion.objects.get(pk=version.pk)) != token
            return self.render_to_response(self.get_context_data(bound_form=form, review_token=token,
                error_message="; ".join(exc.messages)), status=409 if stale else 400)
        if result is not None:
            before, after = result
            audit_action(actor=request.user, action="subscription.requirement.edited",
                target_type="entitlement_requirement" if kwargs.get("entitlement_id") else "plan_requirement",
                target_id=requirement.pk, summary="Condition modifiée dans le brouillon",
                before=before, after=after, metadata={"reason": reason, "plan_version_id": str(version.pk)})
            messages.success(request, "Condition enregistrée dans le brouillon.")
        else:
            messages.info(request, "La condition est inchangée.")
        return redirect("operations:subscription-version", version_id=version.pk)


class OperationsPlanRequirementDeleteView(OperationsDraftContentDeleteView):
    kind = "plan_requirement"
    object_kwarg = "requirement_id"


class OperationsEntitlementRequirementCreateView(OperationsDraftContentCreateView):
    kind = "entitlement_requirement"
    form_class = EntitlementRequirementForm


class OperationsEntitlementRequirementDeleteView(OperationsDraftContentDeleteView):
    kind = "entitlement_requirement"
    object_kwarg = "requirement_id"


class OperationsPlanVersionPublishView(SubscriptionCatalogManageMixin, View):
    @transaction.atomic
    def post(self, request, version_id):
        version = get_object_or_404(PlanVersion.objects.select_for_update(), pk=version_id)
        revision = (request.POST.get("expected_revision") or "").strip()
        reason = (request.POST.get("reason") or "").strip()
        if request.POST.get("confirmed") != "yes" or not revision or not reason or len(reason) > 500:
            messages.error(request, "Confirmez la publication de cette version et indiquez sa raison.")
            return redirect("operations:subscription-version", version_id=version.pk)
        if not can(request.user, PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE):
            raise PermissionDenied
        plan = SubscriptionPlan.objects.select_for_update().get(pk=version.plan_id)
        previous = str(plan.current_version_id) if plan.current_version_id else None
        try:
            published = publish_plan_version(version, expected_revision=revision)
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
        else:
            audit_action(
                actor=request.user,
                action="subscription.plan_version.publish",
                target_type="plan_version",
                target_id=published.pk,
                summary="Publication d’une version d’offre",
                before={"status": PlanVersionStatus.DRAFT, "current_version_id": previous},
                after={"status": published.status, "current_version_id": str(published.pk)},
                metadata={"reason": reason},
            )
            messages.success(request, f"{published.name} est publiée.")
        return redirect("operations:subscription-version", version_id=version.pk)


class OperationsPlanVersionRetireView(SubscriptionCatalogManageMixin, View):
    @transaction.atomic
    def post(self, request, version_id):
        version = get_object_or_404(PlanVersion.objects.select_for_update(), pk=version_id)
        revision = (request.POST.get("expected_revision") or "").strip()
        reason = (request.POST.get("reason") or "").strip()
        if request.POST.get("confirmed") != "yes" or not revision or not reason or len(reason) > 500:
            messages.error(request, "Confirmez le retrait de cette version et indiquez sa raison.")
            return redirect("operations:subscription-version", version_id=version.pk)
        plan = SubscriptionPlan.objects.select_for_update().get(pk=version.plan_id)
        if catalog_revision(version, plan=plan) != revision:
            messages.error(request, "L’offre a changé. Relisez la version et son état avant le retrait.")
            return redirect("operations:subscription-version", version_id=version.pk)
        current = str(plan.current_version_id) if plan.current_version_id else None
        try:
            retired = retire_plan_version(version)
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
        else:
            audit_action(
                actor=request.user,
                action="subscription.plan_version.retire",
                target_type="plan_version",
                target_id=retired.pk,
                summary="Retrait d’une version d’offre",
                before={"status": PlanVersionStatus.PUBLISHED, "current_version_id": current},
                after={"status": retired.status, "current_version_id": current},
                metadata={"reason": reason},
            )
            messages.success(request, f"{retired.name} est retirée du catalogue.")
        return redirect("operations:subscription-version", version_id=version.pk)


class OperationsSubscriptionSupportListView(SubscriptionSupportViewMixin, TemplateView):
    template_name = "operations/subscription_support.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        version_reference = (self.request.GET.get("plan_version") or "").strip()
        item_status = (self.request.GET.get("item_status") or "").strip()
        version = None
        invalid_version_filter = False
        if version_reference or item_status:
            version, queryset = catalog_version_usage(actor=self.request.user,
                version_reference=version_reference, item_status=item_status)
            invalid_version_filter = version is None
        else:
            queryset = subscriptions_visible_to_actor(self.request.user)
        queryset = queryset.select_related("profile", "space")
        # Keep the exact owner reference an independent, intersecting filter.
        # An invalid reference must never broaden an otherwise constrained search.
        raw_reference = (self.request.GET.get("reference") or "").strip()
        invalid_reference = False
        if raw_reference:
            try:
                if len(raw_reference) not in (32, 36):
                    raise ValueError("Invalid subscription reference length")
                reference = UUID(raw_reference)
                if raw_reference.lower() not in {str(reference), reference.hex}:
                    raise ValueError("Noncanonical subscription reference")
            except (ValueError, TypeError, AttributeError):
                invalid_reference = True
                queryset = queryset.none()
            else:
                queryset = queryset.filter(pk=reference)
        query = (self.request.GET.get("q") or "").strip()[:120]
        status = (self.request.GET.get("status") or "").strip()
        if query:
            queryset = queryset.filter(
                Q(profile__username__icontains=query)
                | Q(profile__email__icontains=query)
                | Q(space__name__icontains=query)
                | Q(space__slug__icontains=query)
            )
        if status:
            queryset = queryset.filter(status=status)
        paginator = Paginator(queryset.order_by("-updated_at", "id"), 30)
        context.update({
            "page_obj": paginator.get_page(self.request.GET.get("page")),
            "query": query, "status_filter": status, "version_usage": version,
            "reference_filter": raw_reference[:120], "invalid_reference": invalid_reference,
            "invalid_version_filter": invalid_version_filter,
            "plan_version_filter": version_reference[:120], "item_status_filter": item_status[:120],
            "item_status_choices": SubscriptionItemStatus.choices,
        })
        return context


class OperationsSubscriptionSupportDetailView(SubscriptionSupportViewMixin, TemplateView):
    template_name = "operations/subscription_detail.html"

    def get_subscription(self):
        return get_subscription_for_actor(self.request.user, self.kwargs["subscription_id"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        subscription = self.get_subscription()
        can_manage = can(self.request.user, PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE)
        can_grants = can(self.request.user, PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE)
        can_reviews = can(self.request.user, PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE)
        grants = EntitlementGrant.objects.none()
        if can_grants:
            grants = EntitlementGrant.objects.select_related("feature", "granted_by", "revoked_by")
            grants = grants.filter(profile=subscription.profile_id) if subscription.profile_id else grants.filter(space=subscription.space_id)
            grants = grants.order_by("-granted_at", "pk")
        transitions = SubscriptionTransition.objects.filter(subscription=subscription).select_related(
            "source_plan_version", "target_plan_version", "requested_by"
        ).order_by("-requested_at", "pk")
        pending_reviews = SubscriptionRequirementAssessment.objects.none()
        review_history = None
        if can_reviews:
            review_history = Paginator(review_decisions_for_subscription(
                actor=self.request.user, subscription_id=subscription.pk,
            ), 20).get_page(self.request.GET.get("review_history_page"))
            pending_reviews = (
                pending_platform_reviews(actor=self.request.user).filter(
                    transition__subscription=subscription,
                )
                .select_related("plan_requirement", "transition")
                .order_by("created_at", "pk")
            )
        # Both lists already have Support scope. A focus only narrows the
        # existing owner population; it cannot open another holder's dossier.
        params = self.request.GET
        transition_focus = None
        focus_reference = params.get("transition_focus")
        if focus_reference is not None:
            try:
                focus_id = UUID(focus_reference)
            except (ValueError, TypeError, AttributeError) as exc:
                raise Http404 from exc
            transition_focus = get_object_or_404(transitions, pk=focus_id)
        billing_links = (SubscriptionBillingObligation.objects.filter(subscription=subscription)
            .annotate(linked_transition_exists=Exists(SubscriptionTransition.objects.filter(
                subscription=subscription, pk=OuterRef("transition_id"))))
            .select_related("obligation", "billing_terms__plan_version").order_by("-created_at", "pk"))
        if transition_focus is not None:
            transitions = transitions.filter(pk=transition_focus.pk)
            billing_links = billing_links.filter(transition_id=transition_focus.pk)
        billing_page = Paginator(billing_links, 20).get_page(params.get("billing_page"))
        transitions_page = Paginator(transitions, 20).get_page(params.get("transitions_page"))
        for transition in transitions_page:
            transition.review_version = transition.updated_at.isoformat()
            transition.can_complete_review = can_manage and transition.status == SubscriptionTransitionStatus.READY
            transition.can_cancel_review = can_manage and transition.status in OPEN_TRANSITION_STATUSES
        reviews_page = Paginator(pending_reviews, 20).get_page(params.get("reviews_page"))
        for assessment in reviews_page:
            assessment.decision_form = SubscriptionReviewForm(auto_id=f"review_{assessment.pk}_%s")
            assessment.review_revision = platform_review_revision(actor=self.request.user, assessment=assessment)
        grants_page = Paginator(grants, 20).get_page(params.get("grants_page"))
        context.update(operator_ongoing_observation(actor=self.request.user, subscription_id=subscription.pk,
            page=params.get("ongoing_page")))
        context.update(
            {
                "subscription": subscription,
                "billing_links": billing_page,
                "transition_focus": transition_focus,
                "product": build_subscription_product_view(
                    subscription, can_manage=can_manage, include_catalog=False, include_sources=True,
                ),
                "can_manage": can_manage,
                "can_request_staff_offer": can_request_staff_offer(self.request.user),
                "can_grants": can_grants,
                "can_reviews": can_reviews,
                "grants": grants_page,
                "transitions": transitions_page,
                "pending_reviews": reviews_page,
                "review_history": review_history,
                "grant_form": EntitlementGrantForm(subscription=subscription),
                "grant_revision": grant_attribution_review(actor=self.request.user, subscription_id=subscription.pk) if can_grants else None,
            }
        )
        return context


class OperationsEntitlementGrantCreateView(SubscriptionOperationsPermissionMixin, View):
    required_permissions = (PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE,)

    def post(self, request, subscription_id):
        if not any(can(request.user, code) for code in SUPPORT_VIEW_PERMISSIONS):
            raise PermissionDenied("Autorité de support Subscription requise.")
        subscription = get_subscription_for_actor(request.user, subscription_id)
        form = EntitlementGrantForm(request.POST, subscription=subscription)
        if form.is_valid():
            try:
                create_reviewed_grant(actor=request.user, subscription_id=subscription.pk,
                    feature_id=form.cleaned_data["feature"].pk, value=form.cleaned_data["normalized_value"],
                    reason=form.cleaned_data["reason"], valid_until=form.cleaned_data["valid_until"],
                    expected_revision=request.POST.get("expected_revision", ""),
                    confirmed=request.POST.get("confirmed") == "yes")
            except (Subscription.DoesNotExist, FeatureDefinition.DoesNotExist) as exc:
                raise Http404 from exc
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
            else:
                messages.success(request, "Droit exceptionnel attribué et audité.")
        else:
            messages.error(request, "Vérifiez les champs du droit exceptionnel.")
        return redirect("operations:subscription-detail", subscription_id=subscription.pk)


class OperationsEntitlementGrantRevokeView(SubscriptionOperationsPermissionMixin, View):
    """Legacy support link: orient to the same reviewed owner decision, never mutate."""
    required_permissions = (PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE,)

    def get(self, request, subscription_id, grant_id):
        subscription = get_subscription_for_actor(request.user, subscription_id)
        grants = EntitlementGrant.objects.filter(profile=subscription.profile) if subscription.profile_id else EntitlementGrant.objects.filter(space=subscription.space)
        get_object_or_404(grants, pk=grant_id)
        destination = reverse("operations:subscription-grant-detail", kwargs={"grant_id": grant_id})
        return redirect(destination + "?" + urlencode({"subscription": subscription.pk}))

    def post(self, request, subscription_id, grant_id):
        # An older screen may still send its previous reason-only form. It must
        # be explicitly examined in the canonical review, not applied here.
        return self.get(request, subscription_id, grant_id)


class OperationsSubscriptionReviewQueueView(SubscriptionOperationsPermissionMixin, TemplateView):
    required_permissions = (PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE,)
    template_name = "operations/subscription_reviews.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = (
            pending_platform_reviews(actor=self.request.user)
            .select_related(
                "plan_requirement",
                "transition__subscription__profile",
                "transition__subscription__space",
                "transition__target_plan_version",
            )
            .order_by("created_at", "pk")
        )
        raw_focus = self.request.GET.get("assessment")
        focused_assessment = None
        if raw_focus:
            try:
                focused_assessment = UUID(raw_focus)
            except (ValueError, TypeError) as exc:
                raise Http404 from exc
            get_object_or_404(queryset, pk=focused_assessment)
            queryset = queryset.filter(pk=focused_assessment)
        paginator = Paginator(queryset, 30)
        page = paginator.get_page(self.request.GET.get("page"))
        for assessment in page:
            assessment.decision_form = SubscriptionReviewForm(auto_id=f"review_{assessment.pk}_%s")
            assessment.review_revision = platform_review_revision(actor=self.request.user, assessment=assessment)
        context["page_obj"] = page
        context["focused_assessment"] = focused_assessment
        context["support_visible_subscription_ids"] = set()
        if any(can(self.request.user, code) for code in SUPPORT_VIEW_PERMISSIONS):
            visible = subscriptions_visible_to_actor(self.request.user)
            context["support_visible_subscription_ids"] = set(visible.filter(
                pk__in=[assessment.transition.subscription_id for assessment in page],
            ).values_list("pk", flat=True))
        return context


class OperationsSubscriptionReviewDecisionView(SubscriptionOperationsPermissionMixin, View):
    required_permissions = (PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE,)

    def post(self, request, assessment_id):
        form = SubscriptionReviewForm(request.POST)
        if form.is_valid() and request.POST.get("confirmed") == "yes" and request.POST.get("expected_revision"):
            try:
                transition = review_subscription_requirement(
                    actor=request.user,
                    assessment_id=assessment_id,
                    state=form.cleaned_data["state"],
                    reason_code=form.cleaned_data["reason_code"],
                    note=form.cleaned_data["note"],
                    expected_revision=request.POST["expected_revision"],
                )
            except SubscriptionRequirementAssessment.DoesNotExist as exc:
                raise Http404 from exc
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
            else:
                messages.success(request, "Décision de review enregistrée et auditée.")
                if (
                    any(can(request.user, code) for code in SUPPORT_VIEW_PERMISSIONS)
                    and subscriptions_visible_to_actor(request.user).filter(
                        pk=transition.subscription_id,
                    ).exists()
                ):
                    return redirect(
                        "operations:subscription-detail",
                        subscription_id=transition.subscription_id,
                    )
                return redirect("operations:subscription-reviews")
        else:
            messages.error(request, "Relisez cet examen et confirmez la décision avant de l’enregistrer.")
        if pending_platform_reviews(actor=request.user).filter(pk=assessment_id).exists():
            return redirect(f"{reverse('operations:subscription-reviews')}?assessment={assessment_id}")
        return redirect("operations:subscription-reviews")


class OperationsSubscriptionTransitionDecisionView(SubscriptionSupportManageMixin, View):
    """Review one already-authorized owner operation in the support dossier."""
    decision = None

    @transaction.atomic
    def post(self, request, subscription_id, transition_id):
        subscription = get_subscription_for_actor(request.user, subscription_id, manage=True)
        transition = get_object_or_404(
            SubscriptionTransition.objects.select_for_update(of=("self",)), pk=transition_id, subscription=subscription,
        )
        if not can(request.user, PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE):
            raise PermissionDenied("L’autorité de gestion des abonnements a changé.")
        destination = redirect("operations:subscription-detail", subscription_id=subscription.pk)
        reason = (request.POST.get("reason") or "").strip()
        token = (request.POST.get("expected_version") or "").strip()
        if request.POST.get("confirmed") != "yes" or not reason or len(reason) > 500 or not token:
            messages.error(request, "Relisez cette demande, indiquez le motif et confirmez votre décision.")
            return destination
        if token != transition.updated_at.isoformat():
            messages.error(request, "La demande a changé depuis votre lecture.")
            return destination
        permitted = (transition.status in OPEN_TRANSITION_STATUSES if self.decision == "cancelled"
                     else transition.status == SubscriptionTransitionStatus.READY)
        if not permitted:
            messages.error(request, "Cette décision n’est plus disponible pour cette demande.")
            return destination
        before = {"status": transition.status, "version": transition.updated_at.isoformat()}
        try:
            if self.decision == "cancelled":
                result = cancel_subscription_transition_for_actor(
                    actor=request.user, transition_id=transition.pk, reason=reason,
                )
            else:
                result = complete_subscription_transition_for_actor(
                    actor=request.user, transition_id=transition.pk,
                )
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
        else:
            audit_action(
                actor=request.user, action=f"subscription.transition.{self.decision}",
                target_type="subscription_transition", target_id=transition.pk,
                summary="Demande annulée" if self.decision == "cancelled" else "Demande finalisée",
                before=before, after={"status": result.status, "version": result.updated_at.isoformat()},
                metadata={"reason": reason, "subscription_id": str(subscription.pk)},
            )
            messages.success(request, "Demande annulée." if self.decision == "cancelled" else "Demande finalisée.")
        return destination


class OperationsSubscriptionTransitionCancelView(OperationsSubscriptionTransitionDecisionView):
    decision = "cancelled"


class OperationsSubscriptionTransitionCompleteView(OperationsSubscriptionTransitionDecisionView):
    decision = "completed"
