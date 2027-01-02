import base64
from io import BytesIO

import qrcode
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Case, IntegerField, Q, When
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from access.models import AccessStatus, CredentialStatus, CredentialType
from access.selectors import access_credential_is_presentable_to
from access.services import render_access_credential
from presentations.access_right import access_right_presentation
from activities.models import Occurrence
from activities.selectors import activities_owned_by
from commerce.models import PaymentMode
from journeys.models import JourneyStatus, RequestStatus, WorkflowKind
from operations.occurrence_live import resolve_occurrence_live
from operations.participant_occurrence_live import (
    participant_occurrence_live_available,
    resolve_participant_occurrence_live,
)
from readiness import ReadinessStatus, resolve_journey_readiness, resolve_many
from readiness.presentation import readiness_next_action_label, readiness_status_label
from readiness.selectors import participant_readiness_queryset, readiness_queryset

from .participant_action_presentation import journey_action_presentation, occurrence_live_presentation
from .participant_actions import participant_accept_invitation, participant_decline_invitation
from .history_presentation import (
    history_access_label, history_journey_label, history_sort_key, personal_history_coverage,
)
from .journey_time_presentation import journey_day_label, additional_place_details
from conversations.composing import can_ensure_context_conversation
from conversations.presentation import conversations_for_context
from rest_framework.exceptions import NotFound
from .participant_presentation import (
    journey_status_label,
    next_participant_action,
    occurrence_timing,
    payment_mode_label,
    vocabulary_for,
)
from .participant_selectors import (
    participant_access_history,
    participant_access_search,
    participant_accesses_visible_to_buyer,
    participant_actionable_journeys,
    participant_active_accesses,
    participant_active_journeys,
    participant_history_journeys,
    participant_journey_search,
    participant_journeys,
    participant_purchased_accesses_for_others,
    participant_unified_history_accesses,
    participant_unified_history_unique_accesses,
    participant_unified_history_journeys,
    participant_upcoming_engagements,
)


PERSONAL_SEARCH_MAX_LENGTH = 120
PERSONAL_PAGE_SIZE = 24
HOME_SECTION_LIMIT = 5
HOME_READINESS_CANDIDATE_LIMIT = HOME_SECTION_LIMIT * 4


READINESS_PRIORITY = {
    ReadinessStatus.BLOCKED: 0,
    ReadinessStatus.ACTION_REQUIRED: 1,
    ReadinessStatus.WAITING: 2,
    ReadinessStatus.READY: 3,
    ReadinessStatus.COMPLETE: 4,
}


def _primary_place(occurrence):
    if not occurrence:
        return None
    links = list(occurrence.place_links.all())
    primary = next((link for link in links if link.role == "primary"), None)
    return (primary or (links[0] if links else None)).place if links else None


def _journey_card(journey, *, readiness=None):
    order = next(iter(journey.commerce_orders.all()), None)
    accesses = list(journey.accesses.all())
    access = next(
        (item for item in accesses if item.status in {AccessStatus.VALID, AccessStatus.PENDING}),
        accesses[0] if accesses else None,
    )
    next_action = (
        readiness_next_action_label(readiness)
        if readiness is not None
        else next_participant_action(journey)
    )
    return {
        "journey": journey,
        "status_label": journey_status_label(journey.status),
        "readiness": readiness,
        "readiness_label": readiness_status_label(readiness) if readiness is not None else "",
        "next_action": next_action,
        "vocabulary": vocabulary_for(activity=journey.activity, workflow=journey.workflow),
        "place": _primary_place(journey.occurrence),
        "timing": occurrence_timing(journey.occurrence),
        "order": order,
        "access": access,
        "payment_label": payment_mode_label(order.payment_mode) if order else "",
    }


