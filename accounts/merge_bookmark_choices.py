"""Exact Discovery bookmark owner dispositions, not a general merge executor."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.crypto import constant_time_compare

from activities.models import Activity
from discovery.api.composition import detail_candidate, set_saved_state
from discovery.models import ActivityBookmark
from opportunities.models import Opportunity, OpportunitySave
from groups.models import ActivityGroupEligibility, GroupMembership

from .merge_consents import _uuid, locked_participant_preparation_scope, locked_source_preparation_scope
from .merge_identity_declarations import _scope
from .merge_interest_choices import _token
from .models import AccountMergeBookmarkChoice, AccountMergeBookmarkDecision

MAX_BOOKMARKS = 256
MAX_ADMISSION_ROWS = 256
KINDS = ("activity", "opportunity")


def _rows(participant, kind):
    if kind == "activity":
        return ActivityBookmark.objects.filter(user_id=participant.user_id)
    if kind == "opportunity":
        return OpportunitySave.objects.filter(profile_id=participant.user_id)
    raise ValidationError("Référence indisponible.")


def _subject(row, kind, *, lock=False):
    if kind == "activity":
        qs = Activity.objects.filter(pk=row.activity_id)
    else:
        qs = Opportunity.objects.filter(pk=row.opportunity_id)
    if lock:
        qs = qs.select_for_update(of=("self",))
    return qs.first()


def _admission(subject, kind, actor):
    if subject is None:
        return None
    families = ("activity", "service_activity", "funding_activity") if kind == "activity" else ("opportunity",)
    for family in families:
        if detail_candidate(family, subject.pk, profile=actor) is not None:
            return family
    return None


def _admission_revision(subject, kind, actor):
    """Bind existing owner gate and own membership revisions, never expose them."""
    if kind != "activity":
        return []
    gates = list(ActivityGroupEligibility.objects.filter(activity=subject).order_by("pk").values_list(
        "pk", "group_id", "status", "updated_at", "revoked_at")[:MAX_ADMISSION_ROWS+1])
    if len(gates) > MAX_ADMISSION_ROWS:
        raise ValidationError("Cette préparation doit être examinée par étapes.")
    memberships = list(GroupMembership.objects.filter(profile=actor, group_id__in=[row[1] for row in gates])
        .order_by("pk").values_list("pk", "group_id", "status", "updated_at", "joined_at")[:MAX_ADMISSION_ROWS+1])
    if len(memberships) > MAX_ADMISSION_ROWS:
        raise ValidationError("Cette préparation doit être examinée par étapes.")
    return [gates, memberships]


def _label(subject, kind):
    return subject.title if kind == "activity" else subject.current_revision.title


def _source_state(request, participant, participants, kind, row, subject):
    family = _admission(subject, kind, participant.user)
    if family is None:
        return None
    owner_revision = (subject.pk, subject.updated_at, _label(subject, kind),
                      subject.current_revision_id if kind == "opportunity" else None, family,
                      _admission_revision(subject, kind, participant.user))
    observation = _token("makolo.merge.bookmark.source.v1", [
        _scope(request, participant, participants), kind, row.pk, row.created_at, owner_revision,
    ])
    latest = participant.bookmark_choices.filter(kind=kind, bookmark_id=row.pk).order_by("-sequence").first()
    current = bool(latest and constant_time_compare(latest.scope_fingerprint, observation))
    revision = _token("makolo.merge.bookmark.source-choice.v1", [observation, latest.pk if latest else None])
    return observation, latest, current, revision


@transaction.atomic
def own_bookmark_choices(*, actor, request_id):
    request, participant, _, participants = locked_source_preparation_scope(actor=actor, request_id=request_id)
    result = []
    for kind in KINDS:
        rows = list(_rows(participant, kind).order_by("pk")[:MAX_BOOKMARKS + 1])
        if len(rows) > MAX_BOOKMARKS:
            raise ValidationError("Cette préparation doit être examinée par étapes.")
        for row in rows:
            subject = _subject(row, kind)
            state = _source_state(request, participant, participants, kind, row, subject)
            if state is None:
                continue
            _, latest, current, revision = state
            result.append({"kind": kind, "bookmark_id": row.pk, "label": _label(subject, kind),
                           "revision": revision, "disposition": latest.disposition if current else None})
    return result


@transaction.atomic
def record_bookmark_choice(*, actor, request_id, kind, bookmark_id, revision, disposition):
    request, participant, _, participants = locked_source_preparation_scope(actor=actor, request_id=request_id)
    if disposition not in ("offer", "exclude"):
        raise ValidationError("Disposition indisponible.")
    row = _rows(participant, kind).select_for_update(of=("self",)).filter(pk=_uuid(bookmark_id)).first()
    if row is None:
        raise PermissionDenied
    subject = _subject(row, kind, lock=True)
    state = _source_state(request, participant, participants, kind, row, subject)
    if state is None:
        raise PermissionDenied
    observation, latest, current, expected = state
    if not isinstance(revision, str) or not constant_time_compare(revision, expected):
        raise ValidationError("La proposition a changé.")
    if current and latest.disposition == disposition:
        return latest
    return AccountMergeBookmarkChoice.objects.create(participant=participant, kind=kind, bookmark_id=row.pk,
        scope_fingerprint=observation, sequence=latest.sequence+1 if latest else 1, disposition=disposition)


def _target_state(request, participants, target, choice, *, lock=False):
    source = next((p for p in participants if p.pk == choice.participant_id and p.user_id != request.target_id), None)
    if source is None or choice.disposition != "offer":
        return None
    source_rows = _rows(source, choice.kind).filter(pk=choice.bookmark_id)
    if lock:
        source_rows = source_rows.select_for_update(of=("self",))
    row = source_rows.first()
    if row is None:
        return None
    subject = _subject(row, choice.kind, lock=lock)
    state = _source_state(request, source, participants, choice.kind, row, subject)
    if state is None:
        return None
    source_observation, current_choice, current, _ = state
    if not current or current_choice.pk != choice.pk:
        return None
    family = _admission(subject, choice.kind, target.user)
    if family is None:
        return None
    target_rows = _rows(target, choice.kind).filter(**{
        "activity_id" if choice.kind == "activity" else "opportunity_id": subject.pk,
    })
    if lock:
        target_rows = target_rows.select_for_update(of=("self",))
    target_saved = target_rows.first()
    observation = _token("makolo.merge.bookmark.target.v1", [
        _scope(request, target, participants), source_observation, choice.pk,
        family, _admission_revision(subject, choice.kind, target.user),
        target_saved.pk if target_saved else None, target_saved.created_at if target_saved else None,
    ])
    latest = choice.decisions.order_by("-sequence").first()
    revision = _token("makolo.merge.bookmark.target-choice.v1", [observation, latest.pk if latest else None])
    return subject, family, target_saved, observation, latest, revision


def _current_proposals(participants, target_id):
    # Latest proposal per source exact row, bounded independently per kind.
    for source in participants:
        if source.user_id == target_id:
            continue
        for kind in KINDS:
            ids = list(source.bookmark_choices.filter(kind=kind).order_by("bookmark_id")
                       .values_list("bookmark_id", flat=True).distinct()[:MAX_BOOKMARKS+1])
            if len(ids) > MAX_BOOKMARKS:
                raise ValidationError("Cette préparation doit être examinée par étapes.")
            for row_id in ids:
                yield source.bookmark_choices.filter(kind=kind, bookmark_id=row_id).order_by("-sequence").first()


@transaction.atomic
def offered_bookmark_choices(*, actor, request_id):
    request, target, _, participants = locked_participant_preparation_scope(actor=actor, request_id=request_id)
    if target.user_id != request.target_id:
        raise PermissionDenied
    result = []
    for choice in _current_proposals(participants, request.target_id):
        state = _target_state(request, participants, target, choice)
        if state is None:
            continue
        subject, _, saved, observation, latest, revision = state
        result.append({"proposal_id": choice.pk, "label": _label(subject, choice.kind),
            "saved": saved is not None, "revision": revision,
            "disposition": latest.disposition if latest and constant_time_compare(latest.scope_fingerprint, observation) else None})
    return result


@transaction.atomic
def decide_bookmark_choice(*, actor, request_id, proposal_id, revision, disposition):
    request, target, owner, participants = locked_participant_preparation_scope(actor=actor, request_id=request_id)
    if target.user_id != request.target_id:
        raise PermissionDenied
    if disposition not in ("save", "decline"):
        raise ValidationError("Disposition indisponible.")
    choice = AccountMergeBookmarkChoice.objects.filter(
        pk=_uuid(proposal_id), participant__request=request,
    ).first()
    if choice is None:
        raise PermissionDenied
    state = _target_state(request, participants, target, choice, lock=True)
    if state is None:
        raise PermissionDenied
    subject, family, saved, observation, latest, expected = state
    if not isinstance(revision, str) or not constant_time_compare(revision, expected):
        raise ValidationError("La proposition a changé.")
    if latest and constant_time_compare(latest.scope_fingerprint, observation):
        if (disposition == "save" and latest.disposition in ("saved", "kept")) or (
                disposition == "decline" and latest.disposition == "declined"):
            return latest
    outcome = "declined"
    retained_id = None
    if disposition == "save":
        # Ordinary save by the current destination account. This is not a
        # source transfer or final merge mutation. Recheck via canonical owner.
        result = set_saved_state(family, subject.pk, profile=owner, save=True)
        if result is None:
            raise ValidationError("Cette référence n'est plus disponible.")
        after = _target_state(request, participants, target, choice, lock=True)
        if after is None or after[2] is None:
            raise ValidationError("L'enregistrement n'a pas pu être confirmé.")
        retained_id = after[2].pk
        outcome = "kept" if saved is not None else "saved"
        observation = after[3]
    # Declining never unsaves an independently held bookmark.
    return AccountMergeBookmarkDecision.objects.create(proposal=choice,
        sequence=latest.sequence+1 if latest else 1, scope_fingerprint=observation,
        disposition=outcome, target_bookmark_id=retained_id)


def bookmark_disposition_plan_observation(*, request, participants):
    parts = []
    complete = True
    target = next(p for p in participants if p.user_id == request.target_id)
    try:
        for choice in _current_proposals(participants, request.target_id):
            state = _target_state(request, participants, target, choice)
            latest = choice.decisions.order_by("-sequence").first()
            parts.append((choice.pk, choice.scope_fingerprint, choice.disposition,
                          state[3] if state else None, latest.pk if latest else None,
                          latest.disposition if latest else None, latest.scope_fingerprint if latest else None))
    except ValidationError:
        complete = False
        parts = []
    return {"scope_complete":complete, "opaque_revision":_token("makolo.merge.bookmark.plan.v1", parts)}
