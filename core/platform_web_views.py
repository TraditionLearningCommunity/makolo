"""Web-first operator presentation; all facts and authority belong to owners."""
from datetime import timedelta
from uuid import UUID

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect
from operations.forms import EventModerationForm, OrganizationReviewForm
from operations.services import change_organization_lifecycle, moderate_event, audit_action
from operations.selectors import get_operations_events
from operations.permissions import user_can_access_operations
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.generic import TemplateView

from authorization.constants import PermissionCode
from authorization.services import can
from core.platform_presentation import platform_modules_for
from interoperability.presentation import present_connection
from intelligence.connection_web import connection_form_context, handle_connection_form
from intelligence.models import ProviderScope
from interoperability.platform_projection import build_platform_interoperability_payload
from operations.product_overview import build_product_operations_overview, operator_worker_observation
from operations.selectors import (
    get_operations_audit_logs, get_operations_incidents,
    get_operations_organizations, get_worker_heartbeats,
)


def _exact_reference(value):
    """Canonical UUID copied from an owner record, not a partial identifier."""
    try:
        reference = UUID(value)
    except (TypeError, ValueError, AttributeError):
        return None
    return reference if str(reference) == value.lower() else None


def _recognition_policy_allowed(actor):
    """The investigation and owner catalogue share the same policy scope."""
    return any(can(actor, code) for code in (
        PermissionCode.PLATFORM_RECOGNITION_VIEW,
        PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE,
        PermissionCode.PLATFORM_RECOGNITION_POLICY_PUBLISH,
    ))


class PlatformView(LoginRequiredMixin, TemplateView):
    login_url = "core:login"
    template_name = "platform/page.html"
    module = None
    page = "overview"
    heading = "Vue d’ensemble"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.platform_modules = platform_modules_for(request.user)
        if not self.platform_modules or (
            self.module and self.module not in {item["key"] for item in self.platform_modules}
        ):
            raise PermissionDenied("Autorité Platform requise.")
        response = super().dispatch(request, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            platform_modules=self.platform_modules,
            platform_page=self.page,
            platform_heading=self.heading,
        )
        return context


class PlatformHomeView(PlatformView):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        modules = {row["key"] for row in self.platform_modules}
        if "operations" in modules:
            context["overview"] = build_product_operations_overview(self.request.user)
        else:
            context["limited_operator"] = True
        return context


class PlatformOperationsView(PlatformView):
    module = "operations"
    page = "operations"
    heading = "Opérations"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["overview"] = build_product_operations_overview(self.request.user)
        context["trust_review_allowed"] = can(self.request.user, PermissionCode.PLATFORM_TRUST_REVIEW)
        return context


class PlatformSystemView(PlatformView):
    module = "operations"
    page = "system"
    heading = "État du runtime"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["overview"] = build_product_operations_overview(self.request.user)
        context.update(operator_worker_observation(
            self.request.user, at=context["overview"]["generated_at"],
            status=self.request.GET.get("presence", ""), page=self.request.GET.get("worker_page"),
        ))
        from core.platform_system_projection import operator_event_status
        context["domain_events"] = operator_event_status(self.request.user)
        return context


class PlatformSystemFailureRegisterView(PlatformView):
    module = "operations"
    page = "system"
    heading = "Échecs de traitement"
    template_name = "platform/system_failure_register.html"
    http_method_names = ["get", "head", "options"]

    def get_context_data(self, **kwargs):
        from core.platform_system_projection import operator_failed_event_page

        context = super().get_context_data(**kwargs)
        context.update(operator_failed_event_page(
            self.request.user,
            event_reference=self.request.GET.get("event", ""),
            consumer=self.request.GET.get("consumer", ""),
            page=self.request.GET.get("page"),
        ))
        return context


class PlatformAuditView(PlatformView):
    module = "operations"
    page = "audit"
    heading = "Journal opérateur"

    def get(self, request, *args, **kwargs):
        from core.platform_audit_projection import InvalidAuditCriteria
        from django.http import HttpResponseBadRequest

        try:
            return super().get(request, *args, **kwargs)
        except InvalidAuditCriteria:
            return HttpResponseBadRequest("Cette suite du journal n’est plus disponible.")

    def get_context_data(self, **kwargs):
        from core.platform_audit_projection import build_platform_audit_page

        context = super().get_context_data(**kwargs)
        context.update(build_platform_audit_page(
            self.request.user,
            target_type=self.request.GET.get("target_type") or "",
            target_id=self.request.GET.get("target_id") or "",
            before=self.request.GET.get("before") or "",
        ))
        return context