def _access_card(access, *, observed_at=None):
    presentation = access_right_presentation(access, observed_at=observed_at or timezone.now())
    return {
        "access": access,
        "status_label": presentation["label"],
        "right_presentation": presentation,
        "vocabulary": vocabulary_for(activity=access.activity, workflow=getattr(access.journey, "workflow", None)),
        "place": _primary_place(access.occurrence),
        "timing": occurrence_timing(access.occurrence),
        "holder_name": access.beneficiary_display_name,
        "external_holder": access.is_external_beneficiary,
    }


def _history_access_item(access):
    return {
        "kind": "access",
        "history_at": getattr(access, "history_at", access.updated_at),
        "historical_date_known": bool(
            (access.status == AccessStatus.USED
             and getattr(access, "latest_accepted_use_at", None))
            or (access.status == AccessStatus.VALID and (
                access.occurrence and access.occurrence.end_at
                or access.valid_until
            ))
        ),
        "label": history_access_label(access),
        "access_card": _access_card(access),
        "journey_card": _journey_card(access.journey) if access.journey_id else None,
        "activity": access.activity,
    }


def _history_journey_item(journey):
    return {
        "kind": "journey",
        "history_at": getattr(journey, "history_at", journey.updated_at),
        "historical_date_known": bool(
            (journey.status == JourneyStatus.FULFILLED and journey.fulfilled_at)
            or (journey.status == JourneyStatus.CANCELLED and journey.cancelled_at)
            or (journey.status == JourneyStatus.EXPIRED and journey.expires_at)
            or getattr(journey, "latest_history_transition_at", None)
        ),
        "label": history_journey_label(journey),
        "access_card": None,
        "journey_card": _journey_card(journey),
        "activity": journey.activity,
    }


def _history_items(*, profile, q="", history_filter="all", offset=0, limit=PERSONAL_PAGE_SIZE, at=None):
    """Compose a bounded unified history window from canonical personal querysets."""
    at = at or timezone.now()
    history_filter = history_filter if history_filter in {"all", "accesses", "journeys"} else "all"
    access_qs = participant_access_search(participant_unified_history_unique_accesses(profile, at=at), q)
    journey_qs = participant_journey_search(participant_unified_history_journeys(profile), q)

    access_count = access_qs.count() if history_filter in {"all", "accesses"} else 0
    journey_count = journey_qs.count() if history_filter in {"all", "journeys"} else 0
    window_end = offset + limit
    candidates = []
    if history_filter in {"all", "accesses"}:
        candidates.extend(_history_access_item(access) for access in access_qs[:window_end])
    if history_filter in {"all", "journeys"}:
        candidates.extend(_history_journey_item(journey) for journey in journey_qs[:window_end])
    candidates.sort(key=lambda item: (
        history_sort_key(kind_rank=0, row=item["access_card"]["access"])
        if item["kind"] == "access"
        else history_sort_key(kind_rank=1, row=item["journey_card"]["journey"])
    ))
    return candidates[offset:window_end], access_count + journey_count, history_filter


def _recent_history_items(profile, *, at=None, limit=HOME_SECTION_LIMIT):
    """Small hub projection with a constant two history queries.

    The full History page needs rich cards and prefetches, but the home preview
    only needs an exact detail target, Activity title and product status label.
    Dropping those prefetches here avoids query growth when recent rows exist.
    """
    at = at or timezone.now()
    accesses = list(
        participant_unified_history_unique_accesses(profile, at=at)
        .prefetch_related(None)[:limit]
    )
    journeys = list(
        participant_unified_history_journeys(profile)
        .prefetch_related(None)[:limit]
    )
    items = [
        {
            "kind": "access",
            "history_at": getattr(access, "history_at", access.updated_at),
            "label": history_access_label(access),
            "activity": access.activity,
            "access": access,
        }
        for access in accesses
    ]
    items.extend(
        {
            "kind": "journey",
            "history_at": getattr(journey, "history_at", journey.updated_at),
            "label": history_journey_label(journey),
            "activity": journey.activity,
            "journey": journey,
        }
        for journey in journeys
    )
    items.sort(key=lambda item: (
        history_sort_key(kind_rank=0, row=item["access"])
        if item["kind"] == "access"
        else history_sort_key(kind_rank=1, row=item["journey"])
    ))
    return items[:limit]


