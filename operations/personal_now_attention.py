"""Current participant Jour J situations backed by Operations, not a schedule.

The QuerySet is a bounded acquisition source (paging is owned by Now). Only
beneficiary facts are candidates. Current owner next-action priority is reused;
permission as operator, a scheduled occurrence, or a historical queue entry
alone never implies personal attention.
"""

from datetime import timedelta, timezone as datetime_timezone

from django.db.models import Exists, OuterRef, Q
from django.urls import reverse

from access.models import Access, AccessStatus
from activities.models import Occurrence, OccurrenceStatus, OccurrenceTimingKind
from journeys.models import Journey
from core.api.now_acquisition import occurrence_now_categories
from presentations.now_owner_attention import personal_owner_attention_situation
from spatiotemporal.temporal import soon_threshold

from .checkpoint_models import OccurrenceCheckpoint
from .checkpoint_selectors import INELIGIBLE_JOURNEY_STATUSES
from .occurrence_live import occurrence_live_phase, _participant_next_action, _participant_access_payload
from .participant_occurrence_live import participant_occurrence_live_available
from .placement_selectors import get_profile_occurrence_placements
from .placement_models import PlacementAssignment
from .queue_models import QueueEntry, QueueEntryStatus
from .queue_selectors import my_queue_entries
from .checkpoint_selectors import next_checkpoint


_ACTIONS = {
    "access_wait": ("Préparation de votre accès", "wait", "external"),
    "queue_called": ("Votre tour", "act", "profile"),
    "queue_wait": ("Votre place dans la file", "wait", "external"),
    "checkpoint_wait": ("Attente d'instructions", "wait", "external"),
    "checkpoint": ("Prochaine étape sur place", "act", "profile"),
    "placement": ("Votre emplacement", "act", "profile"),
}


def personal_occurrence_attention_queryset(profile, observed_at):
    """Cheap SQL overselect of possible current participant operations.

    All-day local date requires the owner's timezone-aware phase below. For
    exact time, no fictitious date-only midnight is introduced.
    """
    qs = Occurrence.objects.filter(status=OccurrenceStatus.SCHEDULED)
    if not getattr(profile, "is_authenticated", False):
        return qs.none()
    journeys = Journey.objects.filter(
        beneficiary=profile, occurrence_id=OuterRef("pk"),
        activity_id=OuterRef("activity_id"),
    ).exclude(status__in=INELIGIBLE_JOURNEY_STATUSES)
    accesses = Access.objects.filter(
        beneficiary=profile, occurrence_id=OuterRef("pk"),
        activity_id=OuterRef("activity_id"),
    )
    # No Journey-linked readiness duplication; standalone pending preparation
    # and an explicitly not-yet-open validity window are real owner facts.
    # Terminal historical Access alone does not prove current engagement.
    standalone_access = accesses.filter(journey__isnull=True).filter(
        Q(status=AccessStatus.PENDING)
        | Q(status=AccessStatus.VALID, valid_from__gt=observed_at)
    ).filter(Q(valid_until__isnull=True) | Q(valid_until__gt=observed_at))
    active_queues = QueueEntry.objects.filter(
        profile=profile, queue__occurrence_id=OuterRef("pk"),
        status__in=[QueueEntryStatus.WAITING, QueueEntryStatus.CALLED],
    )
    pending_checkpoints = OccurrenceCheckpoint.objects.filter(
        occurrence_id=OuterRef("pk"), active=True, required=True,
    ).exclude(observations__profile=profile)
    placements = PlacementAssignment.objects.filter(
        profile=profile, plan__occurrence_id=OuterRef("pk"),
        plan__active=True, ended_at__isnull=True,
    )
    current_day = observed_at.astimezone(datetime_timezone.utc).date()
    # +/- one UTC date encompasses all valid IANA offsets; authoritative
    # occurrence_live_phase uses the Occurrence's own local date.
    date_min, date_max = current_day - timedelta(days=1), current_day + timedelta(days=1)
    return qs.alias(
        now_beneficiary=Exists(journeys), now_access=Exists(accesses),
        now_queue=Exists(active_queues), now_checkpoint=Exists(pending_checkpoints),
        now_placement=Exists(placements),
        now_standalone_access=Exists(standalone_access),
    ).filter(
        Q(
            start_at__lte=observed_at + soon_threshold(),
        ) & (Q(end_at__isnull=True) | Q(end_at__gt=observed_at))
        | Q(timing_kind=OccurrenceTimingKind.ALL_DAY, start_date__lte=date_max)
        & (
            Q(end_date__gte=date_min)
            | Q(end_date__isnull=True, start_date__gte=date_min)
        ),
    ).filter(
        Q(now_beneficiary=True) | Q(now_access=True),
        Q(now_queue=True) | Q(now_checkpoint=True) | Q(now_placement=True)
        | Q(now_standalone_access=True, now_beneficiary=False),
    ).select_related("activity").order_by("pk")


