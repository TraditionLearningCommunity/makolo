import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.signing import BadSignature, Signer
from django.db import IntegrityError, transaction
from django.utils import timezone

from access.legacy_bridge import transfer_access_beneficiary
from access.models import AccessStatus, CredentialStatus
from access.services import cancel_access, resolve_access_credential
from capacity.selectors import capacity_availability
from commerce.models import CommerceOrderStatus, OfferStatus, PaymentMode
from commerce.services import (
    cancel_order as cancel_commerce_order,
    confirm_order as confirm_commerce_order,
    create_order as create_commerce_order,
    expire_order as expire_commerce_order,
    update_offer,
)
from events.models import Event, EventStatus
from events.permissions import user_can_manage_event, user_can_manage_event_finance
from journeys.models import JourneyStatus, WorkflowKind
from journeys.services import cancel_journey, create_journey, fulfill_journey

from .models import (
    QR_SIGNING_SALT,
    Ticket,
    TicketOrder,
    TicketOrderItem,
    TicketOrderStatus,
    TicketStatus,
    TicketTransfer,
    TicketType,
    TicketWaitlistEntry,
    TransferStatus,
    WaitlistStatus,
)


User = get_user_model()
WAITLIST_OFFER_MINUTES = 20
TRANSFER_EXPIRY_HOURS = 48


def _validate_event_sales(event: Event) -> None:
    if event.status != EventStatus.PUBLISHED:
        raise ValidationError("Les billets ne peuvent être commandés que pour un événement publié.")
    if not event.is_registration_open:
        raise ValidationError("Les inscriptions ne sont pas ouvertes pour cet événement.")


def _lock_event_ticket_types(event: Event, *, occurrence=None):
    queryset = (
        TicketType.objects.select_for_update(of=("self",))
        .filter(event=event)
        .select_related("event__activity", "offer__occurrence", "capacity_pool")
        .order_by("id")
    )
    if occurrence is not None:
        queryset = queryset.filter(offer__occurrence=occurrence)
    return list(queryset)


def _available_for_ticket_type(ticket_type: TicketType, ticket_types=None) -> int | None:
    return capacity_availability(ticket_type.capacity_pool).available


def _ticket_sales_window_open(ticket_type: TicketType, *, now=None) -> bool:
    now = now or timezone.now()
    event = ticket_type.event
    offer = ticket_type.offer
    occurrence = offer.occurrence
    from events.models import EventVisibility
    from organizations.models import SpaceLifecycle
    if event.visibility not in (EventVisibility.PUBLIC, EventVisibility.UNLISTED):
        return False
    if event.activity.space_id and event.activity.space.lifecycle != SpaceLifecycle.ACTIVE:
        return False
    if event.status != EventStatus.PUBLISHED or not event.is_registration_open:
        return False
    if occurrence is None or occurrence.activity_id != event.activity_id:
        return False
    if occurrence.status != "scheduled" or (occurrence.end_at and occurrence.end_at <= now):
        return False
    if not ticket_type.is_public or offer.status != OfferStatus.ACTIVE or not ticket_type.capacity_pool.is_active:
        return False
    if offer.available_from and now < offer.available_from:
        return False
    if offer.available_until and now >= offer.available_until:
        return False
    return True


def require_active_waitlist_order(*, order=None, commerce_order_id=None) -> None:
    queryset = TicketWaitlistEntry.objects.select_related(
        "offered_order__commerce_order", "ticket_type__event__activity__space",
        "ticket_type__offer__occurrence", "ticket_type__capacity_pool", "user",
    )
    if order is not None:
        entry = queryset.filter(offered_order_id=order.pk).first()
    elif commerce_order_id is not None:
        entry = queryset.filter(offered_order__commerce_order_id=commerce_order_id).first()
    else:
        return
    if entry is not None and not entry.is_offer_active:
        raise ValidationError("Cette offre de liste d’attente n’est plus disponible.")


def require_waitlist_manager_confirmation(order):
    if order.canonical_status != TicketOrderStatus.PENDING:
        return
    entry = TicketWaitlistEntry.objects.filter(offered_order=order).first()
    if entry is None:
        return
    require_active_waitlist_order(order=order)
    if order.canonical_total == 0:
        raise ValidationError("Une offre gratuite de liste d’attente doit être acceptée par son bénéficiaire.")


def mark_waitlist_order_converted(order):
    TicketWaitlistEntry.objects.filter(offered_order=order, status=WaitlistStatus.OFFERED).update(
        status=WaitlistStatus.CONVERTED, converted_at=timezone.now(), updated_at=timezone.now(),
    )


def waitlist_available(ticket_type: TicketType) -> bool:
    """Public sales-window/capacity fact, not an actor authorization."""
    return _ticket_sales_window_open(ticket_type) and _available_for_ticket_type(ticket_type) == 0


def can_join_waitlist(user, ticket_type: TicketType) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if not waitlist_available(ticket_type):
        return False
    from groups.community_services import profile_is_eligible_for_activity
    if not profile_is_eligible_for_activity(user, ticket_type.event.activity):
        return False
    return not TicketWaitlistEntry.objects.filter(
        ticket_type=ticket_type,
        user=user,
        status__in=[WaitlistStatus.WAITING, WaitlistStatus.OFFERED],
    ).exists()


