from uuid import UUID

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import BooleanField, Case, Q, Value, When
from django.shortcuts import get_object_or_404, redirect
from django.http import Http404
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.utils.http import urlencode
from events.models import EventStatus
from organizations.models import OrganizationVerificationStatus, SpaceLifecycle
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.generic import FormView, TemplateView

from authorization.constants import PermissionCode
from authorization.services import can

from .forms import (
    EventModerationForm,
    OperationsIncidentCreateForm,
    OperationsIncidentUpdateForm,
    OrganizationReviewForm,
)
from .incident_services import IncidentReviewConflict, create_incident, create_incident_from_failure, update_incident
from .models import IncidentCategory, IncidentSeverity, IncidentStatus, ModerationStatus, ModerationTarget
from .permissions import user_can_access_operations
from .product_overview import (
    DEMO_SEED, TERMINAL_INCIDENT_STATUSES, _without_demo_seed, build_product_operations_overview,
)
from .selectors import (
    get_moderation_cases,
    get_operations_events,
    get_operations_incidents,
    get_operations_organizations, pending_organization_verifications,
)
from .services import change_organization_lifecycle, moderate_event


class StaffOperationsMixin(LoginRequiredMixin, UserPassesTestMixin):
    login_url = "core:login"
    raise_exception = False

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied
        return super().handle_no_permission()

    def test_func(self):
        return user_can_access_operations(self.request.user)


class OperationsDashboardView(StaffOperationsMixin, TemplateView):
    template_name = "operations/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["operations"] = build_product_operations_overview(self.request.user)
        return context


class OperationsReviewRegisterMixin:
    """Shared bounded presentation; admitted querysets are constructed by Operations."""
    page_size = 30
    population_choices = [("operational", "Hors démonstration"), ("demo", "Démonstration")]

    def register_context(self, queryset, *, choices, search_fields, demo_prefix, extra=None):
        status = (self.request.GET.get("status") or "").strip()
        query = (self.request.GET.get("q") or "").strip()
        population = (self.request.GET.get("population") or "").strip()
        extra = extra or {}
        invalid = (
            (status and status not in dict(choices))
            or (population and population not in dict(self.population_choices))
            or len(query) > 100
            or extra.get("invalid", False)
        )
        if invalid:
            queryset = queryset.none()
        else:
            if status:
                queryset = queryset.filter(**{self.status_field: status})
            if population == "operational":
                queryset = _without_demo_seed(queryset, demo_prefix)
            elif population == "demo":
                queryset = queryset.filter(**{f"{demo_prefix}__seed": DEMO_SEED})
            if query:
                criterion = Q()
                for field in search_fields:
                    criterion |= Q(**{f"{field}__icontains": query})
                queryset = queryset.filter(criterion)
        queryset = queryset.annotate(
            demo_record=Case(When(**{f"{demo_prefix}__seed": DEMO_SEED}, then=Value(True)),
                             default=Value(False), output_field=BooleanField()),
        ).order_by(*self.register_order)
        page = Paginator(queryset, self.page_size).get_page(self.request.GET.get("page"))
        filters = {"status": status, "population": population, "q": query, **extra.get("filters", {})}
        return {
            "page_obj": page, "status_choices": choices, "selected_status": status,
            "population_choices": self.population_choices, "selected_population": population,
            "query": query[:100], "invalid_filter": bool(invalid),
            "filter_query": urlencode({key: value for key, value in filters.items() if value}) if not invalid else "",
        }


@method_decorator(never_cache, name="dispatch")
class OperationsOrganizationsView(StaffOperationsMixin, OperationsReviewRegisterMixin, TemplateView):
    template_name = "operations/organizations.html"
    status_field = "lifecycle"
    register_order = ("lifecycle", "verification_status", "-created_at", "id")
    verification_choices = [("to_review", "À vérifier"), *OrganizationVerificationStatus.choices]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = get_operations_organizations(self.request.user)
        verification = (self.request.GET.get("verification") or "").strip()
        invalid = verification and verification not in dict(self.verification_choices)
        if verification == "to_review":
            queryset = pending_organization_verifications(queryset)
        elif verification and not invalid:
            queryset = queryset.filter(verification_status=verification)
        context.update(self.register_context(
            queryset, choices=SpaceLifecycle.choices, search_fields=("name", "slug"),
            demo_prefix="created_by__metadata",
            extra={"invalid": invalid, "filters": {"verification": verification}},
        ))
        context.update(organizations=context["page_obj"].object_list,
                       verification_choices=self.verification_choices,
                       selected_verification=verification,
                       trust_review_allowed=can(self.request.user, PermissionCode.PLATFORM_TRUST_REVIEW),
                       review_form=OrganizationReviewForm())
        return context


