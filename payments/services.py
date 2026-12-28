import hashlib
import hmac
import json
from dataclasses import dataclass

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from access.models import AccessStatus
from authorization.constants import PermissionCode
from authorization.services import can, has_platform_authority
from commerce.models import CommerceOrder, CommerceOrderStatus, PaymentMode
from domain_events.contracts import DomainEventType
from events.permissions import user_can_manage_event_finance
from journeys.collaboration_services import can_access_case, is_beneficiary
from organizations.permissions import user_can_manage_organization_finance
from tickets.models import TicketOrder, TicketStatus
from tickets.permissions import user_can_access_order
from tickets.services import _confirm_locked_order, cancel_order, require_active_waitlist_order

from .commerce_bridge import sync_payment_commerce
from .domain_events import emit_payment_domain_event
from .models import (
    Payment,
    PaymentEvent,
    PaymentObligation,
    PaymentObligationProcessingMode,
    PaymentObligationStatus,
    PaymentProvider,
    PaymentStatus,
    Refund,
    RefundStatus,
)
from .obligation_services import (
    create_commerce_payment_obligation,
    mark_obligation_processing,
    refund_payment_obligation,
    restore_obligation_pending,
    satisfy_payment_obligation,
)
from .providers import get_provider_adapter


@dataclass(frozen=True)
class WebhookOutcome:
    event: PaymentEvent
    payment: Payment | None
    duplicate: bool = False


def _sandbox_enabled() -> bool:
    return bool(getattr(settings, "PAYMENTS_SANDBOX_ENABLED", False))


def _payment_actor_can_initiate(actor, order: TicketOrder) -> bool:
    return user_can_access_order(actor, order)


def _commerce_payment_actor_can_initiate(actor, order: CommerceOrder) -> bool:
    if not getattr(actor, "is_authenticated", False):
        return False
    return order.buyer_id == actor.pk


def _obligation_payment_actor_can_initiate(actor, obligation: PaymentObligation) -> bool:
    if not getattr(actor, "is_authenticated", False):
        return False
    if obligation.payer_profile_id:
        return obligation.payer_profile_id == actor.pk
    if obligation.payer_space_id:
        return user_can_manage_organization_finance(actor, obligation.payer_space)
    if obligation.journey_id:
        if is_beneficiary(actor, obligation.journey):
            return True
        return can_access_case(actor, obligation.journey, write=True)
    return False


def _can_manage_financial_context(actor, *, commerce_order=None, obligation=None) -> bool:
    if not getattr(actor, "is_authenticated", False):
        return False
    if has_platform_authority(actor):
        return True
    if commerce_order is not None:
        activity = commerce_order.journey.activity
        space = commerce_order.payee_space or activity.space
        if space is not None and can(actor, PermissionCode.FINANCE_MANAGE, space):
            return True
        return can(actor, PermissionCode.ACTIVITY_FINANCE_MANAGE, activity=activity)
    if obligation is not None:
        if obligation.payee_platform:
            return False
        if obligation.payee_space_id and can(actor, PermissionCode.FINANCE_MANAGE, obligation.payee_space):
            return True
        if obligation.journey_id:
            activity = obligation.journey.activity
            if activity.space_id and can(actor, PermissionCode.FINANCE_MANAGE, activity.space):
                return True
            return can(actor, PermissionCode.ACTIVITY_FINANCE_MANAGE, activity=activity)
    return False


def _payment_actor_can_manage(actor, payment: Payment) -> bool:
    if payment.order_id:
        return user_can_manage_event_finance(actor, payment.order.event)
    if payment.commerce_order_id:
        return _can_manage_financial_context(actor, commerce_order=payment.commerce_order)
    if payment.obligation_id:
        return _can_manage_financial_context(actor, obligation=payment.obligation)
    return False


