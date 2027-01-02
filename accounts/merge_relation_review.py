"""A narrowly consented human relation review, not identity truth or a transfer."""
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import AuthorityScope, Mandate, RolePermission
from authorization.services import _current_mandate_q

from .merge_consents import _actor_id, _uuid, locked_participant_preparation_scope
from .merge_identity_declarations import _current as declaration_current, _scope
from .merge_identity_evidence import MAX_CLAIMS, _current as claim_current, _own_claims, _projection
from .merge_interest_choices import _token
from .models import (
    AccountMergeRelationAudienceChoice, AccountMergeRelationDecision, AccountMergeRelationReview,
)

MAX_REVIEWS = 50
DECISIONS = {"accepted", "not_accepted", "insufficient", "withdraw"}


def _authority(reviewer, *, lock=False):
    """Exact dedicated mandate; no effective_permission_codes or staff fallback."""
    if not getattr(reviewer, "is_authenticated", False):
        return None
    users = get_user_model().objects.filter(pk=reviewer.pk, is_active=True)
    if lock:
        users = users.select_for_update()
    user = users.only("id", "username", "is_active").first()
    if not user:
        return None
    mandates = Mandate.objects.filter(
        profile_id=user.pk, scope_type=AuthorityScope.PLATFORM,
        role__code=SystemRoleCode.ACCOUNT_RELATION_REVIEWER, role__is_system=True, role__is_active=True,
    ).filter(_current_mandate_q()).select_related("role").order_by("pk")
    if lock:
        mandates = mandates.select_for_update(of=("self", "role"))
    mandate = mandates.first()
    if not mandate:
        return None
    links = RolePermission.objects.filter(
        role=mandate.role, permission__code=PermissionCode.ACCOUNT_RELATION_REVIEW,
        permission__is_active=True, permission__scope_type=AuthorityScope.PLATFORM,
    ).select_related("permission")
    if lock:
        links = links.select_for_update(of=("self", "permission"))
    link = links.first()
    if not link:
        return None
    return (user.pk, user.username, mandate.pk, mandate.updated_at, mandate.valid_from,
            mandate.valid_until, mandate.role.updated_at, link.pk, link.permission.updated_at)


def can_review_account_relation(actor):
    return _authority(actor) is not None


def _scope_materials(request, participants, reviewer, *, lock=False):
    if reviewer.pk in {p.user_id for p in participants}:
        raise PermissionDenied
    authority = _authority(reviewer, lock=lock)
    if authority is None:
        raise PermissionDenied
    at = timezone.now()
    internal, projection = [], []
    for participant in participants:
        _fingerprint, declaration, current = declaration_current(request, participant, participants)
        ids = list(participant.identity_evidence_choices.order_by("claim_id")
                   .values_list("claim_id", flat=True).distinct()[:MAX_CLAIMS + 1])
        if len(ids) > MAX_CLAIMS:
            raise ValidationError("Cette préparation doit être examinée par étapes.")
        rows = []
        offered = []
        for claim_id in ids:
            query = _own_claims(participant).filter(pk=claim_id)
            if lock:
                query = query.select_for_update(of=("self",))
            claim = query.first()
            if not claim_current(claim, at):
                continue
            obs, latest, active, _ = _projection(request, participant, participants, claim, at)
            if active and latest.disposition == "offer":
                rows.append((claim.pk, latest.pk, obs))
                offered.append({"reviewed_at": claim.reviewed_at, "valid_until": claim.valid_until})
        declaration_value = declaration.disposition if current else None
        internal.append((_scope(request, participant, participants), participant.user.username,
                         declaration.pk if current else None, declaration_value, rows))
        projection.append({"username": participant.user.username,
                           "declaration": declaration_value, "individual_results": offered})
    fingerprint = _token("makolo.merge.relation-review.scope.v1", [
        request.pk, authority, internal,
    ])
    return fingerprint, projection


def _latest_review(request):
    return request.relation_reviews.order_by("-sequence").first()


def _choice(review, participant):
    return review.audience_choices.filter(participant=participant).order_by("-sequence").first()


def _choice_token(review, participant, latest):
    return _token("makolo.merge.relation-review.participant.v1", [
        review.pk, review.scope_fingerprint, participant.pk, latest.pk if latest else None,
    ])


@transaction.atomic
def own_relation_review(*, actor, request_id):
    request, participant, _, participants = locked_participant_preparation_scope(actor=actor, request_id=request_id)
    review = _latest_review(request)
    # No enumeration of eligible reviewers or other participants' choices.
    result = {"proposal_revision": _token("makolo.merge.relation-review.propose.v1", [
        _scope(request, participant, participants), review.pk if review else None,
    ])}
    if review is None:
        return result
    try:
        fingerprint, _ = _scope_materials(request, participants, review.reviewer)
    except (PermissionDenied, ValidationError):
        result["stale"] = True
        return result
    if not constant_time_compare(review.scope_fingerprint, fingerprint):
        result["stale"] = True
        return result
    latest = _choice(review, participant)
    audience = _audience(review, participants)
    decision = review.decisions.order_by("-sequence").first()
    result.update({
        "review_id": review.pk, "reviewer_username": review.reviewer.username,
        "choice_revision": _choice_token(review, participant, latest),
        "disposition": latest.disposition if latest else None,
        # Decision communicated only after unanimous audience and exact revision.
        "decision": decision.disposition if decision and audience and
                    constant_time_compare(decision.audience_fingerprint, audience) else None,
    })
    return result