class OrganizationReviewView(StaffOperationsMixin, View):
    def post(self, request, pk):
        organization = get_object_or_404(get_operations_organizations(request.user), pk=pk)
        form = OrganizationReviewForm(request.POST)
        if form.is_valid():
            change_organization_lifecycle(
                organization=organization,
                status=form.cleaned_data["status"],
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )
            messages.success(request, f"Statut Operations mis à jour pour {organization.name}.")
        else:
            messages.error(request, "La décision de modération est incomplète.")
        return redirect("operations:organizations")


@method_decorator(never_cache, name="dispatch")
class OperationsEventsView(StaffOperationsMixin, OperationsReviewRegisterMixin, TemplateView):
    template_name = "operations/events.html"
    status_field = "status"
    register_order = ("-created_at", "id")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = get_operations_events(self.request.user)
        context.update(self.register_context(
            queryset, choices=EventStatus.choices,
            search_fields=("title", "slug", "organization__name"),
            demo_prefix="metadata",
        ))
        context.update(events=context["page_obj"].object_list, moderation_form=EventModerationForm())
        return context


class EventModerationView(StaffOperationsMixin, View):
    def post(self, request, pk):
        event = get_object_or_404(get_operations_events(request.user), pk=pk)
        form = EventModerationForm(request.POST)
        if form.is_valid():
            moderate_event(
                event=event,
                action=form.cleaned_data["action"],
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )
            messages.success(request, f"Action Operations appliquée à {event.title}.")
        else:
            messages.error(request, "L'action de modération est incomplète.")
        return redirect("operations:events")


@method_decorator(never_cache, name="dispatch")
class OperationsIncidentsView(StaffOperationsMixin, TemplateView):
    template_name = "operations/incidents.html"
    page_size = 30
    status_choices = [("active", "Non clôturés"), *IncidentStatus.choices]
    population_choices = [("operational", "Hors démonstration"), ("demo", "Démonstration")]
    incident_targets = {"organization": "organisation", "activity": "activité", "occurrence": "séance", "event": "événement"}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = get_operations_incidents(self.request.user)
        status = (self.request.GET.get("status") or "").strip()
        severity = (self.request.GET.get("severity") or "").strip()
        category = (self.request.GET.get("category") or "").strip()
        population = (self.request.GET.get("population") or "").strip()
        query = (self.request.GET.get("q") or "").strip()
        target_type = (self.request.GET.get("target_type") or "").strip()
        raw_target_id = (self.request.GET.get("target_id") or "").strip()
        target_id = None
        invalid_target = False
        if target_type or raw_target_id:
            if target_type not in self.incident_targets:
                invalid_target = True
            else:
                try:
                    target_id = UUID(raw_target_id)
                except ValueError:
                    invalid_target = True
        invalid_filter = (
            invalid_target
            or (status and status not in {"active", *IncidentStatus.values})
            or (severity and severity not in IncidentSeverity.values)
            or (category and category not in IncidentCategory.values)
            or (population and population not in {"operational", "demo"})
            or len(query) > 100
        )
        if invalid_filter:
            # A malformed filter is not a request for the entire register.
            queryset = queryset.none()
        else:
            if target_id is not None:
                # Only filter the admitted incident records; never resolve a private target.
                queryset = queryset.filter(**{f"{target_type}_id": target_id})
            if status == "active":
                queryset = queryset.exclude(status__in=TERMINAL_INCIDENT_STATUSES)
            elif status:
                queryset = queryset.filter(status=status)
            if severity:
                queryset = queryset.filter(severity=severity)
            if category:
                queryset = queryset.filter(category=category)
            if population == "operational":
                queryset = _without_demo_seed(queryset)
            elif population == "demo":
                queryset = queryset.filter(metadata__seed=DEMO_SEED)
            if query:
                queryset = queryset.filter(Q(title__icontains=query) | Q(description__icontains=query))

        # List needs only these owner-approved presentation fields. Raw incident
        # description/resolution/metadata are not selected; explicit detail
        # still uses the separate owner-protected detail view.
        queryset = (
            queryset.select_related(None)
            .select_related("organization", "activity", "occurrence", "event__activity", "assigned_to")
            .only(
                "id", "title", "category", "severity", "status", "created_at",
                "organization__name", "activity__title", "event__activity__title", "assigned_to__email",
                "occurrence__label", "occurrence__start_date", "occurrence__start_time",
            )
            .annotate(
                demo_record=Case(
                    When(metadata__seed=DEMO_SEED, then=Value(True)),
                    default=Value(False), output_field=BooleanField(),
                ),
            )
            .order_by("-created_at", "id")
        )
        page = Paginator(queryset, self.page_size).get_page(self.request.GET.get("page"))
        context.update(
            incidents=page.object_list,
            page_obj=page,
            status_choices=self.status_choices,
            severity_choices=IncidentSeverity.choices,
            category_choices=IncidentCategory.choices,
            population_choices=self.population_choices,
            selected_status=status,
            selected_severity=severity,
            selected_category=category,
            selected_population=population,
            target_type=target_type if target_id is not None and not invalid_filter else "",
            target_id=str(target_id) if target_id is not None and not invalid_filter else "",
            target_label=self.incident_targets.get(target_type) if target_id is not None and not invalid_filter else "",
            query=query[:100],
            invalid_filter=invalid_filter,
            filter_query=urlencode({
                key: value for key, value in {
                    "status": status, "severity": severity, "category": category,
                    "population": population, "q": query,
                    "target_type": target_type, "target_id": str(target_id) if target_id is not None else "",
                }.items() if value and not invalid_filter
            }),
        )
        return context