def _bounded_offer_window(event, *, available_from=None, available_until=None):
    if event.registration_start_at and (
        available_from is None or available_from < event.registration_start_at
    ):
        available_from = event.registration_start_at
    if event.registration_end_at and (
        available_until is None or available_until > event.registration_end_at
    ):
        available_until = event.registration_end_at
    return available_from, available_until


def _resolve_ticket_occurrence(*, event, occurrence=None, ticket_type=None):
    if ticket_type is not None:
        current = ticket_type.offer.occurrence
        if current is None:
            raise ValidationError("Ce type de billet historique n’a pas de séance canonique.")
        if occurrence is not None and occurrence.pk != current.pk:
            raise ValidationError("Un type de billet existant ne peut pas changer de séance.")
        occurrence = current
    if occurrence is None:
        candidates = list(event.activity.occurrences.order_by("start_date", "start_time", "id")[:2])
        if len(candidates) != 1:
            raise ValidationError("Choisissez explicitement la date / séance de ce billet.")
        occurrence = candidates[0]
    if occurrence.activity_id != event.activity_id:
        raise ValidationError("La séance choisie n’appartient pas à cet événement.")
    return occurrence


@transaction.atomic
def configure_ticket_type(
    *,
    actor,
    event,
    occurrence=None,
    ticket_type=None,
    name,
    description="",
    price=Decimal("0.00"),
    currency="USD",
    quantity_total=None,
    sales_start_at=None,
    sales_end_at=None,
    min_per_order=1,
    max_per_order=10,
    is_active=True,
    is_public=True,
):
    """Configure Event ticket vocabulary for one concrete Occurrence."""
    if not user_can_manage_event(actor, event):
        raise PermissionDenied("Vous ne pouvez pas gérer les tarifs de cet événement.")
    occurrence = _resolve_ticket_occurrence(event=event, occurrence=occurrence, ticket_type=ticket_type)
    price = Decimal(str(price or "0.00"))
    currency = (currency or "USD").strip().upper()
    sales_start_at, sales_end_at = _bounded_offer_window(
        event,
        available_from=sales_start_at,
        available_until=sales_end_at,
    )
    if sales_start_at and sales_end_at and sales_end_at <= sales_start_at:
        raise ValidationError("La fin des ventes doit être postérieure au début.")

    from capacity.models import CapacityPool
    from commerce.models import Offer

    if ticket_type is None:
        ticket_type_id = uuid.uuid4()
        pool = CapacityPool.objects.create(
            activity=event.activity,
            occurrence=occurrence,
            label=name,
            total_quantity=quantity_total,
            is_active=is_active,
            source_key=f"ticket-type:{ticket_type_id}",
        )
        offer = Offer.objects.create(
            activity=event.activity,
            occurrence=occurrence,
            capacity_pool=pool,
            name=name,
            description=description,
            unit_price=price,
            currency=currency,
            payment_mode=PaymentMode.NONE if price == 0 else PaymentMode.UPFRONT,
            available_from=sales_start_at,
            available_until=sales_end_at,
            min_quantity=min_per_order,
            max_quantity=max_per_order,
            status=OfferStatus.ACTIVE if is_active else OfferStatus.INACTIVE,
            source_key=f"ticket-type:{ticket_type_id}",
        )
        ticket_type = TicketType(
            id=ticket_type_id,
            event=event,
            offer=offer,
            capacity_pool=pool,
            name=name,
            description=description,
            is_public=is_public,
        )
        ticket_type.save()
        return ticket_type

    ticket_type = (
        TicketType.objects.select_for_update(of=("self",))
        .select_related("offer__occurrence", "capacity_pool", "event__activity")
        .order_by()
        .get(pk=ticket_type.pk)
    )
    if ticket_type.event_id != event.pk:
        raise ValidationError("Un type de billet existant ne peut pas changer d’événement.")
    occurrence = _resolve_ticket_occurrence(event=event, occurrence=occurrence, ticket_type=ticket_type)

    availability = capacity_availability(ticket_type.capacity_pool)
    consumed = availability.held + availability.committed
    if quantity_total is not None and quantity_total < consumed:
        raise ValidationError("Le nouveau stock est inférieur à la capacité déjà retenue ou engagée.")
    pool = ticket_type.capacity_pool
    pool.label = name
    pool.total_quantity = quantity_total
    pool.is_active = is_active
    pool.save(update_fields=["label", "total_quantity", "is_active", "updated_at"])

    update_offer(
        offer=ticket_type.offer,
        occurrence=occurrence,
        capacity_pool=pool,
        name=name,
        description=description,
        unit_price=price,
        currency=currency,
        payment_mode=PaymentMode.NONE if price == 0 else PaymentMode.UPFRONT,
        available_from=sales_start_at,
        available_until=sales_end_at,
        min_quantity=min_per_order,
        max_quantity=max_per_order,
        status=OfferStatus.ACTIVE if is_active else OfferStatus.INACTIVE,
    )
    ticket_type.name = name
    ticket_type.description = description
    ticket_type.is_public = is_public
    ticket_type.save(update_fields=["name", "description", "is_public", "updated_at"])
    return ticket_type


