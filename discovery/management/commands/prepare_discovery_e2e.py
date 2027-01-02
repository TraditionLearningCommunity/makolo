from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from accounts.models import User
from activities.models import (
    Activity,
    ActivityStatus,
    ActivityVisibility,
    Occurrence,
    OccurrencePlace,
    OccurrencePlaceRole,
    OccurrenceStatus,
)
from capacity.models import CapacityPool
from commerce.models import Offer, OfferStatus, PaymentMode
from events.models import Event, EventCategory
from geography.models import Place
from organizations.models import Organization
from transport.models import TransportService
from transport.services import (
    configure_transport_fare,
    create_transport_departure,
    publish_transport_departure,
)


TZ = ZoneInfo("Africa/Lubumbashi")
# Keep the visual fixture before the existing fixed Transport dates.
VISUAL_DISCOVERY_DAY = date(2031, 6, 14)


def discovery_fixture_days(*, today, visual_fixture=False):
    if visual_fixture:
        if today >= VISUAL_DISCOVERY_DAY:
            raise CommandError("La date de recette visuelle fixe doit être renouvelée explicitement.")
        return (VISUAL_DISCOVERY_DAY,)
    tomorrow = today + timedelta(days=1)
    return (tomorrow, tomorrow + timedelta(days=1))


class Command(BaseCommand):
    help = "Prepare clock-relative, multi-vertical Discovery fixtures for Playwright."

    def add_arguments(self, parser):
        parser.add_argument("--visual-fixture", action="store_true", help="Use the fixed visual-only Discovery cohort")

    def handle(self, *args, **options):
        if not getattr(settings, "IS_E2E", False):
            raise CommandError("prepare_discovery_e2e est réservé à DJANGO_ENV=e2e.")

        # Ordinary E2E keeps both potential "tomorrow" dates, including
        # midnight rollover. Only the separate visual cohort is fixed.
        fixture_days = discovery_fixture_days(
            today=timezone.localdate(timezone=TZ), visual_fixture=options["visual_fixture"],
        )

        owner = User.objects.get(username="e2e-owner")
        event_space = Organization.objects.get(name="Makolo E2E Events")
        event_place = Place.objects.get(name="Centre Makolo E2E")
        event_place.latitude = Decimal("-11.664700")
        event_place.longitude = Decimal("27.479400")
        event_place.timezone = "Africa/Lubumbashi"
        event_place.save(update_fields=["latitude", "longitude", "timezone", "updated_at"])

        category = EventCategory.objects.get(name="Culture E2E")
        activity = Activity.objects.create(
            space=event_space,
            created_by=owner,
            title="Discovery Event E2E",
            short_description="Événement public créé relativement à l’horloge E2E.",
            status=ActivityStatus.PUBLISHED,
            visibility=ActivityVisibility.PUBLIC,
        )
        for day in fixture_days:
            event_start = datetime.combine(day, time(17, 30), tzinfo=TZ)
            event_end = event_start + timedelta(hours=3)
            occurrence = Occurrence.objects.create(
                activity=activity,
                label="Soirée Discovery E2E",
                start_at=event_start,
                end_at=event_end,
                timezone="Africa/Lubumbashi",
                status=OccurrenceStatus.SCHEDULED,
            )
            OccurrencePlace.objects.create(
                occurrence=occurrence,
                place=event_place,
                role=OccurrencePlaceRole.PRIMARY,
            )
            pool = CapacityPool.objects.create(
                activity=activity,
                occurrence=occurrence,
                label="Entrées Discovery E2E",
                total_quantity=40,
            )
            Offer.objects.create(
                activity=activity,
                occurrence=occurrence,
                capacity_pool=pool,
                name="Inscription Discovery E2E",
                unit_price=Decimal("0.00"),
                currency="USD",
                payment_mode=PaymentMode.NONE,
                status=OfferStatus.ACTIVE,
            )
        Event.objects.create(activity=activity, category=category, published_at=timezone.now())

        origin = Place.objects.get(name="Agence Mulykap Lubumbashi E2E")
        destination = Place.objects.get(name="Agence Mulykap Kolwezi E2E")
        origin.latitude = Decimal("-11.660800")
        origin.longitude = Decimal("27.479900")
        origin.timezone = "Africa/Lubumbashi"
        origin.save(update_fields=["latitude", "longitude", "timezone", "updated_at"])
        destination.latitude = Decimal("-10.716700")
        destination.longitude = Decimal("25.466700")
        destination.timezone = "Africa/Lubumbashi"
        destination.save(update_fields=["latitude", "longitude", "timezone", "updated_at"])

        service = TransportService.objects.get(activity__title="Lubumbashi → Kolwezi E2E")
        for index, day in enumerate(fixture_days):
            departure_start = datetime.combine(day, time(8, 0), tzinfo=TZ)
            departure = create_transport_departure(
                service=service,
                start_at=departure_start,
                end_at=departure_start + timedelta(hours=4),
                timezone_name="Africa/Lubumbashi",
                capacity=24,
                operational_reference=("E2E-DISCOVERY-TOMORROW" if index == 0 else "E2E-DISCOVERY-ROLLOVER"),
            )
            configure_transport_fare(
                departure=departure,
                name="Tarif Discovery E2E",
                unit_price=Decimal("18.00"),
                payment_mode=PaymentMode.UPFRONT,
            )
            publish_transport_departure(departure=departure)

        for title, visibility in (
            ("Discovery Unlisted E2E", ActivityVisibility.UNLISTED),
            ("Discovery Private E2E", ActivityVisibility.PRIVATE),
        ):
            hidden = Activity.objects.create(
                space=event_space,
                created_by=owner,
                title=title,
                status=ActivityStatus.PUBLISHED,
                visibility=visibility,
            )
            for day in fixture_days:
                event_start = datetime.combine(day, time(17, 30), tzinfo=TZ)
                event_end = event_start + timedelta(hours=3)
                hidden_occurrence = Occurrence.objects.create(
                    activity=hidden,
                    start_at=event_start,
                    end_at=event_end,
                    timezone="Africa/Lubumbashi",
                    status=OccurrenceStatus.SCHEDULED,
                )
                OccurrencePlace.objects.create(
                    occurrence=hidden_occurrence,
                    place=event_place,
                    role=OccurrencePlaceRole.PRIMARY,
                )

        self.stdout.write(self.style.SUCCESS("Discovery E2E fixtures ready."))