class PlatformInvestigateView(PlatformView):
    """Permission-first owner federation; never retrieve unscoped Profile/PII."""
    module = None
    page = "investigate"
    heading = "Investiguer"
    page_size = 20
    max_page = 100

    def get_context_data(self, **kwargs):
        from django.db.models import Q

        context = super().get_context_data(**kwargs)
        q = (self.request.GET.get("q") or "").strip()[:100]
        try:
            page_number = max(1, min(self.max_page, int(self.request.GET.get("page") or "1")))
        except ValueError:
            page_number = 1
        reference = _exact_reference(q)
        context["query"] = q
        context["investigation_exact_reference"] = reference is not None
        if reference is not None:
            page_number = 1
        context["investigation_page"] = page_number
        allowed = {item["key"] for item in self.platform_modules}
        context["operations_search_allowed"] = "operations" in allowed
        context["opportunity_search_allowed"] = "opportunity_curation" in allowed
        context["recognition_search_allowed"] = _recognition_policy_allowed(self.request.user)
        context["can_opportunity_merge"] = can(self.request.user, PermissionCode.OPPORTUNITIES_MERGE)
        more = False
        offset = (page_number - 1) * self.page_size

        def matches(queryset, text_query):
            # The canonical identifier is exact, never a fallback text search.
            return queryset.filter(pk=reference) if reference is not None else queryset.filter(text_query)

        def page_rows(key, queryset):
            nonlocal more
            rows = list(queryset[offset:offset + self.page_size + 1])
            more |= len(rows) > self.page_size
            context[key] = rows[:self.page_size]

        if q:
            if context["operations_search_allowed"]:
                page_rows(
                    "investigation_spaces",
                    matches(
                        get_operations_organizations(self.request.user).only("id", "name", "lifecycle"),
                        Q(name__icontains=q) | Q(slug__icontains=q),
                    ).order_by("name", "pk"),
                )
                page_rows(
                    "investigation_incidents",
                    matches(
                        get_operations_incidents(self.request.user).select_related(None).only(
                            "id", "title", "severity", "status",
                        ),
                        Q(title__icontains=q),
                    ).order_by("-created_at", "pk"),
                )
                page_rows(
                    "investigation_events",
                    matches(
                        get_operations_events(self.request.user).select_related(None).prefetch_related(None)
                        .select_related("activity").only(
                            "id", "activity__id", "activity__title", "activity__status", "activity__visibility",
                        ),
                        Q(title__icontains=q),
                    ).order_by("-created_at", "pk"),
                )
            if context["opportunity_search_allowed"]:
                from opportunities.models import Opportunity
                page_rows(
                    "investigation_opportunities",
                    matches(
                        Opportunity.objects.select_related("current_revision").only(
                            "id", "publication_status", "current_revision__id", "current_revision__title",
                        ),
                        Q(current_revision__title__icontains=q),
                    ).order_by("current_revision__title", "pk"),
                )
            if context["recognition_search_allowed"]:
                from recognition.models import RecognitionPolicy
                page_rows(
                    "investigation_policies",
                    matches(
                        RecognitionPolicy.objects.only("id", "name", "code", "version", "status"),
                        Q(name__icontains=q),
                    ).order_by("name", "pk"),
                )
            if page_number > 1:
                context["investigation_previous"] = page_number - 1
            if more and page_number < self.max_page:
                context["investigation_next"] = page_number + 1
            elif more:
                context["investigation_limit_reached"] = True
        context["investigation_has_sources"] = bool(
            context["operations_search_allowed"] or context["opportunity_search_allowed"]
            or context["recognition_search_allowed"]
        )
        context["coverage"] = (
            "Recherche owner-fédérée partielle : titres, noms et références UUID exactes des éléments autorisés. "
            "Aucun Profile, Payment, Evidence, "
            "Credential ou contenu privé n'est indexé."
        )
        return context


class PlatformSpaceInvestigationView(PlatformView):
    module = "operations"
    page = "investigation_detail"
    heading = "Investigation Space"
    template_name = "platform/investigation_detail.html"

    def get_context_data(self, **kwargs):
        from operations.selectors import get_moderation_cases
        from activities.models import Activity
        context = super().get_context_data(**kwargs)
        space = get_object_or_404(get_operations_organizations(self.request.user), pk=self.kwargs["pk"])
        activities = Paginator(Activity.objects.filter(space=space)
            .only("id", "title", "status").order_by("title", "pk"), 30).get_page(
                self.request.GET.get("activity_page"))
        # Retain the existing owner selector and Space boundary. No venue,
        # creator, or occurrence prefetch is needed for the linked event list.
        events = Paginator(get_operations_events(self.request.user).filter(organization=space)
            .select_related(None).prefetch_related(None).select_related("activity").only(
                "id", "activity__id", "activity__title", "activity__status", "activity__visibility",
            ).order_by("-created_at", "-pk"), 30).get_page(self.request.GET.get("event_page"))
        context.update(
            target_kind="space",
            target=space,
            target_state=space.get_lifecycle_display(),
            incident_history_allowed=user_can_access_operations(self.request.user),
            activity_page=activities, activity_rows=activities.object_list,
            event_page=events, event_rows=events.object_list,
            incident_rows=get_operations_incidents(self.request.user).filter(organization=space)[:30],
            moderation_rows=get_moderation_cases(self.request.user).filter(organization=space)[:30],
            audit_rows=get_operations_audit_logs(self.request.user).filter(
                target_type="organization", target_id=str(space.pk)
            ).order_by("-created_at")[:30],
        )
        if can(self.request.user, PermissionCode.PLATFORM_TRUST_REVIEW):
            from trust.models import VerificationClaim, Report
            context["trust_review_allowed"] = True
            context["trust_claims"] = VerificationClaim.objects.filter(subject_space=space).only("id", "claim_type", "status")[:20]
            context["trust_reports"] = Report.objects.filter(space=space).only("id", "category", "status")[:20]
        if can(self.request.user, PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW):
            from subscriptions.runtime_models import Subscription
            context["space_subscription"] = Subscription.objects.filter(space=space).first()
        return context