def _issue_tickets_for_order(order: TicketOrder) -> list[Ticket]:
    existing = list(order.tickets.select_related("access").order_by("created_at", "id"))
    expected = sum(item.quantity for item in order.items.all())
    if existing:
        if len(existing) != expected:
            raise ValidationError("La projection Ticket de la commande est incomplète.")
        return existing

    tickets = []
    for item in order.items.select_related("ticket_type").all():
        for _ in range(item.quantity):
            tickets.append(
                Ticket(
                    event=order.event,
                    ticket_type=item.ticket_type,
                    order=order,
                    owner=order.buyer,
                    holder_name=order.customer_name,
                    holder_email=order.customer_email,
                )
            )
    Ticket.objects.bulk_create(tickets)
    return list(order.tickets.select_related("access").order_by("created_at", "id"))


def _project_commerce_order(order, commerce_order):
    mapping = {
        CommerceOrderStatus.PENDING: TicketOrderStatus.PENDING,
        CommerceOrderStatus.CONFIRMED: TicketOrderStatus.CONFIRMED,
        CommerceOrderStatus.CANCELLED: TicketOrderStatus.CANCELLED,
        CommerceOrderStatus.EXPIRED: TicketOrderStatus.EXPIRED,
        CommerceOrderStatus.REFUNDED: TicketOrderStatus.CANCELLED,
        CommerceOrderStatus.DRAFT: TicketOrderStatus.PENDING,
    }
    TicketOrder.objects.filter(pk=order.pk).update(
        status=mapping[commerce_order.status],
        total_amount=commerce_order.total,
        currency=commerce_order.currency,
        expires_at=commerce_order.expires_at,
        confirmed_at=commerce_order.confirmed_at,
        cancelled_at=commerce_order.cancelled_at,
        updated_at=timezone.now(),
    )
    return TicketOrder.objects.select_related("commerce_order", "journey", "event__activity").get(pk=order.pk)


@transaction.atomic
def create_order(
    *,
    buyer,
    event: Event,
    customer_name: str,
    customer_email: str,
    selections: list[tuple[TicketType, int]],
    hold_minutes: int = 20,
    promotion_code: str = "",
    auto_confirm_free: bool = True,
    hold_until=None,
) -> TicketOrder:
    """Canonical Event checkout for exactly one concrete Occurrence."""
    if not getattr(buyer, "is_authenticated", False):
        raise ValidationError("Le nouveau checkout Event exige une identité Makolo.")
    event = Event.objects.select_for_update(of=("self", "activity"), no_key=True).select_related("activity", "activity__space").get(pk=event.pk)
    _validate_event_sales(event)
    from groups.community_services import require_profile_activity_eligibility
    require_profile_activity_eligibility(buyer, event.activity)
    if not selections:
        raise ValidationError("Sélectionnez au moins un type de billet.")

    locked_types = _lock_event_ticket_types(event)
    types_by_id = {ticket_type.pk: ticket_type for ticket_type in locked_types}
    normalized = []
    occurrence_ids = set()
    for selected_type, raw_quantity in selections:
        ticket_type = types_by_id.get(selected_type.pk)
        if ticket_type is None:
            raise ValidationError("Un type de billet n’appartient pas à cet événement.")
        if ticket_type.offer.occurrence_id is None:
            raise ValidationError("Ce type de billet ne cible pas une séance canonique.")
        occurrence_ids.add(ticket_type.offer.occurrence_id)
        try:
            quantity = int(raw_quantity)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Quantité invalide.") from exc
        if quantity < ticket_type.min_per_order or quantity > ticket_type.max_per_order:
            raise ValidationError(
                f"{ticket_type.name}: quantité autorisée entre {ticket_type.min_per_order} et {ticket_type.max_per_order}."
            )
        if not _ticket_sales_window_open(ticket_type):
            raise ValidationError(f"{ticket_type.name} n’est pas disponible à la vente.")
        available = _available_for_ticket_type(ticket_type)
        if available is not None and quantity > available:
            raise ValidationError(f"Stock insuffisant pour {ticket_type.name}.")
        normalized.append((ticket_type, quantity))
    if len(occurrence_ids) != 1:
        raise ValidationError("Une commande Event doit cibler une seule date / séance.")
    occurrence = normalized[0][0].offer.occurrence

    now = timezone.now()
    expires_at = now + timedelta(minutes=hold_minutes)
    if hold_until is not None:
        expires_at = min(expires_at, hold_until)
    if expires_at <= now:
        raise ValidationError("La réservation a déjà expiré.")
    journey = create_journey(
        initiated_by=buyer,
        beneficiary=buyer,
        activity=event.activity,
        occurrence=occurrence,
        workflow=WorkflowKind.PURCHASE,
        status=JourneyStatus.DRAFT,
        expires_at=expires_at,
    )
    commerce_order = create_commerce_order(
        journey=journey,
        buyer=buyer,
        selections=[
            {"offer": ticket_type.offer, "quantity": quantity, "beneficiary": buyer}
            for ticket_type, quantity in normalized
        ],
        payee_space=event.activity.space,
        expires_at=expires_at,
        source_key=f"event-checkout:{journey.pk}",
        promotion_code=(promotion_code or "").strip() or None,
    )

    order = TicketOrder.objects.create(
        event=event,
        buyer=buyer,
        journey=journey,
        commerce_order=commerce_order,
        customer_name=customer_name.strip(),
        customer_email=customer_email.strip().lower(),
        status=TicketOrderStatus.PENDING,
        total_amount=commerce_order.total,
        currency=commerce_order.currency,
        expires_at=commerce_order.expires_at,
    )
    commerce_items_by_offer = {
        item.offer_id: item
        for item in commerce_order.items.select_related("offer").order_by("created_at", "id")
    }
    for ticket_type, quantity in normalized:
        commerce_item = commerce_items_by_offer[ticket_type.offer_id]
        TicketOrderItem.objects.create(
            order=order,
            ticket_type=ticket_type,
            commerce_item=commerce_item,
            quantity=quantity,
            unit_price=commerce_item.unit_price,
        )

    if commerce_order.total == Decimal("0.00") and auto_confirm_free:
        commerce_order = confirm_commerce_order(order=commerce_order, actor=buyer)
        order = _project_commerce_order(order, commerce_order)
        _issue_tickets_for_order(order)
        journey.refresh_from_db()
        if journey.status == JourneyStatus.CONFIRMED:
            fulfill_journey(journey=journey, actor=buyer, reason="event_ticket_issued")
        return TicketOrder.objects.get(pk=order.pk)
    return order


