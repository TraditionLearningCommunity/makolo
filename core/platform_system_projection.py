"""Safe, read-only System projections; Domain Events own facts and delivery.

No payload, traceback, idempotency key or secrets are projected. Retry and
requeue remain technical Admin operations until their owner workflow has
consumer-specific impact analysis, idempotence and audit.
"""
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.utils import timezone

from authorization.constants import PermissionCode
from authorization.services import can
from core.models import DomainEventConsumption, DomainEventConsumptionStatus, DomainEventOutbox


FAILURE_LIMIT = 30


def operator_event_status(actor):
    if not getattr(actor, "is_authenticated", False) or not can(actor, PermissionCode.PLATFORM_MANAGE):
        raise PermissionDenied("Autorité système Platform requise.")
    event_counts = {
        row["status"]: row["total"]
        for row in DomainEventOutbox.objects.order_by().values("status").annotate(total=Count("id"))
    }
    consumption_counts = {
        row["status"]: row["total"]
        for row in DomainEventConsumption.objects.order_by().values("status").annotate(total=Count("id"))
    }
    affected = list(
        DomainEventConsumption.objects.filter(status=DomainEventConsumptionStatus.FAILED)
        .order_by("-updated_at", "id").values(
            "event_id", "event__event_type", "consumer", "attempts",
            "max_attempts", "status", "updated_at",
        )[:FAILURE_LIMIT + 1]
    )
    return {
        "observed_at": timezone.now(),
        "event_counts": event_counts,
        "consumption_counts": consumption_counts,
        "events_observed": bool(event_counts),
        "consumptions_observed": bool(consumption_counts),
        "failure_limit": FAILURE_LIMIT,
        "failures_truncated": len(affected) > FAILURE_LIMIT,
        "failures": [
            {
                "event_id": str(row["event_id"]),
                "event_type": row["event__event_type"],
                "consumer": row["consumer"],
                "attempts": row["attempts"],
                "max_attempts": row["max_attempts"],
                "status": row["status"],
                "last_changed": row["updated_at"],
            } for row in affected[:FAILURE_LIMIT]
        ],
        "coverage": "Outbox et consommations Domain Events uniquement",
        "requeue_available": False,
    }