def _validate_provider(*, provider, actor, event=None):
    adapter = get_provider_adapter(provider)
    if provider == PaymentProvider.SANDBOX and not _sandbox_enabled():
        raise ValidationError("Le fournisseur sandbox est désactivé.")
    if provider == PaymentProvider.MANUAL:
        if event is not None:
            if not user_can_manage_event_finance(actor, event):
                raise PermissionDenied("Seul un responsable finance autorisé peut enregistrer un paiement manuel.")
        elif not has_platform_authority(actor):
            raise PermissionDenied("Un paiement manuel requiert une autorité financière explicite.")
    return adapter


def _payment_from_idempotency_key(key):
    return Payment.objects.select_related("obligation", "commerce_order", "order").filter(idempotency_key=key).first() if key else None


def _apply_provider_initiation(payment, adapter):
    initiation = adapter.initiate(payment=payment)
    checkout_url = (initiation.checkout_url or "").strip()
    if checkout_url and checkout_url != payment.checkout_url:
        payment.checkout_url = checkout_url
        payment.save(update_fields=["checkout_url", "updated_at"])
    return payment


def _restore_obligation_after_failed_attempt(payment):
    if not payment.obligation_id:
        return
    other_live_attempts = Payment.objects.filter(
        obligation_id=payment.obligation_id,
        status__in={PaymentStatus.PENDING, PaymentStatus.PROCESSING},
    ).exclude(pk=payment.pk).exists()
    if not other_live_attempts:
        restore_obligation_pending(obligation=payment.obligation)


@transaction.atomic
def initiate_payment(*, order: TicketOrder, actor, provider: str, method: str, payer_name: str = "", payer_email: str = "", payer_phone: str = "", idempotency_key: str | None = None) -> Payment:
    existing = _payment_from_idempotency_key(idempotency_key)
    if existing:
        if existing.order_id != order.pk:
            raise ValidationError("Cette clé d’idempotence appartient à une autre commande.")
        return existing

    order = (
        TicketOrder.objects.select_for_update(of=("self",))
        .select_related("event__activity", "event__activity__created_by", "event__activity__space", "buyer", "commerce_order")
        .get(pk=order.pk)
    )
    existing = _payment_from_idempotency_key(idempotency_key)
    if existing:
        if existing.order_id != order.pk:
            raise ValidationError("Cette clé d’idempotence appartient à une autre commande.")
        return existing
    if not _payment_actor_can_initiate(actor, order):
        raise PermissionDenied("Vous ne pouvez pas initier le paiement de cette commande.")
    require_active_waitlist_order(order=order)
    if order.is_expired:
        raise ValidationError("Cette commande a expiré.")

    commerce_order = order.commerce_order
    if commerce_order is None:
        from tickets.commerce_capacity_bridge import sync_order_commerce
        commerce_order = sync_order_commerce(order)
    if commerce_order is None:
        raise ValidationError("Cette commande Event n’a pas de CommerceOrder canonique.")
    if commerce_order.status != CommerceOrderStatus.PENDING:
        raise ValidationError("Seule une commande en attente peut être payée.")
    if commerce_order.total <= 0 or commerce_order.payment_mode == PaymentMode.NONE:
        raise ValidationError("Cette commande est gratuite et ne nécessite aucun paiement.")
    if Payment.objects.filter(commerce_order=commerce_order, status=PaymentStatus.SUCCEEDED).exists():
        raise ValidationError("Cette commande possède déjà un paiement réussi.")
    adapter = _validate_provider(provider=provider, actor=actor, event=order.event)
    obligation = create_commerce_payment_obligation(commerce_order=commerce_order, actor=actor)

    payment = Payment(
        order=order,
        commerce_order=commerce_order,
        obligation=obligation,
        initiated_by=actor if getattr(actor, "is_authenticated", False) else None,
        provider=provider,
        method=method,
        amount=commerce_order.total,
        currency=commerce_order.currency,
        payer_name=(payer_name or order.customer_name).strip(),
        payer_email=(payer_email or order.customer_email).strip().lower(),
        payer_phone=payer_phone.strip(),
        idempotency_key=idempotency_key or None,
        metadata={"source": "makolo-event-compat"},
    )
    payment.full_clean()
    try:
        payment.save()
    except IntegrityError as exc:
        existing = _payment_from_idempotency_key(idempotency_key)
        if existing:
            return existing
        raise ValidationError("Impossible de créer ce paiement de façon unique.") from exc
    _apply_provider_initiation(payment, adapter)
    if obligation.status == PaymentObligationStatus.PENDING:
        mark_obligation_processing(obligation=obligation)
    return payment