@transaction.atomic
def _confirm_locked_order(order: TicketOrder, locked_types=None) -> TicketOrder:
    order = (
        TicketOrder.objects.select_for_update(of=("self",))
        .select_related("commerce_order", "journey", "event")
        .get(pk=order.pk)
    )
    if order.status == TicketOrderStatus.CONFIRMED:
        return order
    if order.status != TicketOrderStatus.PENDING:
        raise ValidationError("Seule une commande en attente peut être confirmée.")
    if order.is_expired:
        raise ValidationError("Cette commande a expiré.")
    if not order.commerce_order_id:
        raise ValidationError("Cette commande Event n’a pas de CommerceOrder canonique.")

    commerce_order = confirm_commerce_order(
        order=order.commerce_order,
        payment_verified=order.commerce_order.total > 0,
    )
    order = _project_commerce_order(order, commerce_order)
    _issue_tickets_for_order(order)
    if order.journey_id:
        order.journey.refresh_from_db()
        if order.journey.status == JourneyStatus.CONFIRMED:
            fulfill_journey(journey=order.journey, reason="event_ticket_issued")

    TicketWaitlistEntry.objects.filter(
        offered_order=order,
        status=WaitlistStatus.OFFERED,
    ).update(
        status=WaitlistStatus.CONVERTED,
        converted_at=timezone.now(),
        updated_at=timezone.now(),
    )
    return TicketOrder.objects.get(pk=order.pk)


@transaction.atomic
def confirm_order(*, order: TicketOrder, actor) -> TicketOrder:
    order = (
        TicketOrder.objects.select_for_update(of=("self",))
        .select_related("event", "commerce_order", "journey")
        .get(pk=order.pk)
    )
    if not user_can_manage_event(actor, order.event):
        raise PermissionDenied("Vous ne pouvez pas confirmer cette commande.")
    require_waitlist_manager_confirmation(order)
    if not order.commerce_order_id:
        raise ValidationError("Cette commande n’a pas de CommerceOrder canonique.")
    commerce_order = confirm_commerce_order(order=order.commerce_order, actor=actor)
    order = _project_commerce_order(order, commerce_order)
    _issue_tickets_for_order(order)
    if order.journey_id:
        order.journey.refresh_from_db()
        if order.journey.status == JourneyStatus.CONFIRMED:
            fulfill_journey(journey=order.journey, actor=actor, reason="event_ticket_issued")
    mark_waitlist_order_converted(order)
    return TicketOrder.objects.get(pk=order.pk)


def _schedule_waitlist_promotion(ticket_type_ids):
    unique_ids = tuple(dict.fromkeys(ticket_type_ids))
    for ticket_type_id in unique_ids:
        transaction.on_commit(
            lambda ticket_type_id=ticket_type_id: promote_waitlist_for_ticket_type(ticket_type_id)
        )