def _search_value(request):
    return (request.GET.get("q") or "").strip()[:PERSONAL_SEARCH_MAX_LENGTH]


def _pagination_query(request, *page_keys):
    params = request.GET.copy()
    for key in page_keys:
        params.pop(key, None)
    return params.urlencode()


def _prioritized_actionable(profile):
    return (
        participant_actionable_journeys(profile)
        .annotate(
            attention_priority=Case(
                When(status=JourneyStatus.PENDING_PAYMENT, then=1),
                When(status=JourneyStatus.SUBMITTED, workflow=WorkflowKind.INVITATION, then=2),
                When(status=JourneyStatus.PENDING_APPROVAL, then=3),
                When(status=JourneyStatus.DRAFT, then=4),
                default=5,
                output_field=IntegerField(),
            )
        )
        .order_by("attention_priority", "updated_at", "created_at", "id")
    )


def _home_readiness_cards(profile, *, now):
    candidates = list(
        readiness_queryset(
            participant_journeys(profile)
            .filter(
                status__in={
                    JourneyStatus.DRAFT,
                    JourneyStatus.SUBMITTED,
                    JourneyStatus.PENDING_APPROVAL,
                    JourneyStatus.APPROVED,
                    JourneyStatus.PENDING_PAYMENT,
                    JourneyStatus.CONFIRMED,
                    JourneyStatus.IN_PROGRESS,
                }
            )
            .order_by("-updated_at", "-created_at", "id")
        )[:HOME_READINESS_CANDIDATE_LIMIT]
    )
    results = resolve_many(candidates, viewer=profile, observed_at=now)
    attention = [
        journey
        for journey in candidates
        if results[journey.pk].status
        in {ReadinessStatus.BLOCKED, ReadinessStatus.ACTION_REQUIRED, ReadinessStatus.WAITING}
    ]
    attention.sort(
        key=lambda journey: (
            READINESS_PRIORITY[results[journey.pk].status],
            journey.updated_at,
            journey.created_at,
            str(journey.pk),
        )
    )
    return [
        _journey_card(journey, readiness=results[journey.pk])
        for journey in attention[:HOME_SECTION_LIMIT]
    ]


class ParticipantHomeView(LoginRequiredMixin, TemplateView):
    template_name = "core/participant_home.html"
    login_url = "core:login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile = self.request.user
        now = timezone.now()
        upcoming = list(participant_upcoming_engagements(profile, at=now)[:HOME_SECTION_LIMIT])
        active_access_count = participant_active_accesses(profile, at=now).count()
        context.update(
            {
                "actionable": _home_readiness_cards(profile, now=now),
                "upcoming": [_access_card(access) for access in upcoming],
                "active_access_count": active_access_count,
                "recent_history": _recent_history_items(profile, at=now),
                "organized_activities": list(activities_owned_by(profile)[:HOME_SECTION_LIMIT]),
            }
        )
        return context