@transaction.atomic
def initiate_commerce_payment(
    *, commerce_order: CommerceOrder, actor, provider: str, method: str,
    payer_name: str = "", payer_email: str = "", payer_phone: str = "",
    idempotency_key: str | None = None,
) -> Payment:
    existing = _payment_from_idempotency_key(idempotency_key)
    if existing:
        if existing.commerce_order_id != commerce_order.pk:
            raise ValidationError("Cette clé d’idempotence appartient à une autre commande Commerce.")
        return existing

    commerce_order = (
        CommerceOrder.objects.select_for_update(of=("self",))
        .select_related("buyer", "journey", "payee_space", "payee_profile")
        .order_by().get(pk=commerce_order.pk)
    )
    existing = _payment_from_idempotency_key(idempotency_key)
    if existing:
        if existing.commerce_order_id != commerce_order.pk:
            raise ValidationError("Cette clé d’idempotence appartient à une autre commande Commerce.")
        return existing
    if not _commerce_payment_actor_can_initiate(actor, commerce_order):
        raise PermissionDenied("Vous ne pouvez pas initier le paiement de cette commande Commerce.")
    require_active_waitlist_order(commerce_order_id=commerce_order.pk)
    if commerce_order.status != CommerceOrderStatus.PENDING:
        raise ValidationError("Seule une commande Commerce en attente peut être payée.")
    if commerce_order.expires_at and commerce_order.expires_at <= timezone.now():
        raise ValidationError("Cette commande Commerce a expiré.")
    if commerce_order.total <= 0 or commerce_order.payment_mode == PaymentMode.NONE:
        raise ValidationError("Cette commande Commerce ne nécessite aucun paiement provider.")
    if commerce_order.payment_mode not in {PaymentMode.UPFRONT, PaymentMode.AFTER_APPROVAL, PaymentMode.LATER}:
        raise ValidationError("Ce mode de paiement ne requiert pas de transaction provider immédiate.")
    if Payment.objects.filter(commerce_order=commerce_order, status=PaymentStatus.SUCCEEDED).exists():
        raise ValidationError("Cette commande Commerce possède déjà un paiement réussi.")
    adapter = _validate_provider(provider=provider, actor=actor)
    obligation = create_commerce_payment_obligation(commerce_order=commerce_order, actor=actor)

    payer_default = commerce_order.buyer
    payment = Payment(
        order=None,
        commerce_order=commerce_order,
        obligation=obligation,
        initiated_by=actor,
        provider=provider,
        method=method,
        amount=commerce_order.total,
        currency=commerce_order.currency,
        payer_name=(payer_name or getattr(payer_default, "full_name", "") or getattr(payer_default, "username", "")).strip(),
        payer_email=(payer_email or getattr(payer_default, "email", "")).strip().lower(),
        payer_phone=payer_phone.strip(),
        idempotency_key=idempotency_key or None,
        metadata={"source": "commerce"},
    )
    payment.full_clean()
    try:
        payment.save()
    except IntegrityError as exc:
        existing = _payment_from_idempotency_key(idempotency_key)
        if existing:
            return existing
        raise ValidationError("Impossible de créer ce paiement Commerce de façon unique.") from exc
    _apply_provider_initiation(payment, adapter)
    if obligation.status == PaymentObligationStatus.PENDING:
        mark_obligation_processing(obligation=obligation)
    return payment