def _standalone_access_wait_supported(occurrence, profile, observed_at, reason):
    """Only an Access-owned waiting fact that is not already a Journey lane."""
    if Journey.objects.filter(
        beneficiary=profile, activity_id=occurrence.activity_id,
        occurrence=occurrence,
    ).exclude(status__in=INELIGIBLE_JOURNEY_STATUSES).exists():
        return False
    accesses = Access.objects.filter(
        beneficiary=profile, activity_id=occurrence.activity_id,
        occurrence=occurrence, journey__isnull=True,
    ).filter(Q(valid_until__isnull=True) | Q(valid_until__gt=observed_at))
    if reason == "participant_access_pending":
        return accesses.filter(status=AccessStatus.PENDING).exists()
    if reason == "participant_access_not_yet_valid":
        return accesses.filter(status=AccessStatus.VALID, valid_from__gt=observed_at).exists()
    return False


def _next_current_attention(occurrence, profile, observed_at, phase):
    """Read the minimum canonical facts needed by Operations' next-action rule.

    On arrival access preparation/called queue precede spatial advice. During live,
    queue/checkpoint/placement precede spatial advice; this slice therefore
    need not invoke external weather/routing or load unrelated capacity/history.
    """
    queues = list(
        my_queue_entries(profile=profile, occurrence=occurrence)
        .filter(status__in=[QueueEntryStatus.CALLED, QueueEntryStatus.WAITING])
        .values("status", "queue__label", "queue__checkpoint_id", "queue__checkpoint__label")
    )
    # Preserve owner ordering: the first called entry wins before waiting.
    queue_rows = [
        {"status": row["status"], "label": row["queue__label"], "checkpoint_id": row["queue__checkpoint_id"]}
        for row in queues
    ]
    flow = {
        "checkpoints": [
            {"id": row["queue__checkpoint_id"], "label": row["queue__checkpoint__label"]}
            for row in queues if row["queue__checkpoint_id"] is not None
        ],
        "next_checkpoint": None,
    }
    if phase == "live" and not any(row["status"] == QueueEntryStatus.CALLED for row in queue_rows):
        checkpoint = next_checkpoint(occurrence=occurrence, profile=profile)
        if checkpoint.checkpoint is not None:
            flow["next_checkpoint"] = {
                "id": checkpoint.checkpoint.pk, "label": checkpoint.checkpoint.label,
                "status": checkpoint.checkpoint.status,
                "blocked_reason": checkpoint.blocked_reason or None,
            }
    placements = []
    if phase == "live" and not queue_rows and flow["next_checkpoint"] is None:
        assignment = get_profile_occurrence_placements(profile, occurrence).first()
        if assignment is not None:
            placements.append({
                "parent_unit": assignment.unit.parent.label if assignment.unit.parent_id else None,
                "unit": assignment.unit.label,
            })
    action = _participant_next_action(
        occurrence=occurrence, phase=phase,
        accesses=_participant_access_payload(profile, occurrence, observed_at),
        placements=placements, flow=flow, queues=queue_rows,
        spatial={"advices": []}, now=observed_at,
    )
    if action.get("type") == "access_wait":
        return action if _standalone_access_wait_supported(
            occurrence, profile, observed_at, action["reason"],
        ) else None
    if phase == "arrival" and action.get("type") != "queue_called":
        return None
    return action if action.get("type") in _ACTIONS else None


def personal_occurrence_attention_situations(rows, profile, observed_at):
    result = []
    for occurrence in rows:
        if not participant_occurrence_live_available(occurrence=occurrence, actor=profile):
            continue
        phase = occurrence_live_phase(occurrence, now=observed_at)
        if phase not in {"arrival", "live"}:
            continue
        action = _next_current_attention(occurrence, profile, observed_at, phase)
        if not action:
            continue
        subject, response, turn = _ACTIONS[action["type"]]
        if action["reason"] == "participant_access_not_yet_valid":
            turn = "none"  # The window opens with time, not an inferred actor.
        item = personal_owner_attention_situation(
            profile=profile, source_kind="occurrence", source_id=occurrence.pk,
            kind="operations.participant_attention", context=occurrence.label or occurrence.activity.title,
            subject=subject, state=action["reason"], meaning=action["label"],
            reason=action["reason"], response_type=response, turn=turn,
            response_label="Ouvrir Jour J", owner_label="Jour J",
            native_target="occurrence_day_of",
            detail_url=reverse("personal-projections:day-of", kwargs={"pk": occurrence.pk}),
            web_url=reverse("core:participant-occurrence-day-of", kwargs={"pk": occurrence.pk}),
            observed_at=observed_at,
        )
        item["quick_filters"] = occurrence_now_categories(occurrence, observed_at)
        result.append(item)
    return result