class ParticipantHistoryView(LoginRequiredMixin, TemplateView):
    template_name = "core/participant_history.html"
    login_url = "core:login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile = self.request.user
        q = _search_value(self.request)
        requested_filter = (self.request.GET.get("type") or "all").strip().lower()
        page_number = self.request.GET.get("page") or 1
        observed_at = timezone.now()

        access_qs = participant_access_search(
            participant_unified_history_unique_accesses(profile, at=observed_at), q
        )
        journey_qs = participant_journey_search(participant_unified_history_journeys(profile), q)
        if requested_filter == "accesses":
            total_count = access_qs.count()
        elif requested_filter == "journeys":
            total_count = journey_qs.count()
        else:
            requested_filter = "all"
            total_count = access_qs.count() + journey_qs.count()

        paginator = Paginator(range(total_count), PERSONAL_PAGE_SIZE)
        page_obj = paginator.get_page(page_number)
        offset = (page_obj.number - 1) * PERSONAL_PAGE_SIZE
        items, _, history_filter = _history_items(
            profile=profile,
            q=q,
            history_filter=requested_filter,
            offset=offset,
            limit=PERSONAL_PAGE_SIZE,
            at=observed_at,
        )
        page_obj.object_list = items
        selected_ref = (self.request.GET.get("selected") or "")[:120]
        selected_history = None
        for item in items:
            target = (
                item["access_card"]["access"].pk if item["kind"] == "access"
                else item["journey_card"]["journey"].pk
            )
            if f'{item["kind"]}:{target}' == selected_ref:
                selected_history = item
                break
        context.update(
            {
                "q": q,
                "history_filter": history_filter,
                "history_items": items,
                "history_coverage": personal_history_coverage(),
                "page_obj": page_obj,
                "pagination_query": _pagination_query(self.request, "page", "selected"),
                "selected_history": selected_history,
                "selected_ref": selected_ref,
            }
        )
        return context


class ParticipantJourneyListView(LoginRequiredMixin, TemplateView):
    template_name = "core/participant_journey_list.html"
    login_url = "core:login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile = self.request.user
        q = _search_value(self.request)
        status_filter = (self.request.GET.get("status") or "all").strip().lower()

        active = participant_active_journeys(profile)
        if status_filter == "action":
            active = participant_actionable_journeys(profile)
        elif status_filter == "pending":
            active = active.filter(status__in={JourneyStatus.SUBMITTED, JourneyStatus.PENDING_APPROVAL})
        elif status_filter == "payment":
            active = active.filter(status=JourneyStatus.PENDING_PAYMENT)
        elif status_filter != "all":
            status_filter = "all"

        active = readiness_queryset(
            participant_journey_search(active, q).order_by("-updated_at", "-created_at", "id")
        )
        history = participant_journey_search(participant_history_journeys(profile), q).order_by(
            "-updated_at", "-created_at", "id"
        )
        active_page = Paginator(active, PERSONAL_PAGE_SIZE).get_page(self.request.GET.get("active_page"))
        history_page = Paginator(history, PERSONAL_PAGE_SIZE).get_page(self.request.GET.get("history_page"))
        active_rows = list(active_page.object_list)
        readiness_by_id = resolve_many(active_rows, viewer=profile)
        context.update(
            {
                "q": q,
                "status_filter": status_filter,
                "active_journeys": [
                    _journey_card(journey, readiness=readiness_by_id[journey.pk])
                    for journey in active_rows
                ],
                "history_journeys": [_journey_card(journey) for journey in history_page.object_list],
                "active_page_obj": active_page,
                "history_page_obj": history_page,
                "pagination_query": _pagination_query(self.request, "active_page", "history_page"),
            }
        )
        return context


