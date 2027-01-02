"""Space Now: a current, visible unsatisfied Dossier dependency.

The Dossier owner already defines Collective Readiness as BLOCKED when an
active dependency has not been satisfied. Restrict this lane to active
Dossiers and directly authorized, same-Space Journey links. No linked title,
identifier, beneficiary, count, hidden relation or next-action is transferred.
"""

from django.core.exceptions import ValidationError
from django.db.models import Exists, F, OuterRef
from django.urls import reverse

from authorization.constants import PermissionCode
from authorization.models import AuthorityScope
from authorization.selectors import current_mandates, has_direct_space_permission
from journeys.models import JourneyStatus

from .context import ObjectiveContext
from .models import Dossier, DossierJourneyDependency, DossierJourneyDependencyState, DossierLifecycle
from .selectors import visible_linked_journeys
from .services import can_view_dossier, dependency_is_satisfied


def _scope(profile, space, responsibility_key):
    if not getattr(profile, "is_authenticated", False):
        return False
    required = (PermissionCode.SPACE_MANAGE, PermissionCode.SPACE_ACTIVITIES_VIEW)
    if responsibility_key in (None, "", "all"):
        return all(has_direct_space_permission(profile, space, code) for code in required)
    if not responsibility_key.startswith("mandate:"):
        return False
    try:
        mandate_id = responsibility_key.split(":", 1)[1]
        mandate = current_mandates().filter(
            pk=mandate_id, profile=profile, scope_type=AuthorityScope.SPACE, space=space,
        )
        # The chosen responsibility cannot borrow permissions from a different
        # role, an Activity mandate, Platform authority or personal relations.
        return all(mandate.filter(
            role__role_permissions__permission__code=code,
            role__role_permissions__permission__is_active=True,
        ).exists() for code in required)
    except (ValidationError, ValueError):
        return False


def _candidate_dependencies(space):
    # The owner rule dependency_is_satisfied is exactly required Journey
    # FULFILLED. The SQL predicate is a bounded acquisition shortlist; the
    # final owner check is still mandatory before composing a Situation.
    return DossierJourneyDependency.objects.filter(
        state=DossierJourneyDependencyState.ACTIVE,
        dependent_link__dossier_id=F("dossier_id"),
        required_link__dossier_id=F("dossier_id"),
        dependent_link__is_active=True,
        required_link__is_active=True,
        dependent_link__journey__activity__space=space,
        required_link__journey__activity__space=space,
    ).exclude(required_link__journey__status=JourneyStatus.FULFILLED)


def space_dossier_attention_queryset(profile, space, responsibility_key=None):
    qs = Dossier.objects.filter(owning_space=space, lifecycle=DossierLifecycle.ACTIVE)
    if not _scope(profile, space, responsibility_key):
        return qs.none()
    return qs.filter(
        Exists(_candidate_dependencies(space).filter(dossier_id=OuterRef("pk"))),
    ).order_by("pk")


def space_dossier_attention_situations(
    rows, profile, space, observed_at, responsibility_key=None, *, make_situation,
):
    if not _scope(profile, space, responsibility_key):
        return []
    result = []
    for dossier in rows:
        if (
            dossier.owning_space_id != space.pk
            or dossier.lifecycle != DossierLifecycle.ACTIVE
            or not can_view_dossier(profile, dossier)
        ):
            continue
        # Canonical Dossier detail visibility, not a guess based on membership.
        # Restrict to the active Space links; hidden/private links remain out
        # of this lane. Read one qualifying fact, not the whole Dossier graph.
        visible = visible_linked_journeys(profile, dossier).filter(
            journey__activity__space=space,
        ).order_by().values("pk")
        dependency = _candidate_dependencies(space).filter(
            dossier=dossier, dependent_link_id__in=visible, required_link_id__in=visible,
        ).select_related("required_link__journey").order_by("pk").first()
        if dependency is None or dependency_is_satisfied(dependency):
            continue
        context = ObjectiveContext(kind="space", space_slug=space.slug)
        item = make_situation(
            space=space, source_kind="dossier", source_id=dossier.pk,
            activity_id=None, human_context=dossier.title,
            subject="Prérequis non satisfait",
            state="Un prérequis actif bloque actuellement le Dossier.",
            why_now="Le Dossier ne peut pas progresser librement tant que ce prérequis reste actif et non satisfait.",
            reason="dossier_collective_dependency_unsatisfied",
            turn="none", response_type="understand",
            destination="dossier", native_id=dossier.pk,
            web_url=reverse("objectives:dossier-detail", kwargs={"dossier_id": dossier.pk}) + context.query_suffix(),
            observed_at=observed_at, action_label="Examiner le dossier",
        )
        result.append(item)
    return result