@method_decorator(never_cache, name="dispatch")
class OperationsIncidentCreateView(StaffOperationsMixin, FormView):
    template_name = "operations/incident_form.html"
    form_class = OperationsIncidentCreateForm

    failure_reference = None

    def _read_failure(self):
        from core.platform_system_projection import operator_failure_reference

        params = self.request.GET
        if "failure_event" not in params and "failure_consumer" not in params:
            return False, None
        return True, operator_failure_reference(
            self.request.user, event_reference=params.get("failure_event", ""),
            consumer=params.get("failure_consumer", ""),
        )

    def get(self, request, *args, **kwargs):
        contextual, self.failure_reference = self._read_failure()
        if contextual and self.failure_reference is None:
            raise Http404("Ce traitement en échec n’est plus disponible.")
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        contextual, self.failure_reference = self._read_failure()
        if ((contextual and self.failure_reference is None)
                or (not contextual and "expected_failure_version" in request.POST)):
            return self._failure_conflict(self.get_form())
        return super().post(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        category = self.request.GET.get("category")
        if self.failure_reference is not None:
            initial["category"] = IncidentCategory.AUTOMATION
        elif category in IncidentCategory.values:
            initial["category"] = category
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["failure_reference"] = self.failure_reference
        if self.failure_reference is not None:
            context["expected_failure_version"] = (
                self.request.POST.get("expected_failure_version", "")
                if self.request.method == "POST"
                else self.failure_reference["last_changed"].isoformat()
            )
        return context

    def _failure_conflict(self, form):
        context = self.get_context_data(form=form)
        context["failure_conflict"] = True
        return self.render_to_response(context, status=409)

    def form_valid(self, form):
        if self.failure_reference is not None:
            try:
                incident = create_incident_from_failure(
                    actor=self.request.user,
                    event_reference=self.failure_reference["event_id"],
                    consumer=self.failure_reference["consumer"],
                    expected_version=self.request.POST.get("expected_failure_version", ""),
                    **form.cleaned_data,
                )
            except IncidentReviewConflict:
                return self._failure_conflict(form)
        else:
            incident = create_incident(actor=self.request.user, **form.cleaned_data)
        messages.success(self.request, "Incident Operations créé.")
        return redirect("operations:incident-detail", pk=incident.pk)


@method_decorator(never_cache, name="dispatch")
class OperationsIncidentDetailView(StaffOperationsMixin, TemplateView):
    template_name = "operations/incident_detail.html"

    def _incident(self):
        return get_object_or_404(get_operations_incidents(self.request.user), pk=self.kwargs["pk"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        incident = self._incident()
        context["incident"] = incident
        context["form"] = OperationsIncidentUpdateForm(instance=incident)
        return context

    def post(self, request, *args, **kwargs):
        incident = self._incident()
        form = OperationsIncidentUpdateForm(request.POST, instance=incident)
        if form.is_valid():
            try:
                update_incident(
                    incident=incident,
                    actor=request.user,
                    status=form.cleaned_data["status"],
                    severity=form.cleaned_data["severity"],
                    assigned_to=form.cleaned_data["assigned_to"],
                    resolution=form.cleaned_data["resolution"],
                    expected_version=form.cleaned_data["expected_version"],
                )
            except IncidentReviewConflict as exc:
                # Display the latest persisted record and a new, unbound review
                # form. Keep the operator's proposed note separate from it.
                context = self.get_context_data()
                context.update(review_conflict="; ".join(exc.messages),
                               attempted_resolution=form.cleaned_data["resolution"])
                return self.render_to_response(context, status=409)
            messages.success(request, "Incident Operations mis à jour.")
            return redirect("operations:incident-detail", pk=incident.pk)
        # ModelForm validation changes its instance in memory. This is input,
        # not the persisted incident state displayed beside the form.
        return self.render_to_response({"incident": self._incident(), "form": form}, status=400)


@method_decorator(never_cache, name="dispatch")
class ModerationQueueView(StaffOperationsMixin, TemplateView):
    template_name = "operations/moderation.html"
    page_size = 30
    status_choices = [("", "Ouverts / en revue"), ("all", "Tous"), *ModerationStatus.choices]

    def get_context_data(self, **kwargs):
        from core.platform_presentation import platform_modules_for

        context = super().get_context_data(**kwargs)
        actor = self.request.user
        queryset = get_moderation_cases(actor)
        status = (self.request.GET.get("status") or "").strip()
        target = (self.request.GET.get("target") or "").strip()
        query = (self.request.GET.get("q") or "").strip()
        invalid_filter = (
            status not in {"", "all", *ModerationStatus.values}
            or target not in {"", *ModerationTarget.values}
            or len(query) > 100
        )
        if invalid_filter:
            queryset = queryset.none()
        else:
            if not status:
                queryset = queryset.filter(status__in=[ModerationStatus.OPEN, ModerationStatus.REVIEWING])
            elif status != "all":
                queryset = queryset.filter(status=status)
            if target:
                queryset = queryset.filter(target_type=target)
            if query:
                queryset = queryset.filter(
                    Q(target_type=ModerationTarget.ORGANIZATION, organization__name__icontains=query)
                    | Q(target_type=ModerationTarget.EVENT, event__activity__title__icontains=query)
                )
        queryset = (
            queryset.select_related(None)
            .select_related("organization", "event__activity", "opened_by")
            .only(
                "id", "target_type", "status", "severity", "reason", "outcome",
                "created_at", "closed_at", "organization__name", "event__activity__title",
                "opened_by__first_name", "opened_by__last_name", "opened_by__username",
            )
            .order_by("-created_at", "-pk")
        )
        page = Paginator(queryset, self.page_size).get_page(self.request.GET.get("page"))
        cases = list(page.object_list)
        modules = platform_modules_for(actor)
        if any(module["key"] == "operations" for module in modules):
            # Target access is independently admitted by the existing owner selectors.
            organization_ids = {
                row.organization_id for row in cases
                if row.target_type == ModerationTarget.ORGANIZATION and row.organization_id
            }
            event_ids = {
                row.event_id for row in cases
                if row.target_type == ModerationTarget.EVENT and row.event_id
            }
            allowed_orgs = set(get_operations_organizations(actor).filter(
                pk__in=organization_ids,
            ).values_list("pk", flat=True))
            allowed_events = set(get_operations_events(actor).filter(
                pk__in=event_ids,
            ).values_list("pk", flat=True))
            for row in cases:
                if row.target_type == ModerationTarget.ORGANIZATION and row.organization_id in allowed_orgs:
                    row.investigation_url = reverse("platform_web:investigation-space", args=[row.organization_id])
                elif row.target_type == ModerationTarget.EVENT and row.event_id in allowed_events:
                    row.investigation_url = reverse("platform_web:investigation-event", args=[row.event_id])
        context.update(
            cases=cases,
            page_obj=page,
            status_choices=self.status_choices,
            target_choices=ModerationTarget.choices,
            selected_status=status,
            selected_target=target,
            query=query[:100],
            invalid_filter=invalid_filter,
            filter_query=urlencode({
                key: value for key, value in {"status": status, "target": target, "q": query}.items()
                if value and not invalid_filter
            }),
            platform_modules=modules,
            platform_page="operations",
            platform_heading="Modération",
        )
        return context
