"""Explicit observations on the existing append-only external outcome owner."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.crypto import constant_time_compare, salted_hmac

from authorization.constants import PermissionCode
from authorization.selectors import has_direct_activity_permission
from journeys.service_authorization import CASE_SCOPE_VIEW_ALL, CASE_SCOPE_VIEW_ASSIGNED, service_case_scope

from . import t33_services
from .models import ServiceJourneyContext, ServiceOutcomeEventType


# Submission lifecycle events remain owned by actual ServiceSubmission
# transitions. This observation entry only reports an external outcome.
OBSERVED_OUTCOME_TYPES = (
    ServiceOutcomeEventType.UNDER_REVIEW,
    ServiceOutcomeEventType.ACTION_REQUIRED,
    ServiceOutcomeEventType.INTERVIEW,
    ServiceOutcomeEventType.SUCCESSFUL,
    ServiceOutcomeEventType.UNSUCCESSFUL,
    ServiceOutcomeEventType.OTHER,
)


class StaleOutcomeObservation(ValidationError):
    pass


def can_record_observed_outcome(actor, journey):
    return (
        service_case_scope(actor, journey) in {CASE_SCOPE_VIEW_ALL, CASE_SCOPE_VIEW_ASSIGNED}
        and all(
            has_direct_activity_permission(actor, journey.activity, code)
            for code in (
                PermissionCode.ACTIVITY_SERVICES_CASES_MANAGE,
                PermissionCode.ACTIVITY_SERVICES_OUTCOMES_MANAGE,
            )
        )
    )


def outcome_observation_version(actor, context):
    # Every canonical append changes the count, even an older observation
    # which does not change current_outcome or context.updated_at.
    return salted_hmac(
        "makolo.services.observed-outcome.v1",
        f"{actor.pk}:{context.pk}:{context.outcome_events.count()}",
        algorithm="sha256",
    ).hexdigest()


@transaction.atomic
def record_observed_outcome(*, actor, context, expected_version, event_type, occurred_at, note="", external_reference=""):
    locked = (
        ServiceJourneyContext.objects.select_for_update(of=("self",))
        .select_related("journey__activity")
        .order_by()
        .get(pk=context.pk)
    )
    if not can_record_observed_outcome(actor, locked.journey):
        raise PermissionDenied("Ce constat exige une autorité Services active.")
    if not constant_time_compare(expected_version, outcome_observation_version(actor, locked)):
        raise StaleOutcomeObservation("La situation a changé. Relisez le dossier avant de confirmer.")
    if event_type not in OBSERVED_OUTCOME_TYPES:
        raise ValidationError("Ce constat ne remplace pas une tentative de soumission.")
    # Resolve through the module (Services installs the canonical runtime
    # authorization wrapper there). Its own chronology and events are preserved.
    return t33_services.record_service_outcome(
        context=locked, actor=actor, event_type=event_type,
        occurred_at=occurred_at, note=note, external_reference=external_reference,
    )
