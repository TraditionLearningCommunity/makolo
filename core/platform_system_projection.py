"""Safe, read-only System projections; Domain Events own facts and delivery.

No payload, traceback, idempotency key or secrets are projected. Retry and
requeue remain technical Admin operations until their owner workflow has
consumer-specific impact analysis, idempotence and audit.
"""
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count
from django.utils import timezone

from authorization.constants import PermissionCode
from authorization.services import can
from core.models import DomainEventConsumption, DomainEventConsumptionStatus, DomainEventOutbox


FAILURE_LIMIT = 30


def _require_system_authority(actor):
    if not getattr(actor, "is_authenticated", False) or not can(actor, PermissionCode.PLATFORM_MANAGE):
        raise PermissionDenied("Autorité système Platform requise.")


def _failed_consumptions():
    return DomainEventConsumption.objects.filter(status=DomainEventConsumptionStatus.FAILED)


def _safe_failure_values(queryset):
    return queryset.order_by("-updated_at", "id").values(
        "event_id", "event__event_type", "consumer", "attempts",
        "max_attempts", "status", "updated_at",
    )


def _failure_row(row):
    return {
        "event_id": str(row["event_id"]),
        "event_type": row["event__event_type"],
        "consumer": row["consumer"],
        "attempts": row["attempts"],
        "max_attempts": row["max_attempts"],
        "status": row["status"],
        "last_changed": row["updated_at"],
    }


def operator_failure_reference(actor, *, event_reference, consumer, lock=False):
    """Exact safe failure reference, with optional lock for an owner write transaction."""
    _require_system_authority(actor)
    try:
        event_id = UUID(event_reference)
    except (ValueError, TypeError, AttributeError):
        return None
    if (str(event_id) != event_reference.lower() or not consumer or len(consumer) > 100
            or any(ord(char) < 32 for char in consumer)):
        return None
    queryset = _failed_consumptions().filter(event_id=event_id, consumer=consumer)
    if lock:
        # Lock only the matching consumption, not its immutable event.
        queryset = queryset.select_for_update(of=("self",))
    row = _safe_failure_values(queryset).first()
    return _failure_row(row) if row else None


def operator_failed_event_page(actor, *, event_reference="", consumer="", page=None):
    """Read the same failures as the overview, paginated and strictly narrowed."""
    _require_system_authority(actor)
    queryset = _failed_consumptions()
    invalid_filter = False
    event_reference = event_reference.strip()
    consumer = consumer.strip()
    if event_reference:
        try:
            event_id = UUID(event_reference)
        except (ValueError, TypeError, AttributeError):
            invalid_filter = True
        else:
            if str(event_id) != event_reference.lower():
                invalid_filter = True
            else:
                queryset = queryset.filter(event_id=event_id)
    if consumer:
        if len(consumer) > 100 or any(ord(char) < 32 for char in consumer):
            invalid_filter = True
        else:
            queryset = queryset.filter(consumer=consumer)
    if invalid_filter:
        queryset = queryset.none()
    result = Paginator(_safe_failure_values(queryset), FAILURE_LIMIT).get_page(page)
    result.object_list = [_failure_row(row) for row in result]
    return {
        "failure_page": result,
        "event_reference": event_reference if not invalid_filter else "",
        "consumer_filter": consumer if not invalid_filter else "",
        "invalid_filter": invalid_filter,
        "observed_at": timezone.now(),
    }


def operator_event_status(actor):
    _require_system_authority(actor)
    event_counts = {
        row["status"]: row["total"]
        for row in DomainEventOutbox.objects.order_by().values("status").annotate(total=Count("id"))
    }
    consumption_counts = {
        row["status"]: row["total"]
        for row in DomainEventConsumption.objects.order_by().values("status").annotate(total=Count("id"))
    }
    affected = list(_safe_failure_values(_failed_consumptions())[:FAILURE_LIMIT + 1])
    return {
        "observed_at": timezone.now(),
        "event_counts": event_counts,
        "consumption_counts": consumption_counts,
        "events_observed": bool(event_counts),
        "consumptions_observed": bool(consumption_counts),
        "failure_limit": FAILURE_LIMIT,
        "failures_truncated": len(affected) > FAILURE_LIMIT,
        "failures": [_failure_row(row) for row in affected[:FAILURE_LIMIT]],
        "coverage": "Outbox et consommations Domain Events uniquement",
        "requeue_available": False,
    }
