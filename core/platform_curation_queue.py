"""Bounded Curation presentation over existing Opportunity owners.

No new admission, authority or source-status policy is introduced. Work lists
reuse the owner attention selector, while the editorial catalogue has the same
scope and search fields as the existing owner dashboard.
"""
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import OuterRef, Q, Subquery

from authorization.constants import PermissionCode
from authorization.services import can
from core.platform_presentation import OPPORTUNITY_CODES
from opportunities.models import Opportunity, OpportunityPublicationStatus, OpportunityRevision
from opportunities.staff_forms import OpportunityCreateForm
from services.attention_selectors import opportunity_curator_attention


PAGE_SIZE = 25
PREVIEW_SIZE = 8


def build_curation_queue(actor, params):
    effective = {code for code in OPPORTUNITY_CODES if can(actor, code)}
    if not effective:
        raise PermissionDenied("Autorité Curation requise.")
    attention = opportunity_curator_attention(actor)
    query = (params.get("q") or "").strip()[:120]
    requested = params.get("lane")
    status = params.get("status") or ""
    if status not in OpportunityPublicationStatus.values:
        status = ""

    lanes = []
    if PermissionCode.OPPORTUNITIES_REVIEW_SUBMISSIONS in effective:
        qs = attention["submissions"]
        if query:
            qs = qs.filter(title__icontains=query)
        lanes.append(("submissions", "Propositions à revoir", qs.order_by("-updated_at", "pk")))
    if PermissionCode.OPPORTUNITIES_SOURCES_VERIFY in effective:
        qs = attention["sources"].select_related("opportunity__current_revision")
        if query:
            qs = qs.filter(source_name__icontains=query)
        lanes.append(("sources", "Sources à contrôler", qs.order_by("-updated_at", "pk")))
    if PermissionCode.OPPORTUNITIES_MANAGE in effective:
        qs = attention["withdrawn_with_active_journeys"].select_related("current_revision")
        if query:
            qs = qs.filter(current_revision__title__icontains=query)
        lanes.append(("withdrawn", "Retraits et démarches actives", qs.order_by("-updated_at", "pk")))

    # The owner staff dashboard already allows every Opportunity authority to
    # consult this catalogue, with the same title and issuer search. Neither
    # submissions nor private notes, contacts or source URLs are searched here.
    catalogue = Opportunity.objects.select_related("current_revision", "merged_into")
    catalogue = catalogue.annotate(
        latest_revision_title=Subquery(
            OpportunityRevision.objects.filter(opportunity_id=OuterRef("pk"))
            .order_by("-version").values("title")[:1]
        )
    )
    if query:
        catalogue = catalogue.filter(
            Q(current_revision__title__icontains=query)
            | Q(current_revision__issuer_name__icontains=query)
            | Q(revisions__title__icontains=query)
            | Q(revisions__issuer_name__icontains=query)
        ).distinct()
    if status:
        catalogue = catalogue.filter(publication_status=status)
    lanes.append(("catalogue", "Catalogue des opportunités", catalogue.order_by("-updated_at", "pk")))

    selected = requested if requested in {row[0] for row in lanes} else ""
    results = []
    for key, title, queryset in lanes:
        if selected and selected != key:
            continue
        page = Paginator(queryset, PAGE_SIZE if selected else PREVIEW_SIZE).get_page(
            params.get("page") if selected else 1,
        )
        results.append({"kind": key, "title": title, "page": page})

    can_manage = PermissionCode.OPPORTUNITIES_MANAGE in effective
    return {
        "curation_lanes": results,
        "curation_lane_choices": [(row[0], row[1]) for row in lanes],
        "curation_lane": selected,
        "curation_query": query,
        "curation_status": status,
        "curation_status_choices": OpportunityPublicationStatus.choices,
        "curation_can_manage": can_manage,
        "curation_create_form": OpportunityCreateForm() if can_manage else None,
        "can_opportunity_merge": PermissionCode.OPPORTUNITIES_MERGE in effective,
    }
