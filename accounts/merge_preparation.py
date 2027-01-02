"""Minimal participant-facing projection of the preparation workflow."""
from django.utils import timezone

from .merge_consents import merge_consent_summary
from .models import AccountMergeRequest, AccountMergeStatus


def open_merge_requests(user):
    """No discovery of another person's requests by supplied identifier."""
    return AccountMergeRequest.objects.filter(
        status=AccountMergeStatus.OPEN, expires_at__gt=timezone.now(),
        participants__user=user,
    ).order_by("created_at")


def participant_preparation_status(user, row):
    """Projection contains no participant identities or owner-record counts."""
    summary = merge_consent_summary(actor=user, request_id=row.pk)
    return {
        **summary,
        "request_id": row.pk,
        "is_destination": row.target_id == user.pk,
        "execution_available": False,
    }