@transaction.atomic
def cancel_order(*, order: TicketOrder, actor) -> TicketOrder:
    order = (
        TicketOrder.objects.select_for_update(of=("self",))
        .select_related("event", "event__activity", "buyer", "commerce_order", "journey")
        .get(pk=order.pk)
    )
    can_manage = user_can_manage_event(actor, order.event) or user_can_manage_event_finance(actor, order.event)
    is_buyer = getattr(actor, "is_authenticated", False) and order.buyer_id == actor.pk
    if not (can_manage or is_buyer):
        raise PermissionDenied("Vous ne pouvez pas annuler cette commande.")
    if order.status in {TicketOrderStatus.CANCELLED, TicketOrderStatus.EXPIRED}:
        return order
    if order.status == TicketOrderStatus.CONFIRMED and not can_manage:
        raise PermissionDenied("Une commande confirmée doit être annulée par l'équipe autorisée ou le support.")
    if order.tickets.filter(access__status=AccessStatus.USED).exists():
        raise ValidationError("Une commande contenant un billet déjà utilisé ne peut pas être annulée.")
    if not order.commerce_order_id:
        raise ValidationError("Cette commande n’a pas de CommerceOrder canonique.")

    affected_type_ids = list(order.items.values_list("ticket_type_id", flat=True))
    commerce_order = cancel_commerce_order(
        order=order.commerce_order,
        actor=actor,
        release_committed=can_manage,
    )
    for ticket in order.tickets.select_related("access"):
        if ticket.access_id and ticket.access.status not in {
            AccessStatus.CANCELLED,
            AccessStatus.REVOKED,
            AccessStatus.EXPIRED,
        }:
            cancel_access(access=ticket.access, actor=None)
    if order.journey_id:
        order.journey.refresh_from_db()
        if order.journey.status not in {
            JourneyStatus.FULFILLED,
            JourneyStatus.CANCELLED,
            JourneyStatus.EXPIRED,
            JourneyStatus.REJECTED,
        }:
            cancel_journey(journey=order.journey, actor=actor, reason="event_order_cancelled")
    order = _project_commerce_order(order, commerce_order)
    Ticket.objects.filter(order=order).update(status=TicketStatus.CANCELLED, cancelled_at=timezone.now())
    TicketWaitlistEntry.objects.filter(offered_order=order, status=WaitlistStatus.OFFERED).update(
        status=WaitlistStatus.CANCELLED, cancelled_at=timezone.now(), updated_at=timezone.now(),
    )
    _schedule_waitlist_promotion(affected_type_ids)
    return TicketOrder.objects.get(pk=order.pk)


@transaction.atomic
def expire_order(*, order: TicketOrder) -> TicketOrder:
    order = (
        TicketOrder.objects.select_for_update(of=("self",))
        .select_related("commerce_order", "event")
        .get(pk=order.pk)
    )
    if order.status != TicketOrderStatus.PENDING or not order.is_expired:
        return order
    if not order.commerce_order_id:
        raise ValidationError("Cette commande n’a pas de CommerceOrder canonique.")
    affected_type_ids = list(order.items.values_list("ticket_type_id", flat=True))
    commerce_order = expire_commerce_order(order=order.commerce_order, now=timezone.now())
    order = _project_commerce_order(order, commerce_order)
    TicketWaitlistEntry.objects.filter(
        offered_order=order,
        status=WaitlistStatus.OFFERED,
    ).update(status=WaitlistStatus.EXPIRED, updated_at=timezone.now())
    _schedule_waitlist_promotion(affected_type_ids)
    return TicketOrder.objects.get(pk=order.pk)


@transaction.atomic
def join_waitlist(*, user, ticket_type: TicketType, quantity: int = 1) -> TicketWaitlistEntry:
    if not getattr(user, "is_authenticated", False):
        raise PermissionDenied("Connectez-vous pour rejoindre la liste d’attente.")
    ticket_type = (
        TicketType.objects.select_for_update(of=("self",))
        .select_related("event__activity", "offer__occurrence", "capacity_pool")
        .get(pk=ticket_type.pk)
    )
    from groups.community_services import require_profile_activity_eligibility
    require_profile_activity_eligibility(user, ticket_type.event.activity)
    if not _ticket_sales_window_open(ticket_type):
        raise ValidationError("La liste d’attente n’est pas ouverte pour ce billet.")
    try:
        quantity = int(quantity)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Quantité invalide.") from exc
    if quantity < ticket_type.min_per_order or quantity > ticket_type.max_per_order:
        raise ValidationError(
            f"Quantité autorisée entre {ticket_type.min_per_order} et {ticket_type.max_per_order}."
        )
    available = _available_for_ticket_type(ticket_type)
    if available is None or available > 0:
        raise ValidationError("Des billets sont encore disponibles : réservez-les directement.")
    existing = TicketWaitlistEntry.objects.filter(
        ticket_type=ticket_type,
        user=user,
        status__in=[WaitlistStatus.WAITING, WaitlistStatus.OFFERED],
    ).first()
    if existing:
        return existing
    entry = TicketWaitlistEntry(ticket_type=ticket_type, user=user, requested_quantity=quantity)
    entry.full_clean()
    try:
        entry.save()
    except IntegrityError:
        return TicketWaitlistEntry.objects.get(
            ticket_type=ticket_type,
            user=user,
            status__in=[WaitlistStatus.WAITING, WaitlistStatus.OFFERED],
        )
    return entry


def _waitlist_offer_expiry(ticket_type: TicketType, *, now, hold_minutes: int):
    candidates = [now + timedelta(minutes=hold_minutes)]
    occurrence = ticket_type.offer.occurrence
    if occurrence and occurrence.end_at:
        candidates.append(occurrence.end_at)
    if ticket_type.event.registration_end_at:
        candidates.append(ticket_type.event.registration_end_at)
    if ticket_type.offer.available_until:
        candidates.append(ticket_type.offer.available_until)
    return min(candidates)