@transaction.atomic
def initiate_obligation_payment(
    *, obligation: PaymentObligation, actor, provider: str, method: str,
    payer_name: str = "", payer_email: str = "", payer_phone: str = "",
    idempotency_key: str | None = None,
) -> Payment:
    existing = _payment_from_idempotency_key(idempotency_key)
    if existing:
        if existing.obligation_id != obligation.pk:
            raise ValidationError("Cette clé d’idempotence appartient à une autre obligation.")
        return existing
    obligation = (
        PaymentObligation.objects.select_for_update(of=("self",))
        .select_related(
            "journey__activity",
            "journey__beneficiary",
            "commerce_order",
            "payer_profile",
            "payer_space",
        )
        .order_by().get(pk=obligation.pk)
    )
    existing = _payment_from_idempotency_key(idempotency_key)
    if existing:
        if existing.obligation_id != obligation.pk:
            raise ValidationError("Cette clé d’idempotence appartient à une autre obligation.")
        return existing
    if obligation.processing_mode != PaymentObligationProcessingMode.MAKOLO_PROVIDER:
        raise ValidationError("Une obligation externe doit être satisfaite via PaymentEvidence.")
    if obligation.status not in {PaymentObligationStatus.PENDING, PaymentObligationStatus.PROCESSING}:
        raise ValidationError("Cette obligation n’accepte plus de tentative de paiement.")
    if not _obligation_payment_actor_can_initiate(actor, obligation):
        raise PermissionDenied("Vous ne pouvez pas initier le paiement de cette obligation.")
    require_active_waitlist_order(commerce_order_id=obligation.commerce_order_id)
    if Payment.objects.filter(obligation=obligation, status=PaymentStatus.SUCCEEDED).exists():
        raise ValidationError("Cette obligation possède déjà un paiement réussi.")
    adapter = _validate_provider(provider=provider, actor=actor)
    if obligation.payer_profile_id:
        payer_default = obligation.payer_profile
    elif obligation.payer_space_id:
        payer_default = actor
    elif obligation.journey_id:
        payer_default = obligation.journey.beneficiary
    else:
        payer_default = actor
    payment = Payment(
        obligation=obligation,
        commerce_order=obligation.commerce_order,
        initiated_by=actor,
        provider=provider,
        method=method,
        amount=obligation.amount,
        currency=obligation.currency,
        payer_name=(payer_name or getattr(payer_default, "full_name", "") or getattr(payer_default, "username", "")).strip(),
        payer_email=(payer_email or getattr(payer_default, "email", "")).strip().lower(),
        payer_phone=payer_phone.strip(),
        idempotency_key=idempotency_key or None,
        metadata={"source": "payment-obligation", "obligation_reason": obligation.reason},
    )
    payment.full_clean()
    try:
        payment.save()
    except IntegrityError as exc:
        existing = _payment_from_idempotency_key(idempotency_key)
        if existing:
            return existing
        raise ValidationError("Impossible de créer cette tentative de paiement de façon unique.") from exc
    _apply_provider_initiation(payment, adapter)
    if obligation.status == PaymentObligationStatus.PENDING:
        mark_obligation_processing(obligation=obligation)
    return payment


