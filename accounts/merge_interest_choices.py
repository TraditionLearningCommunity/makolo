"""Source-only proposals on Topics' effectively non-public Interests.

These are deliberately not a transfer executor. The destination never sees the
source labels, IDs, disposition or proposal counts. All current preparation
consents are prerequisites, not proof of sameness of the two persons.
"""
import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction
from django.utils.crypto import constant_time_compare, salted_hmac

from topics.models import ProfileInterest
from .models import AccountMergeInterestChoice, ProfileVisibilityPolicy
from .profile_visibility import ProfileVisibilityResolver
from .merge_consents import _uuid, locked_source_preparation_scope

MAX_INTERESTS = 256
CHOICES = {"exclude", "request_private"}


def _token(key, payload):
    return salted_hmac(key, json.dumps(payload, separators=(",", ":"), default=str),
                       algorithm="sha256").hexdigest()


def _policy_snapshot(owner, interest):
    policies = list(ProfileVisibilityPolicy.objects.filter(owner=owner)
                    .filter(models.Q(target_kind="field", field_key="interests") |
                            models.Q(target_kind="interest", interest=interest))
                    .order_by("pk").prefetch_related("audiences"))
    return [(p.pk, p.updated_at, sorted((str(a.pk), a.kind, str(a.selected_profile_id),
             str(a.selected_space_id), str(a.selected_team_id), str(a.selected_group_id))
             for a in p.audiences.all())) for p in policies]




def _observation(request, owner, participants, interest):
    return _token("makolo.merge.interest.observation.v1", [
        request.pk, request.target_id, request.expires_at,
        [(p.user_id, p.consented_at, p.consent_revision, p.consent_fingerprint) for p in participants],
        interest.pk, interest.profile_id, interest.topic_id, interest.topic.updated_at,
        interest.topic.is_active, interest.updated_at, interest.is_public,
        _policy_snapshot(owner, interest),
    ])


def _projection(request, participant, owner, participants, interest):
    fingerprint = _observation(request, owner, participants, interest)
    latest = participant.interest_choices.filter(interest_id=interest.pk).order_by(
        "-sequence").first()
    revision = _token("makolo.merge.interest.choice.v1", [
        fingerprint, latest.pk if latest else None,
    ])
    return {
        "interest_id": interest.pk, "label": interest.topic.label, "revision": revision,
        "disposition": (latest.disposition if latest and
                         constant_time_compare(latest.scope_fingerprint, fingerprint) else None),
        "fingerprint": fingerprint,
        "next_sequence": latest.sequence + 1 if latest else 1,
    }


@transaction.atomic
def own_private_interest_choices(*, actor, request_id):
    request, participant, owner, participants = locked_source_preparation_scope(actor=actor, request_id=request_id)
    rows = list(ProfileInterest.objects.filter(profile=owner, topic__is_active=True)
                .select_related("topic").order_by("pk")[:MAX_INTERESTS + 1])
    if len(rows) > MAX_INTERESTS:
        raise ValidationError("Cette préparation doit être examinée par étapes.")
    resolver = ProfileVisibilityResolver(owner=owner, viewer=None)
    result = []
    for row in rows:
        if not resolver.interest(row):
            entry = _projection(request, participant, owner, participants, row)
            entry.pop("fingerprint")
            entry.pop("next_sequence")
            result.append(entry)
    return result


@transaction.atomic
def record_private_interest_choice(*, actor, request_id, interest_id, revision, disposition):
    request, participant, owner, participants = locked_source_preparation_scope(actor=actor, request_id=request_id)
    if disposition not in CHOICES:
        raise ValidationError("Disposition indisponible.")
    interest = ProfileInterest.objects.select_for_update(of=("self",)).filter(
        profile=owner, pk=_uuid(interest_id), topic__is_active=True,
    ).select_related("topic").first()
    if interest is None or ProfileVisibilityResolver(owner=owner, viewer=None).interest(interest):
        raise PermissionDenied
    current = _projection(request, participant, owner, participants, interest)
    if not isinstance(revision, str) or not constant_time_compare(current["revision"], revision):
        raise ValidationError("La préparation a changé. Vérifiez les dispositions à nouveau.")
    if current["disposition"] == disposition:
        return
    AccountMergeInterestChoice.objects.create(
        participant=participant, interest_id=interest.pk,
        scope_fingerprint=current["fingerprint"], disposition=disposition,
        sequence=current["next_sequence"],
    )



def private_interest_plan_observation(*, request, participants):
    """Internal opaque observation only; no private choice or label returned.

    The caller already holds all participant/request locks. The bounded owner
    review contains proposed dispositions, never authorization to transfer.
    """
    parts = []
    complete = True
    for participant in participants:
        if participant.user_id == request.target_id:
            continue
        ids = list(participant.interest_choices.order_by("interest_id")
                   .values_list("interest_id", flat=True).distinct()[:MAX_INTERESTS + 1])
        if len(ids) > MAX_INTERESTS:
            complete = False
            parts.append((participant.pk, "scope_cap_exceeded"))
            continue
        owner = participant.user
        resolver = ProfileVisibilityResolver(owner=owner, viewer=None)
        for interest_id in ids:
            latest = participant.interest_choices.filter(interest_id=interest_id).order_by("-sequence").first()
            interest = (ProfileInterest.objects.filter(pk=interest_id, profile=owner)
                        .select_related("topic").only("id", "profile", "topic", "updated_at", "is_public",
                                                       "topic__updated_at", "topic__is_active").first())
            observed = _observation(request, owner, participants, interest) if interest else None
            current = bool(interest and interest.topic.is_active and not resolver.interest(interest)
                           and constant_time_compare(latest.scope_fingerprint, observed))
            parts.append((participant.pk, interest_id, latest.pk, latest.sequence,
                          latest.scope_fingerprint, latest.disposition, observed, current))
    return {"scope_complete": complete,
            "opaque_revision": _token("makolo.merge.interest.plan-observation.v1", parts)}