def _notify_waitlist_offer_on_commit(entry_id):
    from notifications.services import notify_waitlist_offer
    transaction.on_commit(lambda: notify_waitlist_offer(entry_id))


@transaction.atomic
def promote_waitlist_for_ticket_type(ticket_type_id, *, now=None, hold_minutes: int = WAITLIST_OFFER_MINUTES) -> int:
    now = now or timezone.now()
    ticket_type = (
        TicketType.objects.select_for_update(of=("self",))
        .select_related("event__activity", "offer__occurrence", "capacity_pool")
        .filter(pk=ticket_type_id)
        .first()
    )
    if not ticket_type or not _ticket_sales_window_open(ticket_type, now=now):
        return 0
    available = _available_for_ticket_type(ticket_type)
    if available is None or available <= 0:
        return 0
    entries = list(
        TicketWaitlistEntry.objects.select_for_update(of=("self",))
        .select_related("user")
        .filter(ticket_type=ticket_type, status=WaitlistStatus.WAITING)
        .order_by("created_at", "id")
    )
    promoted = 0
    from groups.community_services import profile_is_eligible_for_activity
    for entry in entries:
        if not profile_is_eligible_for_activity(entry.user, ticket_type.event.activity):
            continue
        if entry.requested_quantity > available:
            break
        expires_at = _waitlist_offer_expiry(ticket_type, now=now, hold_minutes=hold_minutes)
        if expires_at <= now:
            break
        order = create_order(
            buyer=entry.user,
            event=ticket_type.event,
            customer_name=entry.user.full_name or entry.user.username,
            customer_email=(entry.user.email or "").strip().lower(),
            selections=[(ticket_type, entry.requested_quantity)],
            hold_minutes=hold_minutes,
            hold_until=expires_at,
            auto_confirm_free=False,
        )
        entry.status = WaitlistStatus.OFFERED
        entry.offered_order = order
        entry.offered_at = now
        entry.offer_expires_at = order.expires_at
        entry.save(update_fields=["status", "offered_order", "offered_at", "offer_expires_at", "updated_at"])
        _notify_waitlist_offer_on_commit(entry.pk)
        promoted += 1
        available -= entry.requested_quantity
        if available <= 0:
            break
    return promoted


def promote_open_waitlists(*, now=None) -> int:
    now = now or timezone.now()
    ticket_type_ids = list(
        TicketWaitlistEntry.objects.filter(
            status=WaitlistStatus.WAITING,
            ticket_type__event__activity__status=EventStatus.PUBLISHED,
        ).values_list("ticket_type_id", flat=True).distinct()
    )
    return sum(promote_waitlist_for_ticket_type(ticket_type_id, now=now) for ticket_type_id in ticket_type_ids)


def accept_waitlist_offer(*, entry: TicketWaitlistEntry, user) -> TicketOrder:
    # Expiring an overdue offer is a real owner transition. Raising within
    # the atomic block would undo the release of the reservation.
    order, expired = _accept_waitlist_offer(entry=entry, user=user)
    if expired:
        raise ValidationError("Cette offre a expiré.")
    return order


@transaction.atomic
def _accept_waitlist_offer(*, entry: TicketWaitlistEntry, user):
    order, entry = _lock_waitlist_decision(entry=entry, user=user)
    if entry.status != WaitlistStatus.OFFERED or order is None:
        raise ValidationError("Cette offre n’est plus disponible.")
    if order.buyer_id != user.pk or order.event_id != entry.ticket_type.event_id:
        raise PermissionDenied("Cette réservation ne correspond pas à votre offre.")
    if order.canonical_status not in {TicketOrderStatus.PENDING, TicketOrderStatus.EXPIRED}:
        raise ValidationError("Cette offre n’est plus disponible.")
    if order.is_expired or (entry.offer_expires_at and timezone.now() >= entry.offer_expires_at):
        if order.is_expired:
            expire_order(order=order)
        elif order.canonical_status == TicketOrderStatus.PENDING:
            # Legacy offer deadlines can precede the underlying reservation.
            cancel_order(order=order, actor=user)
        TicketWaitlistEntry.objects.filter(pk=entry.pk).update(
            status=WaitlistStatus.EXPIRED, updated_at=timezone.now(),
        )
        return order, True
    if not entry.is_offer_active or order.canonical_status != TicketOrderStatus.PENDING:
        raise ValidationError("Cette offre n’est plus disponible.")
    if order.canonical_total > 0:
        return order, False
    commerce_order = confirm_commerce_order(order=order.commerce_order, actor=user)
    order = _project_commerce_order(order, commerce_order)
    _issue_tickets_for_order(order)
    if order.journey_id:
        order.journey.refresh_from_db()
        if order.journey.status == JourneyStatus.CONFIRMED:
            fulfill_journey(journey=order.journey, actor=user, reason="waitlist_ticket_issued")
    entry.status = WaitlistStatus.CONVERTED
    entry.converted_at = timezone.now()
    entry.save(update_fields=["status", "converted_at", "updated_at"])
    return TicketOrder.objects.get(pk=order.pk), False