@transaction.atomic
def complete_payment(*, payment: Payment, provider_reference: str, source: str = "provider") -> Payment:
    payment = (
        Payment.objects.select_for_update(of=("self",))
        .select_related("order__event__activity", "commerce_order", "obligation__journey__activity")
        .get(pk=payment.pk)
    )
    if payment.status == PaymentStatus.SUCCEEDED:
        return payment
    if payment.status in {PaymentStatus.FAILED, PaymentStatus.CANCELLED, PaymentStatus.REFUNDED}:
        raise ValidationError("Ce paiement est déjà dans un état terminal incompatible.")

    if payment.order_id:
        order = (
            TicketOrder.objects.select_for_update(of=("self",))
            .select_related("event__activity", "commerce_order", "journey")
            .get(pk=payment.order_id)
        )
        if not order.commerce_order_id:
            raise ValidationError("La commande Event n’a pas de CommerceOrder canonique.")
        if order.commerce_order.status != CommerceOrderStatus.PENDING:
            raise ValidationError("La commande n’est plus en attente de paiement.")
        if order.is_expired:
            raise ValidationError("La commande a expiré avant la confirmation du paiement.")
        if Payment.objects.filter(commerce_order=order.commerce_order, status=PaymentStatus.SUCCEEDED).exclude(pk=payment.pk).exists():
            raise ValidationError("Un autre paiement a déjà confirmé cette commande.")
        _confirm_locked_order(order)
    elif payment.commerce_order_id:
        commerce_order = CommerceOrder.objects.select_for_update(of=("self",)).order_by().get(pk=payment.commerce_order_id)
        if commerce_order.status != CommerceOrderStatus.PENDING:
            raise ValidationError("La commande Commerce n’est plus en attente de paiement.")
        if commerce_order.expires_at and commerce_order.expires_at <= timezone.now():
            raise ValidationError("La commande Commerce a expiré avant la confirmation du paiement.")
        if Payment.objects.filter(commerce_order=commerce_order, status=PaymentStatus.SUCCEEDED).exclude(pk=payment.pk).exists():
            raise ValidationError("Un autre paiement a déjà confirmé cette commande Commerce.")
    elif payment.obligation_id:
        obligation = PaymentObligation.objects.select_for_update(of=("self",)).get(pk=payment.obligation_id)
        if obligation.status not in {PaymentObligationStatus.PENDING, PaymentObligationStatus.PROCESSING}:
            raise ValidationError("L’obligation n’est plus payable.")
        if Payment.objects.filter(obligation=obligation, status=PaymentStatus.SUCCEEDED).exclude(pk=payment.pk).exists():
            raise ValidationError("Un autre paiement a déjà satisfait cette obligation.")
    else:
        raise ValidationError("Le paiement n’a aucune source métier.")

    provider_reference = provider_reference.strip()
    if not provider_reference:
        raise ValidationError("La référence fournisseur est obligatoire.")
    now = timezone.now()
    payment.status = PaymentStatus.SUCCEEDED
    payment.provider_reference = provider_reference
    payment.processed_at = now
    payment.succeeded_at = now
    payment.failure_code = ""
    payment.failure_message = ""
    payment.metadata = {**payment.metadata, "completion_source": source}
    try:
        payment.save(update_fields=["status", "provider_reference", "processed_at", "succeeded_at", "failure_code", "failure_message", "metadata", "updated_at"])
    except IntegrityError as exc:
        raise ValidationError("Référence fournisseur déjà utilisée ou obligation/commande déjà payée.") from exc
    if payment.obligation_id:
        satisfy_payment_obligation(obligation=payment.obligation, source=f"payment:{payment.pk}")
    emit_payment_domain_event(payment, event_type=DomainEventType.PAYMENT_SUCCEEDED)
    sync_payment_commerce(payment)
    return payment


@transaction.atomic
def fail_payment(*, payment: Payment, failure_code: str = "", failure_message: str = "", provider_reference: str = "", source: str = "provider") -> Payment:
    payment = Payment.objects.select_for_update(of=("self",)).select_related("order", "order__event__activity", "commerce_order", "obligation").get(pk=payment.pk)
    if payment.status == PaymentStatus.FAILED:
        return payment
    if payment.status in {PaymentStatus.SUCCEEDED, PaymentStatus.REFUNDED}:
        raise ValidationError("Un paiement réussi ne peut pas être marqué comme échoué.")
    if payment.status == PaymentStatus.CANCELLED:
        return payment
    now = timezone.now()
    payment.status = PaymentStatus.FAILED
    payment.failure_code = failure_code[:120]
    payment.failure_message = failure_message[:500]
    payment.provider_reference = provider_reference.strip()
    payment.processed_at = now
    payment.failed_at = now
    payment.metadata = {**payment.metadata, "failure_source": source}
    payment.save(update_fields=["status", "failure_code", "failure_message", "provider_reference", "processed_at", "failed_at", "metadata", "updated_at"])
    _restore_obligation_after_failed_attempt(payment)
    emit_payment_domain_event(payment, event_type=DomainEventType.PAYMENT_FAILED)
    return payment