class PlatformEventInvestigationView(PlatformView):
    module = "operations"
    page = "investigation_detail"
    heading = "Investigation Event"

    template_name = "platform/investigation_detail.html"

    def get_context_data(self, **kwargs):
        from operations.selectors import get_moderation_cases
        from activities.models import Occurrence
        context = super().get_context_data(**kwargs)
        # The event page needs only the owner title and state; avoid loading
        # every occurrence once and again in the bounded presentation.
        event = get_object_or_404(get_operations_events(self.request.user)
            .select_related(None).prefetch_related(None).select_related("activity").only(
                "id", "activity__id", "activity__title", "activity__status", "activity__visibility",
            ), pk=self.kwargs["pk"])
        occurrences = Paginator(Occurrence.objects.filter(activity_id=event.activity_id).only(
            "id", "label", "status", "start_at", "start_date",
        ).order_by("-start_date", "-start_time", "-pk"), 30).get_page(self.request.GET.get("occurrence_page"))
        context.update(
            target_kind="event",
            target=event,
            target_state=f"{event.status} · {event.visibility}",
            incident_history_allowed=user_can_access_operations(self.request.user),
            occurrence_page=occurrences, occurrence_rows=occurrences.object_list,
            incident_rows=get_operations_incidents(self.request.user).filter(
                event=event
            )[:30],
            moderation_rows=get_moderation_cases(self.request.user).filter(event=event)[:30],
            audit_rows=get_operations_audit_logs(self.request.user).filter(
                target_type="event", target_id=str(event.pk)
            ).order_by("-created_at")[:30],
        )
        return context


class PlatformInteroperabilityView(PlatformView):
    module = "interoperability"
    page = "interoperability"
    heading = "Connexions"

    def get_context_data(self, **kwargs):
        if not can(self.request.user, PermissionCode.PLATFORM_MANAGE):
            raise PermissionDenied("Autorité Platform requise.")
        context = super().get_context_data(**kwargs)
        payload = build_platform_interoperability_payload(self.request.user, request=self.request)
        context["interoperability"] = payload
        context["connections"] = [present_connection(row) for row in payload["connections"]]
        context["domain_integrations"] = payload["domain_integrations"]
        context.update(connection_form_context())
        return context
    def post(self, request, *args, **kwargs):
        if not can(request.user, PermissionCode.PLATFORM_MANAGE):
            raise PermissionDenied("Autorité Platform requise.")
        return handle_connection_form(
            request, scope=ProviderScope.PLATFORM,
        )





class PlatformTrustView(PlatformView):
    module = "trust_review"
    page = "trust"
    heading = "Confiance"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from core.platform_trust_queue import build_trust_queue
        context.update(build_trust_queue(self.request.user, self.request.GET))
        return context


class PlatformCurationView(PlatformView):
    module = "opportunity_curation"
    page = "curation"
    heading = "Curation"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from core.platform_curation_queue import build_curation_queue
        # The inherited merge detail has its own working context. Do not
        # query every editorial lane while confirming an individual merge.
        if self.page == "curation":
            context.update(build_curation_queue(self.request.user, self.request.GET))
        else:
            context["can_opportunity_merge"] = can(
                self.request.user, PermissionCode.OPPORTUNITIES_MERGE
            )
        return context



