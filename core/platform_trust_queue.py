"""Bounded operator work/historical queues over existing Trust case owners."""
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator

from authorization.constants import PermissionCode
from authorization.services import can
from trust.models import (
    Dispute, DisputeStatus, Report, ReportStatus, VerificationClaim, VerificationStatus,
)


PAGE_SIZE = 40


def build_trust_queue(actor, params):
    """The review permission already admits Trust cases and their protected details.

    Search only the Space names already displayed in the queue; individual
    identity, evidence, private notes and unrelated fields are never searched.
    """
    if not can(actor, PermissionCode.PLATFORM_TRUST_REVIEW):
        raise PermissionDenied("Autorité Trust requise.")
    scope = "history" if params.get("scope") == "history" else "work"
    query = (params.get("q") or "").strip()[:100]
    lanes = (
        ("verification", "Vérifications", VerificationClaim.objects.select_related("subject_space"),
         {VerificationStatus.REQUESTED, VerificationStatus.UNDER_REVIEW}, "subject_space__name__icontains"),
        ("report", "Signalements", Report.objects.select_related("space"),
         {ReportStatus.OPEN, ReportStatus.TRIAGED, ReportStatus.INVESTIGATING}, "space__name__icontains"),
        ("dispute", "Litiges", Dispute.objects.select_related("respondent_space"),
         {DisputeStatus.OPEN, DisputeStatus.UNDER_REVIEW, DisputeStatus.AWAITING_INFORMATION, DisputeStatus.DECIDED},
         "respondent_space__name__icontains"),
    )
    selected = params.get("kind")
    if selected not in {lane[0] for lane in lanes}:
        selected = ""
    results = []
    for key, title, queryset, work_statuses, search_field in lanes:
        if selected and selected != key:
            continue
        queryset = (queryset.filter(status__in=work_statuses) if scope == "work"
                    else queryset.exclude(status__in=work_statuses))
        if query:
            queryset = queryset.filter(**{search_field: query})
        page = Paginator(queryset.order_by("-updated_at", "pk"), PAGE_SIZE).get_page(params.get("page") if selected else 1)
        results.append({"kind": key, "title": title, "page": page})
    return {
        "trust_scope": scope,
        "trust_query": query,
        "trust_kind": selected,
        "trust_lanes": results,
    }
