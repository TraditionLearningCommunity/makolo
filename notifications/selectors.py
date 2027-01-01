from django.utils import timezone

from .models import DeliveryStatus, Notification, NotificationDelivery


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
