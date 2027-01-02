"""Now admission of a directly owed, standalone personal payment obligation.

Journey-linked obligations already participate in owner Readiness. Do not emit
a duplicate. A finance operator, creator, or beneficiary is not automatically
the debtor of a different Profile or Space.
"""

from django.urls import reverse

from preparation.contextual_actions import classify_contextual_deadline
from presentations.now_owner_attention import personal_owner_attention_situation

from .models import (
    PaymentObligation, PaymentObligationProcessingMode, PaymentObligationStatus,
)


def personal_payment_attention_queryset(profile, observed_at):
    qs = PaymentObligation.objects.all()
    if not getattr(profile, "is_authenticated", False):
        return qs.none()
    return qs.filter(
        payer_profile=profile, payer_space__isnull=True,
        journey__isnull=True, commerce_order__isnull=True,
        processing_mode=PaymentObligationProcessingMode.MAKOLO_PROVIDER,
        status__in=[PaymentObligationStatus.PENDING, PaymentObligationStatus.PROCESSING],
        due_at__lte=observed_at,
    ).order_by("pk")


def personal_payment_attention_situations(rows, profile, observed_at):
    if not getattr(profile, "is_authenticated", False):
        return []
    result = []
    for obligation in rows:
        # Same owner and admissibility even if reused with arbitrary rows.
        if (
            obligation.payer_profile_id != profile.pk or obligation.payer_space_id
            or obligation.journey_id or obligation.commerce_order_id
            or obligation.processing_mode != PaymentObligationProcessingMode.MAKOLO_PROVIDER
            or obligation.status not in {PaymentObligationStatus.PENDING, PaymentObligationStatus.PROCESSING}
            or obligation.due_at is None or obligation.due_at > observed_at
        ):
            continue
        processing = obligation.status == PaymentObligationStatus.PROCESSING
        meaning = (
            "Le règlement est en cours de traitement. Sa confirmation reste attendue."
            if processing else "Une obligation de paiement est arrivée à échéance et reste à régler."
        )
        result.append(personal_owner_attention_situation(
            profile=profile, source_kind="payment_obligation", source_id=obligation.pk,
            kind="payment_obligation.due", context=obligation.label,
            subject="Règlement en confirmation" if processing else "Échéance de paiement",
            state=obligation.status, meaning=meaning,
            reason="payment_obligation_due_processing" if processing else "payment_obligation_due_pending",
            response_type="wait" if processing else "act",
            turn="external" if processing else "profile",
            response_label="Consulter le règlement", owner_label="Paiement",
            native_target="payment_obligation",
            detail_url=reverse("obligation", kwargs={"pk": obligation.pk}),
            web_url=reverse("payments:obligation-start", kwargs={"obligation_pk": obligation.pk}),
            observed_at=observed_at,
            timing={
                "deadline_at": obligation.due_at.isoformat(),
                "deadline_state": classify_contextual_deadline(obligation.due_at, observed_at=observed_at).value,
            },
        ))
    return result