class ParticipantJourneyDetailView(LoginRequiredMixin, TemplateView):
    template_name = "core/participant_journey_detail.html"
    login_url = "core:login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        journey = get_object_or_404(
            participant_readiness_queryset(self.request.user, participant_journeys(self.request.user)),
            pk=kwargs["pk"],
        )
        readiness = resolve_journey_readiness(journey, viewer=self.request.user)
        card = _journey_card(journey, readiness=readiness)
        # A completed Services follow-up is not an external success decision.
        if (
            journey.workflow == WorkflowKind.SERVICE
            and journey.status == JourneyStatus.FULFILLED
        ):
            card["status_label"] = "Suivi terminé dans Makolo"
        place = card["place"]
        try:
            conversation_available = bool(
                conversations_for_context(self.request.user, "journey", str(journey.pk))
            ) or can_ensure_context_conversation(
                self.request.user, "journey", str(journey.pk)
            )
        except (NotFound, ValueError, TypeError):
            conversation_available = False
        live = (
            resolve_participant_occurrence_live(
                occurrence=journey.occurrence, actor=self.request.user,
            )
            if journey.occurrence else None
        )
        # This internal participant context also supports Jour J preparation.
        # It does not imply Live publication or admission into its time window.
        live_available = bool(
            live and journey.occurrence.live_enabled
            and live["phase"] in {"arrival", "live"}
        )
        mature = journey_action_presentation(journey=journey, readiness=readiness, live=live)
        pending_request = next((request for request in journey.requests.all() if request.status == RequestStatus.PENDING), None)
        rejected_request = next((request for request in journey.requests.all() if request.status == RequestStatus.REJECTED), None)
        # The same Operations beneficiary gate as the personal Journey API.
        # A linked Occurrence is not, by itself, Jour J admission.
        day_of_admitted = bool(
            journey.occurrence_id
            and participant_occurrence_live_available(
                occurrence=journey.occurrence, actor=self.request.user
            )
        )
        day_label = journey_day_label(journey.occurrence)
        day_of_url = (
            reverse("core:participant-occurrence-day-of",
                    kwargs={"pk": journey.occurrence_id})
            if day_of_admitted and day_label == "Jour J" else None
        )
        order = card["order"]
        payment_url = None
        if order and journey.status == JourneyStatus.PENDING_PAYMENT and order.payment_mode in {
            PaymentMode.UPFRONT,
            PaymentMode.AFTER_APPROVAL,
        }:
            payment_url = reverse("payments:commerce-start", kwargs={"order_pk": order.pk})
        context.update(
            {
                **card,
                "mature": mature,
                "journey_conversation_available": conversation_available,
                "journey_day_label": day_label,
                "day_of_url": day_of_url,
                "journey_additional_address": additional_place_details(place),
                "journey_access_instructions": place.access_instructions if place else None,
                "live": live,
                "live_url": reverse("core:participant-occurrence-live", kwargs={"pk": journey.occurrence_id}) if live_available else None,
                "journey_steps": list(journey.steps.all().order_by("position", "created_at", "id")),
                "journey_form_requests": list(
                    journey.form_requests.select_related("form_version").order_by("created_at", "id")
                ),
                "journey_transitions": list(
                    journey.transitions.order_by("-created_at", "-pk")[:10]
                ),
                "pending_request": pending_request,
                "rejected_request": rejected_request,
                "payment_url": payment_url,
                "can_respond_invitation": journey.workflow == WorkflowKind.INVITATION
                and journey.status == JourneyStatus.SUBMITTED,
            }
        )
        return context


class ParticipantOccurrenceLiveView(LoginRequiredMixin, TemplateView):
    template_name = "core/participant_occurrence_live.html"
    login_url = "core:login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        occurrence = get_object_or_404(
            Occurrence.objects.select_related("activity").prefetch_related("place_links__place"),
            pk=kwargs["pk"],
        )
        payload = resolve_occurrence_live(occurrence=occurrence, actor=self.request.user)
        if payload is None or payload.get("perspective") != "participant":
            from django.http import Http404
            raise Http404
        journey = (
            participant_journeys(self.request.user)
            .filter(occurrence=occurrence)
            .exclude(status__in={JourneyStatus.REJECTED, JourneyStatus.CANCELLED, JourneyStatus.EXPIRED})
            .order_by("created_at", "id")
            .first()
        )
        access_id = next((row["id"] for row in payload["access"] if row["usable"]), None)
        if access_id is None and payload["access"]:
            access_id = payload["access"][0]["id"]
        context.update(
            {
                "occurrence": occurrence,
                "journey": journey,
                "live": payload,
                "live_ui": occurrence_live_presentation(payload=payload, timing=occurrence_timing(occurrence)),
                "journey_url": reverse("core:participant-journey-detail", kwargs={"pk": journey.pk}) if journey else None,
                "access_url": reverse("core:participant-access-detail", kwargs={"pk": access_id}) if access_id else None,
            }
        )
        return context


