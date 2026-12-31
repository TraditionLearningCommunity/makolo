"""Preparing a choice about an explicit personal solicitation preference.

OpenTo is not an Interest, a permission, or a consent to solicitation on
another account. This preparation does not mutate Topics or publish anything.
"""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction
from django.utils.crypto import constant_time_compare

from topics.models import ProfileOpenTo

from .merge_consents import _uuid, locked_source_preparation_scope
from .merge_interest_choices import _token
from .models import AccountMergeOpenToChoice, ProfileVisibilityPolicy
from .profile_visibility import ProfileVisibilityResolver

MAX_OPEN_TO = 256
CHOICES = {"exclude", "request_review"}


def _policy_snapshot(owner, row):
    policies = ProfileVisibilityPolicy.objects.filter(owner=owner).filter(
        models.Q(target_kind="field", field_key="open_to") |
        models.Q(target_kind="open_to", open_to=row)
    ).order_by("pk").prefetch_related("audiences")
    return [(p.pk, p.updated_at, sorted((str(a.pk), a.kind, str(a.selected_profile_id),
             str(a.selected_space_id), str(a.selected_team_id), str(a.selected_group_id))
             for a in p.audiences.all())) for p in policies]


def _eligible(row, resolver):
    return (row.is_active and not row.is_searchable and
            (row.topic_id is None or row.topic.is_active) and not resolver.open_to(row))


def _observation(request, owner, participants, row):
    return _token("makolo.merge.open-to.observation.v1", [
        request.pk, request.target_id, request.expires_at,
        [(p.user_id, p.consented_at, p.consent_revision, p.consent_fingerprint) for p in participants],
        row.pk, row.profile_id, row.kind, row.topic_id,
        row.topic.updated_at if row.topic_id else None,
        row.topic.is_active if row.topic_id else None,
        row.updated_at, row.is_active, row.is_public, row.is_searchable,
        _policy_snapshot(owner, row),
    ])


def _projection(request, participant, owner, participants, row):
    fingerprint = _observation(request, owner, participants, row)
    latest = participant.open_to_choices.filter(open_to_id=row.pk).order_by("-sequence").first()
    revision = _token("makolo.merge.open-to.choice.v1", [fingerprint, latest.pk if latest else None])
    return {
        "open_to_id": row.pk,
        "label": row.get_kind_display() + (" — " + row.topic.label if row.topic_id else ""),
        "revision": revision,
        "disposition": (latest.disposition if latest and
                         constant_time_compare(latest.scope_fingerprint, fingerprint) else None),
        "fingerprint": fingerprint,
        "next_sequence": latest.sequence + 1 if latest else 1,
    }


@transaction.atomic
def own_private_open_to_choices(*, actor, request_id):
    request, participant, owner, participants = locked_source_preparation_scope(actor=actor, request_id=request_id)
    rows = list(ProfileOpenTo.objects.filter(profile=owner, is_active=True, is_searchable=False)
                .filter(models.Q(topic__isnull=True) | models.Q(topic__is_active=True))
                .select_related("topic").order_by("pk")[:MAX_OPEN_TO + 1])
    if len(rows) > MAX_OPEN_TO:
        raise ValidationError("Cette préparation doit être examinée par étapes.")
    resolver = ProfileVisibilityResolver(owner=owner, viewer=None)
    result = []
    for row in rows:
        if _eligible(row, resolver):
            entry = _projection(request, participant, owner, participants, row)
            entry.pop("fingerprint")
            entry.pop("next_sequence")
            result.append(entry)
    return result


@transaction.atomic
def record_private_open_to_choice(*, actor, request_id, open_to_id, revision, disposition):
    request, participant, owner, participants = locked_source_preparation_scope(actor=actor, request_id=request_id)
    if disposition not in CHOICES:
        raise ValidationError("Disposition indisponible.")
    row = ProfileOpenTo.objects.select_for_update(of=("self",)).filter(
        profile=owner, pk=_uuid(open_to_id),
    ).select_related("topic").first()
    if row is None or not _eligible(row, ProfileVisibilityResolver(owner=owner, viewer=None)):
        raise PermissionDenied
    current = _projection(request, participant, owner, participants, row)
    if not isinstance(revision, str) or not constant_time_compare(current["revision"], revision):
        raise ValidationError("La préparation a changé. Vérifiez les dispositions à nouveau.")
    if current["disposition"] == disposition:
        return
    AccountMergeOpenToChoice.objects.create(
        participant=participant, open_to_id=row.pk, scope_fingerprint=current["fingerprint"],
        disposition=disposition, sequence=current["next_sequence"],
    )


def private_open_to_plan_observation(*, request, participants):
    """Only an opaque revision; no solicitation proposal or row enters the client."""
    parts = []
    complete = True
    for participant in participants:
        if participant.user_id == request.target_id:
            continue
        ids = list(participant.open_to_choices.order_by("open_to_id")
                   .values_list("open_to_id", flat=True).distinct()[:MAX_OPEN_TO + 1])
        if len(ids) > MAX_OPEN_TO:
            complete = False
            parts.append((participant.pk, "scope_cap_exceeded"))
            continue
        owner = participant.user
        resolver = ProfileVisibilityResolver(owner=owner, viewer=None)
        for row_id in ids:
            latest = participant.open_to_choices.filter(open_to_id=row_id).order_by("-sequence").first()
            row = ProfileOpenTo.objects.filter(pk=row_id, profile=owner).select_related("topic").only(
                "id", "profile", "kind", "topic", "updated_at", "is_active", "is_public", "is_searchable",
                "topic__updated_at", "topic__is_active",
            ).first()
            observed = _observation(request, owner, participants, row) if row else None
            current = bool(row and _eligible(row, resolver) and
                           constant_time_compare(latest.scope_fingerprint, observed))
            parts.append((participant.pk, row_id, latest.pk, latest.sequence,
                          latest.scope_fingerprint, latest.disposition, observed, current))
    return {"scope_complete": complete,
            "opaque_revision": _token("makolo.merge.open-to.plan-observation.v1", parts)}