class PlatformOpportunityMergeView(PlatformCurationView):
    page = "opportunity_merge"
    heading = "Fusionner deux Opportunities"
    template_name = "platform/opportunity_merge.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not can(request.user, PermissionCode.OPPORTUNITIES_MERGE):
            raise PermissionDenied("Autorité de fusion Opportunity requise.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        from opportunities.models import Opportunity, OpportunityPublicationStatus
        context = super().get_context_data(**kwargs)
        canonical = get_object_or_404(Opportunity.objects.select_related("current_revision"), pk=self.kwargs["pk"])
        context["canonical"] = canonical
        from core.platform_curation_queue import opportunity_catalogue_queryset
        query = (self.request.GET.get("q") or "").strip()[:100]
        candidates = opportunity_catalogue_queryset(query, exact_reference=True).exclude(
            publication_status=OpportunityPublicationStatus.MERGED,
        ).exclude(pk=canonical.pk).order_by("-updated_at", "pk")
        page = Paginator(candidates, 25).get_page(self.request.GET.get("page"))
        context["query"] = query
        context["candidate_page"] = page
        context["candidates"] = [
            {"id": str(item.pk), "version": item.updated_at.isoformat(),
             "label": item.current_revision.title if item.current_revision else "",
             "latest_label": item.latest_revision_title or "",
             "status": item.get_publication_status_display()}
            for item in page
        ]
        context["canonical_version"] = canonical.updated_at.isoformat()
        return context

    def post(self, request, *args, **kwargs):
        from opportunities.models import Opportunity, OpportunityPublicationStatus
        from opportunities.services import merge_opportunities
        from django import forms
        class DecisionForm(forms.Form):
            duplicate = forms.CharField(max_length=240)
            expected_canonical = forms.CharField(max_length=180)
            reason = forms.CharField(min_length=5, max_length=2000)
            confirm = forms.BooleanField()
        form = DecisionForm(request.POST)
        if not form.is_valid():
            return self.render_to_response(
                {**self.get_context_data(), "error_message": "Fusion, motif et confirmation explicite requis."},
                status=400,
            )
        data = form.cleaned_data
        try:
            from uuid import UUID
            duplicate_id, duplicate_version = data["duplicate"].split("|", 1)
            duplicate_id = UUID(duplicate_id)
        except (ValueError, AttributeError):
            return self.render_to_response(
                {**self.get_context_data(), "error_message": "Choisissez un doublon valide dans la liste."},
                status=400,
            )
        if duplicate_id == self.kwargs["pk"]:
            return self.render_to_response(
                {**self.get_context_data(), "error_message": "Survivant et doublon doivent être différents."},
                status=400,
            )
        with transaction.atomic():
            locked = list(Opportunity.objects.select_for_update().filter(
                pk__in=(self.kwargs["pk"], duplicate_id)
            ).order_by("pk"))
            objects = {row.pk: row for row in locked}
            canonical = objects.get(self.kwargs["pk"])
            duplicate = objects.get(duplicate_id)
            if not canonical or not duplicate:
                raise Http404
            if not can(request.user, PermissionCode.OPPORTUNITIES_MERGE):
                raise PermissionDenied("Autorité de fusion révoquée.")
            if (str(canonical.updated_at.isoformat()) != data["expected_canonical"]
                or str(duplicate.updated_at.isoformat()) != duplicate_version
                or canonical.publication_status == OpportunityPublicationStatus.MERGED
                or duplicate.publication_status == OpportunityPublicationStatus.MERGED):
                return self.render_to_response(
                    {**self.get_context_data(), "error_message": "Les Opportunities ont changé ; actualisez avant la fusion."},
                    status=409,
                )
            try:
                merged = merge_opportunities(canonical=canonical, duplicate=duplicate, actor=request.user)
            except ValidationError as exc:
                return self.render_to_response(
                    {**self.get_context_data(), "error_message": "; ".join(exc.messages)},
                    status=409,
                )
            audit_action(
                actor=request.user, action="opportunity.merge_decision",
                target_type="opportunity", target_id=duplicate.pk,
                summary="Fusion Opportunity confirmée",
                before={"duplicate": str(duplicate.pk), "status": duplicate.publication_status},
                after={"survivor": str(canonical.pk), "status": merged.publication_status},
                metadata={"reason": data["reason"]},
            )
        messages.success(request, "Fusion confirmée par le domaine Opportunity.")
        return redirect("platform_web:curation")


class PlatformSubscriptionsView(PlatformView):
    module = "subscriptions"
    page = "subscriptions"
    heading = "Gouvernance des abonnements"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        effective = set(next(
            item["capabilities"] for item in self.platform_modules if item["key"] == "subscriptions"
        ))
        context["catalog_allowed"] = bool(effective & {
            PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_VIEW,
            PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE,
        })
        context["support_allowed"] = bool(effective & {
            PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW,
            PermissionCode.PLATFORM_SUBSCRIPTIONS_MANAGE,
        })
        context["review_allowed"] = PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE in effective
        context["grant_allowed"] = PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE in effective
        # Query each owner only after its dedicated Permission. No fallback
        # to personal/Space subscription authority for a Platform view.
        if context["catalog_allowed"]:
            from subscriptions.models import SubscriptionPlan
            context["subscription_plans"] = (
                SubscriptionPlan.objects.select_related("current_version")
                .order_by("subject_type", "code")[:30]
            )
        if context["support_allowed"]:
            from subscriptions.runtime_models import Subscription
            context["subscription_rows"] = (
                Subscription.objects.select_related("space")
                .order_by("-created_at")[:40]
            )
        if context["review_allowed"]:
            from subscriptions.review_services import pending_platform_reviews
            context["subscription_reviews"] = (
                pending_platform_reviews(actor=self.request.user)
                .select_related("transition", "plan_requirement")
                .order_by("created_at", "pk")[:30]
            )
        return context


class PlatformRecognitionView(PlatformView):
    module = "recognition_governance"
    page = "recognition"
    heading = "Gouvernance Recognition"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from recognition.models import (
            AchievementDefinition, RecognitionLedgerEntry, RecognitionPolicy, RewardDefinition,
        )
        actor = self.request.user
        context["can_simulate"] = can(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE)
        context["can_publish"] = can(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_PUBLISH)
        context["policy_allowed"] = _recognition_policy_allowed(actor)
        context["rewards_allowed"] = can(actor, PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE)
        if context["rewards_allowed"]:
            from recognition.models import RecognitionCreditValuation
            value = RecognitionCreditValuation.objects.filter(pk=1).first()
            context["credit_valuation"] = value
            context["credit_valuation_version"] = str(value.version) if value else "0"

        context["achievements_allowed"] = can(actor, PermissionCode.PLATFORM_RECOGNITION_ACHIEVEMENTS_MANAGE)
        context["audit_allowed"] = can(actor, PermissionCode.PLATFORM_RECOGNITION_AUDIT_VIEW)
        if context["policy_allowed"]:
            from django.core.paginator import Paginator
            from django.db.models import Q
            from recognition.models import PolicyStatus

            policy_query = self.request.GET.get("policy_q", "").strip()[:180]
            policy_status = self.request.GET.get("policy_status", "")
            if policy_status not in PolicyStatus.values:
                policy_status = ""
            policies = RecognitionPolicy.objects.order_by("code", "-version", "pk")
            if policy_query:
                reference = _exact_reference(policy_query)
                if reference is not None:
                    policies = policies.filter(pk=reference)
                else:
                    matches = Q(name__icontains=policy_query) | Q(code__icontains=policy_query)
                    code, separator, version = policy_query.rpartition(":v")
                    if separator and code and version.isascii() and version.isdigit() and len(version) <= 9:
                        matches |= Q(code=code, version=int(version))
                    policies = policies.filter(matches)
            if policy_status:
                policies = policies.filter(status=policy_status)
            context.update(
                policies=Paginator(policies, 40).get_page(self.request.GET.get("policy_page")),
                policy_query=policy_query,
                policy_status=policy_status,
                policy_status_choices=PolicyStatus.choices,
            )
        if context["rewards_allowed"]:
            context["reward_catalogue"] = self._availability_catalogue(
                RewardDefinition.objects.order_by("name", "code", "-version", "pk"),
                prefix="reward", label="Récompenses", versioned=True,
            )
            context["rewards"] = context["reward_catalogue"]["page"]
        if context["achievements_allowed"]:
            context["achievement_catalogue"] = self._availability_catalogue(
                AchievementDefinition.objects.order_by("name", "code", "pk"),
                prefix="achievement", label="Distinctions",
            )
            context["achievements"] = context["achievement_catalogue"]["page"]
        if context["audit_allowed"]:
            from django.core.paginator import Paginator
            from operations.models import OperationsAuditLog

            # Only the fields already displayed in each authorized history.
            # No account, personal ledger actor, target or audit payload is projected.
            ledger = RecognitionLedgerEntry.objects.only(
                "id", "kind", "points", "policy_version", "created_at",
            ).order_by("-created_at", "-pk")
            actions = OperationsAuditLog.objects.filter(action__startswith="recognition.").select_related(
                "actor",
            ).only(
                "id", "action", "created_at", "actor__id", "actor__username",
                "actor__first_name", "actor__last_name",
            ).order_by("-created_at", "-pk")
            context["recognition_actions"] = Paginator(actions, 50).get_page(
                self.request.GET.get("recognition_actions_page"))
            context["recognition_ledger"] = Paginator(ledger, 50).get_page(
                self.request.GET.get("recognition_ledger_page"))

        # Preserve separate, already-authorized families when another filter is submitted.
        filters = {}
        if context["audit_allowed"]:
            filters.update(
                recognition_actions_page=context["recognition_actions"].number,
                recognition_ledger_page=context["recognition_ledger"].number,
            )
        if context["policy_allowed"]:
            filters.update(policy_q=context["policy_query"], policy_status=context["policy_status"],
                           policy_page=context["policies"].number)
        for kind in ("reward", "achievement"):
            catalogue = context.get(f"{kind}_catalogue")
            if catalogue:
                filters.update({f"{kind}_q": catalogue["query"],
                                f"{kind}_status": catalogue["status"],
                                f"{kind}_page": catalogue["page"].number})
        for kind in ("reward", "achievement"):
            catalogue = context.get(f"{kind}_catalogue")
            if catalogue:
                catalogue["other_filters"] = [(key, value) for key, value in filters.items()
                                               if not key.startswith(f"{kind}_") and value]
        context["policy_other_filters"] = [(key, value) for key, value in filters.items()
                                           if not key.startswith("policy_") and value]
        return context

    def _availability_catalogue(self, definitions, *, prefix, label, versioned=False):
        from django.core.paginator import Paginator
        from django.db.models import Q

        query = self.request.GET.get(f"{prefix}_q", "").strip()[:180]
        status = self.request.GET.get(f"{prefix}_status", "")
        if status not in ("active", "inactive"):
            status = ""
        if query:
            reference = _exact_reference(query) if versioned else None
            if reference is not None:
                definitions = definitions.filter(pk=reference)
            else:
                matches = Q(name__icontains=query) | Q(code__icontains=query)
                if versioned:
                    code, separator, version = query.rpartition(":v")
                    if separator and code and version.isascii() and version.isdigit() and len(version) <= 9:
                        matches |= Q(code=code, version=int(version))
                definitions = definitions.filter(matches)
        if status:
            definitions = definitions.filter(is_active=status == "active")
        return {
            "prefix": prefix, "label": label, "versioned": versioned,
            "query": query, "status": status,
            "page": Paginator(definitions, 40).get_page(self.request.GET.get(f"{prefix}_page")),
        }


class PlatformRecognitionCreditValuationView(PlatformRecognitionView):
    """Operator decision; the user-facing withdrawal remains disabled."""

    def post(self, request, *args, **kwargs):
        if not can(request.user, PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE):
            raise PermissionDenied("Gestion des crédits non autorisée.")
        if request.POST.get("confirm") != "1" or request.POST.get("active") not in {"0", "1"}:
            return self.render_to_response(self.get_context_data(
                valuation_error="Confirmez l'état souhaité."
            ), status=400)
        from recognition.governance_services import configure_credit_valuation
        try:
            configure_credit_valuation(
                actor=request.user,
                expected_version=request.POST.get("expected_version", ""),
                amount_per_credit=request.POST.get("amount_per_credit", ""),
                currency=request.POST.get("currency", ""),
                activate=request.POST["active"] == "1",
                reason=request.POST.get("reason", ""),
            )
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(
                valuation_error="; ".join(exc.messages),
            ), status=409)
        messages.success(request, "Valorisation des crédits mise à jour.")
        return redirect("platform_web:recognition")


