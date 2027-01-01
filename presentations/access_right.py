"""Display-only Access lifecycle and declared timing, never validation authority."""
from access.models import AccessStatus
from presentations.product_language import access_status_label


def access_right_presentation(access, *, observed_at):
    """Describe a granted right and its declared window at an owner read.

    This does not evaluate credential, occurrence, use, controller authority
    or admission. No status is changed, and presentation before a valid_from
    opening remains governed by the existing credential owner.
    """
    window_code = None
    window_label = None
    if access.status == AccessStatus.VALID:
        if access.valid_from and observed_at < access.valid_from:
            window_code, window_label = "upcoming", "Période à venir"
        elif access.valid_until and observed_at >= access.valid_until:
            window_code, window_label = "ended", "Période terminée"
        elif access.valid_from or access.valid_until:
            window_code, window_label = "within_declared_bounds", "Dans la période prévue"
    return {
        "label": "Droit accordé" if access.status == AccessStatus.VALID else access_status_label(access.status),
        "window_code": window_code,
        "window_label": window_label,
        "observed_at": observed_at.isoformat(),
    }