@transaction.atomic
def propose_relation_review(*, actor, request_id, reviewer_id, revision):
    request, participant, _, participants = locked_participant_preparation_scope(actor=actor, request_id=request_id)
    latest = _latest_review(request)
    expected = _token("makolo.merge.relation-review.propose.v1", [
        _scope(request, participant, participants), latest.pk if latest else None,
    ])
    if not isinstance(revision, str) or not constant_time_compare(revision, expected):
        raise ValidationError("La préparation a changé.")
    reviewer = get_user_model().objects.filter(pk=_uuid(reviewer_id), is_active=True).first()
    if reviewer is None:
        raise PermissionDenied
    fingerprint, _ = _scope_materials(request, participants, reviewer, lock=True)
    if latest and latest.reviewer_id == reviewer.pk and constant_time_compare(latest.scope_fingerprint, fingerprint):
        return latest
    return AccountMergeRelationReview.objects.create(
        request=request, proposer=participant, reviewer=reviewer,
        sequence=latest.sequence + 1 if latest else 1, scope_fingerprint=fingerprint,
    )


@transaction.atomic
def record_relation_audience(*, actor, request_id, review_id, revision, disposition):
    request, participant, _, participants = locked_participant_preparation_scope(actor=actor, request_id=request_id)
    review = _latest_review(request)
    if review is None or review.pk != _uuid(review_id):
        raise PermissionDenied
    if disposition not in ("approve", "withdraw"):
        raise ValidationError("Disposition indisponible.")
    fingerprint, _ = _scope_materials(request, participants, review.reviewer, lock=True)
    if not constant_time_compare(fingerprint, review.scope_fingerprint):
        raise ValidationError("Le périmètre de l'examen a changé.")
    latest = _choice(review, participant)
    if not isinstance(revision, str) or not constant_time_compare(revision, _choice_token(review, participant, latest)):
        raise ValidationError("La préparation a changé.")
    if latest and latest.disposition == disposition:
        return latest
    return AccountMergeRelationAudienceChoice.objects.create(review=review, participant=participant,
        sequence=latest.sequence + 1 if latest else 1, disposition=disposition)


def _audience(review, participants):
    rows = [_choice(review, p) for p in participants]
    if not all(row and row.disposition == "approve" for row in rows):
        return None
    return _token("makolo.merge.relation-review.audience.v1", [review.pk, [row.pk for row in rows]])


def _reviewer_scope(actor, review_id, *, lock):
    actor_id = _actor_id(actor)
    review = AccountMergeRelationReview.objects.filter(pk=_uuid(review_id), reviewer_id=actor_id).select_related("request__target").first()
    if review is None or not can_review_account_relation(actor):
        raise PermissionDenied
    # The assigned reviewer cannot impersonate a participant. The private
    # internal lock operation uses the fixed request target after exact assignment
    # checks; material is never returned until scope and audience are checked.
    try:
        request, _, _, participants = locked_participant_preparation_scope(
            actor=review.request.target, request_id=review.request_id,
        )
    except ValidationError as exc:
        raise PermissionDenied from exc
    latest = _latest_review(request)
    if latest is None or latest.pk != review.pk:
        raise PermissionDenied
    try:
        fingerprint, projection = _scope_materials(request, participants, actor, lock=lock)
    except ValidationError as exc:
        raise PermissionDenied from exc
    if not constant_time_compare(fingerprint, review.scope_fingerprint):
        raise PermissionDenied
    audience = _audience(review, participants)
    if not audience:
        raise PermissionDenied
    latest_decision = review.decisions.order_by("-sequence").first()
    revision = _token("makolo.merge.relation-review.decision.v1", [
        review.pk, audience, latest_decision.pk if latest_decision else None,
    ])
    return review, audience, projection, latest_decision, revision


@transaction.atomic
def reviewer_relation_review(*, actor, review_id):
    review, audience, projection, latest, revision = _reviewer_scope(actor, review_id, lock=True)
    return {"review_id": review.pk, "materials": projection, "revision": revision,
            "decision": latest.disposition if latest and constant_time_compare(latest.audience_fingerprint, audience) else None}


@transaction.atomic
def record_relation_decision(*, actor, review_id, revision, disposition):
    if not isinstance(disposition, str) or disposition not in DECISIONS:
        raise ValidationError("Décision indisponible.")
    review, audience, _, latest, expected = _reviewer_scope(actor, review_id, lock=True)
    if not isinstance(revision, str) or not constant_time_compare(expected, revision):
        raise ValidationError("L'examen a changé.")
    if latest and latest.disposition == disposition and constant_time_compare(latest.audience_fingerprint, audience):
        return latest
    return AccountMergeRelationDecision.objects.create(review=review,
        sequence=latest.sequence + 1 if latest else 1, audience_fingerprint=audience, disposition=disposition)


def relation_plan_observation(*, request, participants):
    review = _latest_review(request)
    if not review:
        return {"opaque_revision": _token("makolo.merge.relation-review.plan.v1", [])}
    scope = None
    try:
        scope, _ = _scope_materials(request, participants, review.reviewer)
    except (PermissionDenied, ValidationError):
        pass
    audience = _audience(review, participants)
    latest = review.decisions.order_by("-sequence").first()
    return {"opaque_revision": _token("makolo.merge.relation-review.plan.v1", [
        review.pk, review.scope_fingerprint, scope, audience,
        latest.pk if latest else None, latest.disposition if latest else None,
        latest.audience_fingerprint if latest else None,
    ])}