@transaction.atomic
def cancel_payment(*, payment: Payment, actor) -> Payment:
    payment = (
        Payment.objects.select_for_update(of=("self",))
        .select_related("order", "order__event__activity", "order__buyer", "commerce_order", "commerce_order__buyer", "obligation__journey__activity", "obligation__payer_profile", "obligation__payer_space")
        .get(pk=payment.pk)
    )
    if payment.order_id:
        allowed = user_can_access_order(actor, payment.order)
    elif payment.commerce_order_id:
        allowed = _commerce_payment_actor_can_initiate(actor, payment.commerce_order)
    else:
        allowed = _obligation_payment_actor_can_initiate(actor, payment.obligation)
    if not allowed:
        raise PermissionDenied("Vous ne pouvez pas annuler ce paiement.")
    if payment.status == PaymentStatus.CANCELLED:
        return payment
    if payment.status in {PaymentStatus.SUCCEEDED, PaymentStatus.REFUNDED}:
        raise ValidationError("Un paiement réussi doit être remboursé, pas annulé.")
    if payment.status == PaymentStatus.FAILED:
        return payment
    get_provider_adapter(payment.provider).cancel(payment=payment)
    payment.status = PaymentStatus.CANCELLED
    payment.cancelled_at = timezone.now()
    payment.processed_at = payment.cancelled_at
    payment.save(update_fields=["status", "cancelled_at", "processed_at", "updated_at"])
    _restore_obligation_after_failed_attempt(payment)
    return payment


@transaction.atomic
def complete_sandbox_payment(*, payment: Payment, actor) -> Payment:
    if not _sandbox_enabled():
        raise ValidationError("Le sandbox de paiement est désactivé.")
    payment = (
        Payment.objects.select_for_update(of=("self",))
        .select_related("order", "order__event__activity", "order__buyer", "commerce_order", "commerce_order__buyer", "obligation__journey__activity", "obligation__payer_profile", "obligation__payer_space")
        .get(pk=payment.pk)
    )
    if payment.provider != PaymentProvider.SANDBOX:
        raise ValidationError("Ce paiement n’utilise pas le fournisseur sandbox.")
    if payment.order_id:
        allowed = user_can_access_order(actor, payment.order)
    elif payment.commerce_order_id:
        allowed = _commerce_payment_actor_can_initiate(actor, payment.commerce_order)
    else:
        allowed = _obligation_payment_actor_can_initiate(actor, payment.obligation)
    if not allowed:
        raise PermissionDenied("Vous ne pouvez pas valider ce paiement.")
    completion = get_provider_adapter(payment.provider).confirm(payment=payment, source="sandbox-ui")
    return complete_payment(payment=payment, provider_reference=completion.provider_reference, source=completion.source)


@transaction.atomic
def complete_manual_payment(*, payment: Payment, actor, provider_reference: str = "") -> Payment:
    payment = (
        Payment.objects.select_for_update(of=("self",))
        .select_related("order", "order__event__activity", "commerce_order__journey__activity", "commerce_order__payee_space", "obligation__journey__activity", "obligation__payee_space")
        .get(pk=payment.pk)
    )
    if payment.provider != PaymentProvider.MANUAL:
        raise ValidationError("Ce paiement n’est pas de type manuel.")
    if not _payment_actor_can_manage(actor, payment):
        raise PermissionDenied("Vous n'avez pas le droit de confirmer ce paiement manuel.")
    completion = get_provider_adapter(payment.provider).confirm(
        payment=payment,
        provider_reference=provider_reference,
        source="manual",
    )
    return complete_payment(payment=payment, provider_reference=completion.provider_reference, source=completion.source)