class ParticipantInvitationAcceptView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, pk):
        journey = get_object_or_404(participant_journeys(request.user), pk=pk)
        try:
            _, access = participant_accept_invitation(journey=journey, actor=request.user)
        except ValidationError:
            messages.error(request, "Cette invitation ne peut plus être acceptée.")
            return redirect("core:participant-journey-detail", pk=journey.pk)
        messages.success(request, "Invitation acceptée. Votre accès est disponible.")
        return redirect("core:participant-access-detail", pk=access.pk)


class ParticipantInvitationDeclineView(LoginRequiredMixin, View):
    login_url = "core:login"

    def post(self, request, pk):
        journey = get_object_or_404(participant_journeys(request.user), pk=pk)
        try:
            participant_decline_invitation(journey=journey, actor=request.user)
        except ValidationError:
            messages.error(request, "Cette invitation ne peut plus être refusée.")
        else:
            messages.success(request, "Invitation refusée.")
        return redirect("core:participant-journey-detail", pk=journey.pk)


class ParticipantAccessListView(LoginRequiredMixin, TemplateView):
    template_name = "core/participant_access_list.html"
    login_url = "core:login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile = self.request.user
        q = _search_value(self.request)
        observed_at = timezone.now()
        active = participant_access_search(participant_active_accesses(profile, at=observed_at), q).order_by(
            "occurrence__start_at", "-created_at", "id"
        )
        history = participant_access_search(participant_access_history(profile), q).order_by("-created_at", "id")
        purchased = participant_access_search(
            participant_purchased_accesses_for_others(profile),
            q,
            include_external_holder=True,
        )
        active_page = Paginator(active, PERSONAL_PAGE_SIZE).get_page(self.request.GET.get("active_page"))
        history_page = Paginator(history, PERSONAL_PAGE_SIZE).get_page(self.request.GET.get("history_page"))
        purchased_page = Paginator(purchased, PERSONAL_PAGE_SIZE).get_page(self.request.GET.get("purchased_page"))
        context.update(
            {
                "q": q,
                "active_accesses": [_access_card(access, observed_at=observed_at) for access in active_page.object_list],
                "history_accesses": [_access_card(access, observed_at=observed_at) for access in history_page.object_list],
                "purchased_for_others": [_access_card(access, observed_at=observed_at) for access in purchased_page.object_list],
                "active_page_obj": active_page,
                "history_page_obj": history_page,
                "purchased_page_obj": purchased_page,
                "pagination_query": _pagination_query(
                    self.request,
                    "active_page",
                    "history_page",
                    "purchased_page",
                ),
            }
        )
        return context


class ParticipantAccessDetailView(LoginRequiredMixin, TemplateView):
    template_name = "core/participant_access_detail.html"
    login_url = "core:login"

    def render_to_response(self, context, **response_kwargs):
        response = super().render_to_response(context, **response_kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        access = get_object_or_404(
            participant_accesses_visible_to_buyer(self.request.user),
            pk=kwargs["pk"],
        )
        card = _access_card(access)
        is_beneficiary = access.beneficiary_id == self.request.user.pk
        credential = None
        if access_credential_is_presentable_to(
            self.request.user,
            access,
            at=timezone.now(),
        ):
            credential = next(
                (
                    candidate
                    for candidate in access.credentials.all()
                    if candidate.status == CredentialStatus.ACTIVE
                    and candidate.credential_type == CredentialType.QR
                ),
                None,
            )

        qr_data = None
        if credential:
            token = render_access_credential(credential)
            image = qrcode.make(token)
            buffer = BytesIO()
            image.save(buffer, format="PNG")
            qr_data = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
        context.update(
            {
                **card,
                "credential": credential,
                "qr_data": qr_data,
                "viewing_as_buyer": not is_beneficiary,
                "show_usage_history": is_beneficiary,
                "operator_name": access.activity.operator_display_name,
            }
        )
        return context
