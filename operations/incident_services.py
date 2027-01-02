from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .models import IncidentSeverity, IncidentStatus, OperationsIncident
from .permissions import user_can_manage_incident
from .services import audit_action


TERMINAL_INCIDENT_STATUSES = {IncidentStatus.RESOLVED, IncidentStatus.DISMISSED}
_UNSET = object()


class IncidentReviewConflict(ValidationError):
    """A reviewed incident changed before the operator's decision."""


def _require_incident_manage(actor, incident):
    if not user_can_manage_incident(actor, incident):
        raise PermissionDenied("Vous n’avez pas l’autorité Operations requise dans ce contexte.")


def _normalize_legacy_event_scope(data):
    """Prefer the canonical Event projection without making Event mandatory."""
    event = data.get("event")
    if event is None:
        return data

    activity = data.get("activity")
    if activity is None and event.activity_id:
        activity = event.activity
        data["activity"] = activity

    if data.get("occurrence") is None and activity is not None:
        occurrence = (
            activity.occurrences.filter(start_at=event.start_at, end_at=event.end_at)
            .order_by("id")
            .first()
        )
        if occurrence is not None:
            data["occurrence"] = occurrence

    if data.get("organization") is None:
        if activity is not None and activity.space_id:
            data["organization"] = activity.space
        elif event.organization_id:
            data["organization"] = event.organization
    return data


@transaction.atomic
def create_incident(*, actor, **data):
    data = _normalize_legacy_event_scope(data)
    incident = OperationsIncident(opened_by=actor, **data)
    # full_clean preserves coherence across explicit canonical relations and
    # legacy Event/Payment/ScanLog projections before the authority decision.
    incident.full_clean()
    _require_incident_manage(actor, incident)
    incident.save()
    audit_action(
        actor=actor,
        action="incident.created",
        target_type="operations_incident",
        target_id=incident.pk,
        summary=f"Incident créé: {incident.title}",
        after={
            "status": incident.status,
            "severity": incident.severity,
            "category": incident.category,
            "activity_id": str(incident.activity_id) if incident.activity_id else None,
            "occurrence_id": str(incident.occurrence_id) if incident.occurrence_id else None,
        },
    )
    return incident


@transaction.atomic
def create_incident_from_failure(*, actor, event_reference, consumer, expected_version, **data):
    """Document an explicitly reviewed owner failure; never mutate its delivery."""
    from core.platform_system_projection import operator_failure_reference

    failure = operator_failure_reference(actor, event_reference=event_reference, consumer=consumer, lock=True)
    if failure is None or failure["last_changed"].isoformat() != expected_version:
        raise IncidentReviewConflict("Le traitement a changé depuis votre lecture. Réexaminez la situation.")
    description = (data.get("description") or "").strip()
    if not description:
        raise ValidationError("Décrivez la situation nécessitant un suivi.")
    # The description records the exact observation at incident creation, not
    # a live status or a new formal relationship. No metadata/payload is copied.
    data["description"] = (
        f"Traitement observé en échec lors de la création de cet incident : "
        f"message {failure['event_id']}, destinataire {failure['consumer']}, "
        f"dernière modification {failure['last_changed'].isoformat()}.\n\n"
        + description
    )
    return create_incident(actor=actor, **data)


@transaction.atomic
def update_incident(
    *, incident, actor, status=None, severity=None, assigned_to=_UNSET, resolution=None,
    expected_version=None,
):
    incident = (
        OperationsIncident.objects.select_for_update(of=("self",))
        .select_related("organization", "activity", "occurrence")
        .order_by()
        .get(pk=incident.pk)
    )
    _require_incident_manage(actor, incident)
    if expected_version is not None and incident.updated_at.isoformat() != expected_version:
        raise IncidentReviewConflict("L’incident a changé depuis votre lecture. Examinez son état actuel avant de décider.")
    before = {
        "status": incident.status,
        "severity": incident.severity,
        "assigned_to": str(incident.assigned_to_id) if incident.assigned_to_id else None,
        "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
    }
    now = timezone.now()
    if status is not None:
        if status not in IncidentStatus.values:
            raise ValidationError({"status": "Statut d'incident invalide."})
        incident.status = status
        if status in {IncidentStatus.INVESTIGATING, IncidentStatus.MONITORING} and not incident.acknowledged_at:
            incident.acknowledged_at = now
        if status in TERMINAL_INCIDENT_STATUSES:
            incident.resolved_at = incident.resolved_at or now
        else:
            incident.resolved_at = None
    if severity is not None:
        if severity not in IncidentSeverity.values:
            raise ValidationError({"severity": "Sévérité invalide."})
        incident.severity = severity
    if assigned_to is not _UNSET:
        incident.assigned_to = assigned_to
    if resolution is not None:
        incident.resolution = resolution.strip()
    incident.full_clean()
    _require_incident_manage(actor, incident)
    incident.save()
    after = {
        "status": incident.status,
        "severity": incident.severity,
        "assigned_to": str(incident.assigned_to_id) if incident.assigned_to_id else None,
        "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
    }
    audit_action(
        actor=actor,
        action="incident.updated",
        target_type="operations_incident",
        target_id=incident.pk,
        summary=f"Incident mis à jour: {incident.title}",
        before=before,
        after=after,
    )
    return incident