@transaction.atomic
def refund_payment(*, payment: Payment, actor, reason: str = "", idempotency_key: str | None = None) -> Refund:
    if idempotency_key:
        existing = Refund.objects.filter(idempotency_key=idempotency_key).first()
        if existing:
            if existing.payment_id != payment.pk:
                raise ValidationError("Cette clé d’idempotence appartient à un autre remboursement.")
            return existing

    payment = (
        Payment.objects.select_for_update(of=("self",))
        .select_related("order", "order__event__activity", "commerce_order__journey__activity", "commerce_order__payee_space", "obligation__journey__activity", "obligation__payee_space")
        .get(pk=payment.pk)
    )
    if not _payment_actor_can_manage(actor, payment):
        raise PermissionDenied("Vous ne pouvez pas rembourser ce paiement.")
    if payment.status == PaymentStatus.REFUNDED:
        existing = payment.refunds.filter(status=RefundStatus.SUCCEEDED).first()
        if existing:
            return existing
        raise ValidationError("Ce paiement est déjà remboursé.")
    if payment.status != PaymentStatus.SUCCEEDED:
        raise ValidationError("Seul un paiement réussi peut être remboursé.")
    if payment.order_id and payment.order.tickets.filter(Q(access__status=AccessStatus.USED) | Q(access__isnull=True, status=TicketStatus.USED)).exists():
        raise ValidationError("Un paiement contenant un billet déjà utilisé ne peut pas être remboursé.")

    provider_refund = get_provider_adapter(payment.provider).refund(payment=payment, amount=payment.amount)
    refund = Refund(
        payment=payment,
        requested_by=actor,
        amount=payment.amount,
        currency=payment.currency,
        reason=reason.strip()[:500],
        idempotency_key=idempotency_key or None,
        provider_reference=provider_refund.provider_reference,
    )
    refund.save()
    if payment.order_id:
        cancel_order(order=payment.order, actor=actor)
    now = timezone.now()
    refund.status = RefundStatus.SUCCEEDED
    refund.processed_at = now
    refund.save(update_fields=["status", "processed_at", "updated_at"])
    payment.status = PaymentStatus.REFUNDED
    payment.processed_at = now
    payment.save(update_fields=["status", "processed_at", "updated_at"])
    if payment.obligation_id:
        refund_payment_obligation(obligation=payment.obligation)
    emit_payment_domain_event(payment, event_type=DomainEventType.PAYMENT_REFUNDED)
    sync_payment_commerce(payment)
    return refund


def verify_sandbox_signature(raw_body: bytes, signature: str) -> bool:
    secret = getattr(settings, "PAYMENTS_WEBHOOK_SECRET", "")
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.strip())


def _safe_webhook_payload(payload: dict) -> dict:
    allowed = {"id", "type", "payment_reference", "provider_reference", "failure_code", "failure_message"}
    return {key: payload[key] for key in allowed if key in payload}


def _existing_webhook_outcome(*, event_id: str, payload_hash: str) -> WebhookOutcome | None:
    existing = (
        PaymentEvent.objects.filter(provider=PaymentProvider.SANDBOX, event_id=event_id)
        .select_related("payment").first()
    )
    if not existing:
        return None
    if not hmac.compare_digest(existing.payload_hash, payload_hash):
        raise ValidationError("Identifiant d’événement webhook déjà utilisé avec un payload différent.")
    if not existing.processed:
        return None
    return WebhookOutcome(event=existing, payment=existing.payment, duplicate=True)


def _persist_webhook_failure(event_id, message):
    PaymentEvent.objects.filter(pk=event_id).update(
        processing_error=(message or "")[:500],
        processed_at=timezone.now(),
    )


