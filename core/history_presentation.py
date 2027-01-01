from access.models import AccessStatus
from journeys.models import JourneyStatus

from .participant_presentation import access_status_label, journey_status_label


def history_access_label(access):
    if access.status == AccessStatus.USED:
        return "Participé"
    if access.status == AccessStatus.CANCELLED:
        return "Annulé"
    if access.status == AccessStatus.REVOKED:
        return "Révoqué"
    if access.status == AccessStatus.TRANSFERRED:
        return "Transféré"
    if access.status == AccessStatus.EXPIRED:
        return "Expiré"
    if access.status == AccessStatus.VALID:
        return "Terminé"
    return access_status_label(access.status)


def history_journey_label(journey):
    labels = {
        JourneyStatus.FULFILLED: "Démarche terminée",
        JourneyStatus.REJECTED: "Demande refusée",
        JourneyStatus.CANCELLED: "Démarche annulée",
        JourneyStatus.EXPIRED: "Démarche expirée",
    }
    return labels.get(journey.status, journey_status_label(journey.status))


def history_sort_key(*, kind_rank, row):
    """Stable cross-surface order of an existing historical owner row."""
    history_at = getattr(row, "history_at", row.updated_at)
    return (-history_at.timestamp(), -row.created_at.timestamp(), kind_rank, str(row.pk))


def personal_history_coverage():
    """Describe the sources actually represented, not all facts of a Profile."""
    return {
        "state": "partial",
        "owners": ["journey", "access"],
        "message": "Historique visible dans les sources actuellement couvertes.",
    }
