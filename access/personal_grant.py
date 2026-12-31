"""Bounded personal UI handoff to the existing manual Access owner.

Discovery here is one possible recipient selection path, not a condition on
Access issuance as a domain. Other owner-admitted beneficiaries are not exposed
by this handoff and require an appropriate separate discovery/selection path.
"""
import json

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from activities.models import Activity, Occurrence
from activities.selectors import personal_operating_activities
from authorization.constants import PermissionCode
from authorization.selectors import activity_ids_with_direct_permission

from .manual_grants import (
    _BLOCKED_ACTIVITY_STATUSES,
    _BLOCKED_OCCURRENCE_STATUSES,
    _applicable_admission_pools,
    _lock_beneficiary,
    _validate_grant_scope,
    grant_access_manually,
)
from .models import Access
from .personal_access import personal_access_manage_ids


def personal_grant_scope_ids(actor):
    return set(activity_ids_with_direct_permission(
        actor, PermissionCode.ACTIVITY_ACCESS_VIEW,
    )) & personal_access_manage_ids(actor)


def personal_grant_activities(actor):
    return personal_operating_activities(actor).filter(
        pk__in=personal_grant_scope_ids(actor),
    ).exclude(status__in=_BLOCKED_ACTIVITY_STATUSES)


def grant_scope_available(activity, grant_ids):
    return (
        activity.is_personal and activity.pk in grant_ids
        and activity.status not in _BLOCKED_ACTIVITY_STATUSES
    )


def _activity(actor, activity_id):
    return personal_grant_activities(actor).get(pk=activity_id)


def grant_occurrences(activity, *, at=None):
    at = at or timezone.now()
    return activity.occurrences.exclude(status__in=_BLOCKED_OCCURRENCE_STATUSES).filter(
        Q(end_at__isnull=True) | Q(end_at__gt=at),
    ).order_by("start_date", "start_time", "pk")


def grant_candidate_rows(*, actor, query):
    # Selection-only reuse; no dependency on contact policy in the Access owner.
    from conversations.participant_services import search_profile_contact_candidates

    return search_profile_contact_candidates(actor=actor, query=query, limit=8)


def _selected_recipient(actor, handle):
    # Only a candidate explicitly chosen through the existing identity lookup.
    # Never fall back to an undiscoverable account, e-mail or raw private ID.
    if not isinstance(handle, str) or not 2 <= len(handle) <= 80:
        raise ValidationError("Destinataire indisponible.")
    matches = [candidate for candidate in grant_candidate_rows(actor=actor, query=handle)
               if candidate["identifier"] == handle]
    if len(matches) != 1:
        raise ValidationError("Destinataire indisponible. Reprenez la sélection.")
    recipient = get_user_model().objects.filter(username=handle, is_active=True).first()
    if recipient is None:
        raise ValidationError("Destinataire indisponible. Reprenez la sélection.")
    return recipient, matches[0]


def _occurrence(activity, occurrence_id):
    if occurrence_id is None:
        return None
    return grant_occurrences(activity).get(pk=occurrence_id)


def grant_occurrence_item(occurrence):
    return {
        "id": str(occurrence.pk),
        "label": occurrence.label,
        "date": occurrence.start_date.isoformat() if occurrence.start_date else None,
        "time": occurrence.start_time.strftime("%H:%M") if occurrence.start_time else None,
        "timezone": occurrence.timezone,
    }


def _history(activity, occurrence, recipient, *, lock=False):
    rows = Access.objects.filter(activity=activity, beneficiary=recipient)
    if occurrence is None:
        rows = rows.filter(occurrence__isnull=True)
    else:
        rows = rows.filter(Q(occurrence__isnull=True) | Q(occurrence=occurrence))
    if lock:
        rows = rows.select_for_update(of=("self",))
    return [(str(pk), state, updated.isoformat()) for pk, state, updated in
            rows.order_by("pk").values_list("pk", "status", "updated_at")]


def _version(actor, activity, occurrence, recipient, reason, history):
    values = [
        str(actor.pk), "personal", str(activity.pk), activity.updated_at.isoformat(),
        str(occurrence.pk) if occurrence else None,
        occurrence.updated_at.isoformat() if occurrence else None,
        str(recipient.pk), recipient.username, reason, history,
    ]
    return salted_hmac(
        "makolo.access.personal-manual-grant.v1",
        json.dumps(values, ensure_ascii=False, separators=(",", ":")),
        algorithm="sha256",
    ).hexdigest()


def _check(actor, activity, occurrence, recipient):
    now = timezone.now()
    _validate_grant_scope(
        actor=actor, beneficiary=recipient, activity=activity,
        occurrence=occurrence, now=now,
    )
    # Canonical owner rejects an activity-wide right when a session is needed.
    # No availability or success is promised by this read-only preparation.
    _applicable_admission_pools(activity=activity, occurrence=occurrence)


def prepare_personal_grant(*, actor, activity_id, handle, occurrence_id, reason):
    activity = _activity(actor, activity_id)
    occurrence = _occurrence(activity, occurrence_id)
    recipient, candidate = _selected_recipient(actor, handle)
    _check(actor, activity, occurrence, recipient)
    return {
        "activity": {"id": str(activity.pk), "title": activity.title},
        "recipient": candidate,
        "occurrence": grant_occurrence_item(occurrence) if occurrence else None,
        "reason": reason,
        "expected_version": _version(actor, activity, occurrence, recipient, reason,
                                     _history(activity, occurrence, recipient)),
    }


@transaction.atomic
def confirm_personal_grant(*, actor, activity_id, handle, occurrence_id, reason, expected_version):
    # Match the existing grant owner's lock order and then lock the exact
    # Access history on which the observation depended.
    activity = _activity(actor, activity_id)
    activity = Activity.objects.select_for_update(of=("self",)).order_by().get(pk=activity.pk)
    occurrence = _occurrence(activity, occurrence_id)
    if occurrence is not None:
        occurrence = Occurrence.objects.select_for_update(of=("self",)).order_by().get(pk=occurrence.pk)
    recipient, _ = _selected_recipient(actor, handle)
    recipient = _lock_beneficiary(recipient)
    if not personal_grant_activities(actor).filter(pk=activity.pk).exists():
        raise PermissionDenied("Délivrance non autorisée.")
    if occurrence is not None and not grant_occurrences(activity).filter(pk=occurrence.pk).exists():
        raise ValidationError("Cette date a changé. Reprenez la préparation.")
    current_recipient, _ = _selected_recipient(actor, handle)
    if current_recipient.pk != recipient.pk:
        raise ValidationError("Destinataire indisponible. Reprenez la sélection.")
    _check(actor, activity, occurrence, recipient)
    current = _version(actor, activity, occurrence, recipient, reason,
                       _history(activity, occurrence, recipient, lock=True))
    if not constant_time_compare(current, expected_version):
        raise ValidationError("La situation a changé. Reprenez la préparation de cet accès.")
    return grant_access_manually(
        actor=actor, beneficiary=recipient, activity=activity,
        occurrence=occurrence, reason=reason,
    )