class PlatformRecognitionSimulationView(PlatformView):
    module = "recognition_governance"
    page = "recognition_simulation"
    heading = "Simulation Recognition"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not can(request.user, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE):
            raise PermissionDenied("Permission de simulation Recognition requise.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from recognition.models import PolicyStatus, RecognitionPolicy
        from recognition.simulation import simulate_policy
        policy = get_object_or_404(
            RecognitionPolicy.objects.filter(
                status__in=(PolicyStatus.DRAFT, PolicyStatus.SIMULATED)
            ), pk=self.kwargs["pk"]
        )
        now = timezone.now()
        context["policy"] = policy
        context["simulation"] = simulate_policy(
            policy=policy, starts_at=now - timedelta(days=30), ends_at=now
        )
        context["simulated_at"] = now
        return context


class PlatformDecisionView(PlatformView):
    """Consequence-first POST-only mutations through canonical Operations services."""
    module = "operations"
    page = "decision"
    template_name = "platform/decision.html"

    def get_subject(self, request):
        raise NotImplementedError

    def version_values(self, subject):
        return [subject.updated_at.isoformat()]

    def current_version(self, subject):
        """Sign the observed owner revision, actor and target for a stale-form guard."""
        from django.core.signing import Signer

        return Signer(salt="makolo-platform-decision-v1").sign_object([
            str(self.request.user.pk), self.__class__.__name__, str(subject.pk),
            self.current_state(subject), *self.version_values(subject),
        ])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["subject"] = self.get_subject(self.request)
        context["form"] = self.form_class()
        context["expected_state"] = self.current_state(context["subject"])
        context["expected_version"] = self.current_version(context["subject"])
        context["impact"] = self.impact
        context["back_url"] = "/platform/operations/"
        return context

    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST)
        if not form.is_valid() or request.POST.get("confirm") != "1":
            return self.render_to_response(
                {**self.get_context_data(), "form": form,
                 "error_message": "Choisissez une action, donnez une raison et confirmez la conséquence."},
                status=400,
            )
        with transaction.atomic():
            # Lock the owner row before comparing expected state and mutating.
            subject = self.lock_subject(request)
            if not can(request.user, PermissionCode.PLATFORM_MANAGE):
                raise PermissionDenied("Permission Operations révoquée.")
            before = self.current_state(subject)
            if (before != request.POST.get("expected_state")
                    or self.current_version(subject) != request.POST.get("expected_version")):
                return self.render_to_response(
                    {**self.get_context_data(), "form": form,
                     "error_message": "La réalité a changé depuis son ouverture. Actualisez avant de décider."},
                    status=409,
                )
            try:
                result = self.apply_decision(subject, form.cleaned_data, request.user)
            except ValidationError as exc:
                return self.render_to_response(
                    {**self.get_context_data(), "form": form,
                     "error_message": "; ".join(exc.messages)},
                    status=409,
                )
            after = self.current_state(result)
        messages.success(request, f"Action confirmée : {before} → {after}.")
        return redirect(request.path)