def _lock_waitlist_decision(*, entry, user):
    # Cancel/expire lock the order before changing the linked Waitlist entry.
    # Decisions must follow the same order to avoid an order↔entry inversion.
    snapshot = TicketWaitlistEntry.objects.values("user_id", "offered_order_id").get(pk=entry.pk)
    if snapshot["user_id"] != getattr(user, "pk", None):
        raise PermissionDenied("Cette offre de liste d’attente ne vous appartient pas.")
    order = None
    if snapshot["offered_order_id"]:
        order = TicketOrder.objects.select_for_update(of=("self",)).select_related(
            "commerce_order",
        ).get(pk=snapshot["offered_order_id"])
    entry = TicketWaitlistEntry.objects.select_for_update(of=("self",)).select_related(
        "ticket_type", "user",
    ).get(pk=entry.pk)
    if entry.user_id != user.pk:
        raise PermissionDenied("Cette offre de liste d’attente ne vous appartient pas.")
    if entry.offered_order_id != snapshot["offered_order_id"]:
        raise ValidationError("Cette liste d’attente a changé. Vérifiez sa situation.")
    if order is not None:
        entry.offered_order = order
    return order, entry


@transaction.atomic
def leave_waitlist(*, entry: TicketWaitlistEntry, user) -> TicketWaitlistEntry:
    order, entry = _lock_waitlist_decision(entry=entry, user=user)
    if entry.status not in {WaitlistStatus.WAITING, WaitlistStatus.OFFERED}:
        return entry
    if entry.status == WaitlistStatus.OFFERED and order is not None:
        if order.buyer_id != user.pk or order.event_id != entry.ticket_type.event_id:
            raise PermissionDenied("Cette réservation ne correspond pas à votre offre.")
        if order.canonical_status == TicketOrderStatus.PENDING:
            cancel_order(order=order, actor=user)
    entry.status = WaitlistStatus.CANCELLED
    entry.cancelled_at = timezone.now()
    entry.save(update_fields=["status", "cancelled_at", "updated_at"])
    return entry


def _notify_transfer_created_on_commit(transfer_id):
    from notifications.services import notify_ticket_transfer_created
    transaction.on_commit(lambda: notify_ticket_transfer_created(transfer_id))


def _notify_transfer_accepted_on_commit(transfer_id):
    from notifications.services import notify_ticket_transfer_accepted
    transaction.on_commit(lambda: notify_ticket_transfer_accepted(transfer_id))


@transaction.atomic
def create_ticket_transfer(*, ticket: Ticket, sender, recipient_email: str, expiry_hours: int = TRANSFER_EXPIRY_HOURS) -> TicketTransfer:
    ticket = (
        Ticket.objects.select_for_update(of=("self",))
        .select_related("event", "owner", "ticket_type__offer__occurrence", "access")
        .get(pk=ticket.pk)
    )
    if ticket.owner_id != getattr(sender, "pk", None):
        raise PermissionDenied("Seul le propriétaire actuel peut transférer ce billet.")
    if not ticket.access_id or ticket.access.status != AccessStatus.VALID or not ticket.is_valid:
        raise ValidationError("Seul un billet canonique valide et non utilisé peut être transféré.")
    recipient_email = (recipient_email or "").strip().lower()
    if not recipient_email:
        raise ValidationError("L’adresse e-mail du destinataire est obligatoire.")
    recipient = User.objects.filter(email__iexact=recipient_email, is_active=True).first()
    if not recipient:
        raise ValidationError("Le destinataire doit déjà disposer d’un compte Makolo actif avec cette adresse e-mail.")
    if recipient.pk == sender.pk:
        raise ValidationError("Vous ne pouvez pas transférer un billet à vous-même.")
    if TicketTransfer.objects.filter(ticket=ticket, status=TransferStatus.PENDING).exists():
        raise ValidationError("Un transfert est déjà en attente pour ce billet.")
    now = timezone.now()
    occurrence = ticket.ticket_type.offer.occurrence
    event_deadline = occurrence.end_at if occurrence and occurrence.end_at else ticket.event.end_at
    if event_deadline is None:
        raise ValidationError("L’horaire de cette séance doit être confirmé avant un transfert.")
    expires_at = min(now + timedelta(hours=expiry_hours), event_deadline)
    if expires_at <= now:
        raise ValidationError("L’événement est trop proche ou déjà terminé pour ce transfert.")
    transfer = TicketTransfer(
        ticket=ticket,
        sender=sender,
        recipient=recipient,
        recipient_email=recipient.email.strip().lower(),
        expires_at=expires_at,
    )
    transfer.full_clean()
    try:
        transfer.save()
    except IntegrityError as exc:
        raise ValidationError("Un transfert est déjà en attente pour ce billet.") from exc
    _notify_transfer_created_on_commit(transfer.pk)
    return transfer