def process_sandbox_webhook(*, raw_body: bytes, signature: str) -> WebhookOutcome:
    payload_hash = hashlib.sha256(raw_body).hexdigest()
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationError("Payload webhook JSON invalide.") from exc
    if not isinstance(payload, dict):
        raise ValidationError("Payload webhook invalide.")

    event_id = str(payload.get("id", "")).strip()
    event_type = str(payload.get("type", "")).strip()
    if not event_id or not event_type:
        raise ValidationError("Le webhook doit contenir id et type.")
    if not verify_sandbox_signature(raw_body, signature):
        raise PermissionDenied("Signature webhook invalide.")

    existing_outcome = _existing_webhook_outcome(event_id=event_id, payload_hash=payload_hash)
    if existing_outcome:
        return existing_outcome

    event = PaymentEvent.objects.filter(
        provider=PaymentProvider.SANDBOX,
        event_id=event_id,
    ).first()
    if event is not None:
        if not hmac.compare_digest(event.payload_hash, payload_hash):
            raise ValidationError("Identifiant d’événement webhook déjà utilisé avec un payload différent.")
    else:
        try:
            with transaction.atomic():
                event = PaymentEvent.objects.create(
                    provider=PaymentProvider.SANDBOX,
                    event_id=event_id,
                    event_type=event_type,
                    signature_valid=True,
                    payload_hash=payload_hash,
                    payload=_safe_webhook_payload(payload),
                )
        except IntegrityError:
            event = PaymentEvent.objects.filter(
                provider=PaymentProvider.SANDBOX,
                event_id=event_id,
            ).first()
            if event is None:
                raise ValidationError("Impossible d’enregistrer le webhook de façon unique.")
            if not hmac.compare_digest(event.payload_hash, payload_hash):
                raise ValidationError("Identifiant d’événement webhook déjà utilisé avec un payload différent.")

    payment = None
    try:
        with transaction.atomic():
            event = PaymentEvent.objects.select_for_update(of=("self",)).get(pk=event.pk)
            if not hmac.compare_digest(event.payload_hash, payload_hash):
                raise ValidationError("Identifiant d’événement webhook déjà utilisé avec un payload différent.")
            if event.processed:
                return WebhookOutcome(event=event, payment=event.payment, duplicate=True)

            payment_reference = str(payload.get("payment_reference", "")).strip()
            try:
                payment = Payment.objects.select_for_update().get(reference=payment_reference)
            except Payment.DoesNotExist as exc:
                raise ValidationError("Paiement introuvable.") from exc

            if payment.provider != PaymentProvider.SANDBOX:
                raise ValidationError("Fournisseur incompatible avec ce webhook.")

            event.payment = payment
            if event_type == "payment.succeeded":
                completion = get_provider_adapter(payment.provider).confirm(
                    payment=payment,
                    provider_reference=str(payload.get("provider_reference", "")).strip() or f"SBX-WH-{event_id[:40]}",
                    source="sandbox-webhook",
                )
                complete_payment(
                    payment=payment,
                    provider_reference=completion.provider_reference,
                    source=completion.source,
                )
            elif event_type == "payment.failed":
                fail_payment(
                    payment=payment,
                    failure_code=str(payload.get("failure_code", "")),
                    failure_message=str(payload.get("failure_message", "")),
                    provider_reference=str(payload.get("provider_reference", "")),
                    source="sandbox-webhook",
                )
            else:
                raise ValidationError("Type d’événement webhook non pris en charge.")

            event.processed = True
            event.processing_error = ""
            event.processed_at = timezone.now()
            event.save(update_fields=["payment", "processed", "processing_error", "processed_at"])
    except Exception as exc:
        _persist_webhook_failure(event.pk, str(exc))
        raise

    payment.refresh_from_db()
    event.refresh_from_db()
    return WebhookOutcome(event=event, payment=payment)