class PlatformSpaceDecisionView(PlatformDecisionView):
    heading = "Décision sur un Espace"
    form_class = OrganizationReviewForm
    impact = "Suspendre retire l'Espace de l'activité normale. Archiver le retire des usages courants ; restaurer le rend de nouveau actif selon les règles owner."

    def get_subject(self, request):
        return get_object_or_404(
            get_operations_organizations(request.user), pk=self.kwargs["pk"]
        )

    def lock_subject(self, request):
        from organizations.models import Organization
        return get_object_or_404(
            Organization.objects.select_for_update(), pk=self.kwargs["pk"]
        )

    def current_state(self, subject):
        return subject.lifecycle

    def apply_decision(self, subject, data, actor):
        if subject.lifecycle == data["status"]:
            raise ValidationError("Cette décision est déjà appliquée.")
        result = change_organization_lifecycle(
            organization=subject, status=data["status"], actor=actor,
            reason=data["reason"],
        )
        audit_action(
            actor=actor, action="platform.space_lifecycle_decision",
            target_type="organization", target_id=result.pk,
            summary="Décision de lifecycle via Makolo Platform",
            before={"lifecycle": subject.lifecycle}, after={"lifecycle": result.lifecycle},
            metadata={"reason": data["reason"]},
        )
        return result


