from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from .models import DeliveryChannel, DeliveryStatus, Notification, NotificationDelivery


def get_notifications_for_user(user):
    if not getattr(user, "is_authenticated", False):
        return Notification.objects.none()
    # Inbox projections only consume Notification facts. Delivery attempts
    # belong to the transport, and are read separately by its owner.
    return Notification.objects.filter(recipient=user)


def has_unread_notifications(user) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    return Notification.objects.filter(recipient=user, read_at__isnull=True).exists()


def get_unread_notifications_count(user) -> int:
    if not getattr(user, "is_authenticated", False):
        return 0
    return Notification.objects.filter(recipient=user, read_at__isnull=True).count()


def get_due_deliveries(*, limit: int = 100):
    return (
        NotificationDelivery.objects.filter(
            status=DeliveryStatus.QUEUED,
            scheduled_for__lte=timezone.now(),
        )
        .select_related("notification", "notification__recipient")
        .order_by("scheduled_for", "created_at")[:limit]
    )

def operator_delivery_observation(actor, *, at=None, include_demo=False):
    """Owner aggregate only: no individual delivery or notification fields projected.

    SENT is the owner-recorded send status, not receipt or reading.
    The operational population excludes marked demo rows; the legacy overview may
    explicitly retain all rows for compatibility.
    """
    from django.core.exceptions import PermissionDenied
    from authorization.constants import PermissionCode
    from authorization.services import can
    from core.demo_markers import without_demo_seed

    if not getattr(actor, "is_authenticated", False) or not can(actor, PermissionCode.PLATFORM_MANAGE):
        raise PermissionDenied("Autorité système Platform requise.")
    at = at or timezone.now()
    since = at - timedelta(hours=24)
    overdue_before = at - timedelta(minutes=15)
    recent = Q(updated_at__gte=since)
    conditions = {
        "failed_24h": recent & Q(status=DeliveryStatus.FAILED),
        "sent_24h": recent & Q(status=DeliveryStatus.SENT),
        "skipped_24h": recent & Q(status=DeliveryStatus.SKIPPED),
        "overdue": Q(status__in=[DeliveryStatus.QUEUED, DeliveryStatus.PROCESSING], scheduled_for__lt=overdue_before),
    }
    relevant = Q()
    for condition in conditions.values():
        relevant |= condition
    deliveries = NotificationDelivery.objects.all()
    if not include_demo:
        deliveries = without_demo_seed(deliveries, "notification__metadata")
    grouped = deliveries.filter(relevant).order_by().values("channel").annotate(
        **{name: Count("pk", filter=condition) for name, condition in conditions.items()},
    )
    known = {str(value): str(label) for value, label in DeliveryChannel.choices}
    rows = {}
    for group in grouped:
        channel = group["channel"] if group["channel"] in known else "other"
        row = rows.setdefault(channel, {
            "label": known.get(channel, "Autres canaux enregistrés"),
            **dict.fromkeys(conditions, 0),
        })
        for name in conditions:
            row[name] += group[name]
    ordered = [rows[channel] for channel in (*known, "other") if channel in rows]
    return {
        "observed_at": at, "since": since, "overdue_before": overdue_before,
        "demo_excluded": not include_demo, "observed": bool(ordered),
        "rows": ordered,
        **{name: sum(row[name] for row in ordered) for name in conditions},
    }