@transaction.atomic
def accept_ticket_transfer(*, transfer: TicketTransfer, recipient) -> TicketTransfer:
    transfer = (
        TicketTransfer.objects.select_for_update(of=("self",))
        .select_related("ticket__event", "ticket__owner", "ticket__access", "sender", "recipient")
        .get(pk=transfer.pk)
    )
    if transfer.recipient_id != getattr(recipient, "pk", None):
        raise PermissionDenied("Ce transfert ne vous est pas destiné.")
    if transfer.status != TransferStatus.PENDING:
        raise ValidationError("Ce transfert n’est plus en attente.")
    now = timezone.now()
    if now >= transfer.expires_at:
        transfer.status = TransferStatus.EXPIRED
        transfer.expired_at = now
        transfer.save(update_fields=["status", "expired_at", "updated_at"])
        raise ValidationError("Ce transfert a expiré.")
    ticket = Ticket.objects.select_for_update(of=("self",)).select_related("access", "owner").get(pk=transfer.ticket_id)
    if ticket.owner_id != transfer.sender_id:
        raise ValidationError("Le propriétaire du billet a changé depuis la création du transfert.")
    if not ticket.access_id or ticket.access.status != AccessStatus.VALID or not ticket.is_valid:
        raise ValidationError("Le billet n’est plus transférable.")

    transfer_access_beneficiary(
        access=ticket.access,
        beneficiary=recipient,
        actor=None,
        source="ticket_transfer",
    )
    Ticket.objects.filter(pk=ticket.pk).update(
        owner=recipient,
        holder_name=recipient.full_name or recipient.username,
        holder_email=(recipient.email or transfer.recipient_email).strip().lower(),
        updated_at=now,
    )
    transfer.status = TransferStatus.ACCEPTED
    transfer.accepted_at = now
    transfer.save(update_fields=["status", "accepted_at", "updated_at"])
    _notify_transfer_accepted_on_commit(transfer.pk)
    return transfer


@transaction.atomic
def decline_ticket_transfer(*, transfer: TicketTransfer, recipient) -> TicketTransfer:
    transfer = TicketTransfer.objects.select_for_update().get(pk=transfer.pk)
    if transfer.recipient_id != getattr(recipient, "pk", None):
        raise PermissionDenied("Ce transfert ne vous est pas destiné.")
    if transfer.status != TransferStatus.PENDING:
        return transfer
    transfer.status = TransferStatus.DECLINED
    transfer.declined_at = timezone.now()
    transfer.save(update_fields=["status", "declined_at", "updated_at"])
    return transfer


@transaction.atomic
def cancel_ticket_transfer(*, transfer: TicketTransfer, sender) -> TicketTransfer:
    transfer = TicketTransfer.objects.select_for_update().get(pk=transfer.pk)
    if transfer.sender_id != getattr(sender, "pk", None):
        raise PermissionDenied("Seul l’expéditeur peut annuler ce transfert.")
    if transfer.status != TransferStatus.PENDING:
        return transfer
    transfer.status = TransferStatus.CANCELLED
    transfer.cancelled_at = timezone.now()
    transfer.save(update_fields=["status", "cancelled_at", "updated_at"])
    return transfer


def expire_due_ticket_transfers(*, now=None) -> int:
    now = now or timezone.now()
    transfer_ids = list(
        TicketTransfer.objects.filter(status=TransferStatus.PENDING, expires_at__lte=now).values_list("pk", flat=True)
    )
    count = 0
    for transfer_id in transfer_ids:
        with transaction.atomic():
            transfer = TicketTransfer.objects.select_for_update().get(pk=transfer_id)
            if transfer.status != TransferStatus.PENDING or transfer.expires_at > now:
                continue
            transfer.status = TransferStatus.EXPIRED
            transfer.expired_at = now
            transfer.save(update_fields=["status", "expired_at", "updated_at"])
            count += 1
    return count


def _validate_canonical_ticket_qr(token: str) -> Ticket | None:
    try:
        credential = resolve_access_credential(token)
    except ValidationError:
        return None
    access = credential.access
    now = timezone.now()
    if credential.status != CredentialStatus.ACTIVE:
        raise ValidationError("Ce QR code n’est plus actif.")
    if access.status != AccessStatus.VALID:
        raise ValidationError("Ce billet n’est pas valide.")
    if access.valid_from and now < access.valid_from:
        raise ValidationError("Ce billet n’est pas encore valide.")
    if access.valid_until and now >= access.valid_until:
        raise ValidationError("Ce billet a expiré.")
    ticket = Ticket.objects.select_related("event", "ticket_type", "order", "access").filter(access=access).first()
    if ticket is None:
        raise ValidationError("Billet introuvable.")
    if not ticket.is_valid:
        raise ValidationError("Ce billet n’est pas valide.")
    return ticket


def validate_qr_token(token: str) -> Ticket:
    canonical = _validate_canonical_ticket_qr(token)
    if canonical is not None:
        return canonical
    try:
        raw_code = Signer(salt=QR_SIGNING_SALT).unsign(token)
    except BadSignature as exc:
        raise ValidationError("QR code invalide.") from exc
    try:
        ticket = Ticket.objects.select_related("event", "ticket_type", "order", "access").get(code=raw_code)
    except (Ticket.DoesNotExist, ValueError) as exc:
        raise ValidationError("Billet introuvable.") from exc
    if ticket.access_id:
        raise ValidationError("Un billet canonique doit être présenté avec son credential Access.")
    if not ticket.is_valid:
        raise ValidationError("Ce billet n’est pas valide.")
    return ticket