class PlatformEventDecisionView(PlatformDecisionView):
    heading = "Modération Event"
    form_class = EventModerationForm
    impact = "Retirer de la découverte ou rendre privé réduit la visibilité ; annuler affecte la réalisation de l'Event ; restaurer la visibilité n'annule pas une annulation métier."

    def get_subject(self, request):
        return get_object_or_404(
            get_operations_events(request.user), pk=self.kwargs["pk"]
        )

    def lock_subject(self, request):
        from activities.models import Activity
        from events.models import Event
        event = get_object_or_404(
            Event.objects.select_for_update(), pk=self.kwargs["pk"]
        )
        # Event status and visibility belong to Activity, not the Event row.
        event.activity = Activity.objects.select_for_update().get(pk=event.activity_id)
        return event

    def version_values(self, subject):
        # Event status and visibility come from the Activity owner. Include
        # both owner revisions, not the Event timestamp alone.
        return [subject.updated_at.isoformat(), str(subject.activity_id),
                subject.activity.updated_at.isoformat()]

    def current_state(self, subject):
        return f"{subject.status}:{subject.visibility}"

    def apply_decision(self, subject, data, actor):
        from events.models import EventStatus, EventVisibility
        if ((data["action"] == "unlist" and subject.visibility == EventVisibility.UNLISTED)
            or (data["action"] == "private" and subject.visibility == EventVisibility.PRIVATE)
            or (data["action"] == "cancel" and subject.status == EventStatus.CANCELLED)
            or (data["action"] == "restore_public" and subject.visibility == EventVisibility.PUBLIC)):
            raise ValidationError("Cette décision est déjà appliquée.")
        return moderate_event(
            event=subject, action=data["action"], actor=actor,
            reason=data["reason"],
        )


class PlatformRecognitionActionView(PlatformView):
    module = "recognition_governance"
    template_name = "platform/recognition_action.html"
    page = "recognition_action"
    heading = "Décision Recognition"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.action = kwargs["action"]
        if self.action not in {"simulate", "publish"}:
            raise Http404
        code = (PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE
                if self.action == "simulate" else PermissionCode.PLATFORM_RECOGNITION_POLICY_PUBLISH)
        if not can(request.user, code):
            raise PermissionDenied("Autorité Recognition requise.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from recognition.models import RecognitionPolicy
        policy = get_object_or_404(RecognitionPolicy, pk=self.kwargs["pk"])
        from recognition.governance_services import (
            _boundary, policy_configuration_fingerprint, policy_publication_review,
        )
        review = None
        if self.action == "publish":
            from recognition.models import RecognitionCursor
            from recognition.runtime import active_policy
            cursor = RecognitionCursor.objects.filter(pk="recognition-v1").first()
            now = timezone.now()
            proposed = max(now, policy.effective_from or now)
            context["active_policy"] = active_policy(at=now)
            context["publication_boundary"] = (
                _boundary(cursor=cursor, target=proposed) if cursor else proposed
            )
            context["publication_requires_schedule"] = bool(cursor or policy.effective_from and policy.effective_from > now)
            review = policy_publication_review(actor=self.request.user, policy=policy)
        context.update(
            policy=policy,
            expected_configuration=review["confirmation"] if review else policy_configuration_fingerprint(policy),
            publication_review=review,
            recognition_action=self.action,
            impact=(
                "La simulation examine les faits disponibles sans publier ni attribuer de crédits."
                if self.action == "simulate" else
                "La publication active ou planifie la politique. Elle peut remplacer la politique en vigueur."
            ),
        )
        return context

    def post(self, request, *args, **kwargs):
        if request.POST.get("confirm") != "1":
            return self.render_to_response(
                {**self.get_context_data(), "error_message": "Confirmation explicite requise."},
                status=400,
            )
        from recognition.governance_services import record_policy_simulation, publish_policy_for_actor
        try:
            if self.action == "simulate":
                result = record_policy_simulation(
                    actor=request.user, policy_id=self.kwargs["pk"],
                    expected_status=request.POST.get("expected_status", ""),
                    expected_configuration=request.POST.get("expected_configuration", ""),
                    reason=request.POST.get("reason", ""),
                )
                messages.success(request, "Simulation enregistrée : %s signaux examinés. Aucune publication." % result["signals"])
            else:
                result = publish_policy_for_actor(
                    actor=request.user, policy_id=self.kwargs["pk"],
                    expected_status=request.POST.get("expected_status", ""),
                    expected_configuration=request.POST.get("expected_configuration", ""),
                    reason=request.POST.get("reason", ""),
                )
                from recognition.models import PolicyStatus
                from django.utils.formats import date_format
                state = "Politique activée" if result["status"] == PolicyStatus.ACTIVE else "Politique planifiée"
                messages.success(request, "%s ; prise d’effet : %s." % (
                    state, date_format(timezone.localtime(result["effective_from"]), "d/m/Y à H:i"),
                ))
        except ValidationError as exc:
            return self.render_to_response(
                {**self.get_context_data(), "error_message": "; ".join(exc.messages)},
                status=409,
            )
        return redirect("platform_web:recognition")


class PlatformRecognitionAvailabilityView(PlatformView):
    """Govern only availability of Recognition definitions, via owner service."""
    module = "recognition_governance"
    page = "recognition_availability"
    heading = "Disponibilité Recognition"
    template_name = "platform/recognition_availability.html"

    def _definition(self):
        from recognition.models import AchievementDefinition, RewardDefinition
        classes = {
            "reward": (RewardDefinition, PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE),
            "achievement": (AchievementDefinition, PermissionCode.PLATFORM_RECOGNITION_ACHIEVEMENTS_MANAGE),
        }
        if self.kwargs["kind"] not in classes:
            raise Http404
        model, permission = classes[self.kwargs["kind"]]
        if not can(self.request.user, permission):
            raise PermissionDenied("Permission Recognition spécialisée requise.")
        return get_object_or_404(model, pk=self.kwargs["pk"])

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self._definition()
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        obj = self._definition()
        context.update(
            definition=obj, kind=self.kwargs["kind"],
            expected_version=obj.updated_at.isoformat(),
            error_message=kwargs.get("error_message", ""),
        )
        if self.kwargs["kind"] == "reward":
            from recognition.governance_services import reward_family_availability_review
            context["reward_family_review"] = reward_family_availability_review(
                actor=self.request.user, reward=obj, activate=not obj.is_active,
            )
        return context

    def post(self, request, *args, **kwargs):
        reason = (request.POST.get("reason") or "").strip()
        family_confirmation = request.POST.get("family_confirmation", "") if self.kwargs["kind"] == "reward" else None
        if (request.POST.get("confirm") != "1" or request.POST.get("activate") not in {"0", "1"}
                or (self.kwargs["kind"] == "reward" and not family_confirmation)):
            return self.render_to_response(self.get_context_data(
                error_message="Confirmation explicite et disponibilité cible requises après revue."
            ), status=400)
        from recognition.governance_services import change_recognition_definition_availability
        try:
            obj = change_recognition_definition_availability(
                actor=request.user, kind=self.kwargs["kind"],
                definition_id=self.kwargs["pk"],
                expected_version=request.POST.get("expected_version", ""),
                activate=request.POST["activate"] == "1",
                reason=reason, expected_family_review=family_confirmation,
            )
        except ValidationError as exc:
            return self.render_to_response(self.get_context_data(
                error_message="; ".join(exc.messages)
            ), status=409)
        messages.success(request, f"Disponibilité mise à jour pour {obj.name}. Motif enregistré.")
        return redirect("platform_web:recognition")
