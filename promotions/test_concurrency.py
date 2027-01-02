import threading
import time
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, transaction
from django.test import Client, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity, Occurrence
from authorization.constants import PermissionCode
from authorization.models import AuthorityScope, Permission, Role, RolePermission
from authorization.services import grant_space_role
from commerce.models import Offer, OfferStatus, PaymentMode
from commerce.services import create_order
from crm.canonical_models import Audience, AudienceMember
from journeys.models import WorkflowKind
from journeys.services import create_journey
from organizations.models import Organization

from .canonical_models import CommercePromotionRedemption, PromotionOffer, PromotionTargeting
from .canonical_services import quote_commerce_promotion
from .models import DiscountType, Promotion, PromotionCode


User = get_user_model()


class CommercePromotionConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        if connection.vendor != "postgresql":
            self.skipTest("Ce test vérifie les verrous de lignes PostgreSQL réels.")
        self.owner = User.objects.create_user(username="promo-lock-owner", email="lock-owner@promo.test")
        self.first = User.objects.create_user(username="promo-lock-first", email="lock-first@promo.test")
        self.second = User.objects.create_user(username="promo-lock-second", email="lock-second@promo.test")
        self.space = Organization.objects.create(name="Promo Lock Space", created_by=self.owner)
        self.activity = Activity.objects.create(space=self.space, created_by=self.owner, title="Quota Activity")
        self.occurrence = Occurrence.objects.create(
            activity=self.activity,
            start_at=timezone.now() + timedelta(days=1),
            end_at=timezone.now() + timedelta(days=1, hours=2),
        )
        self.offer = Offer.objects.create(
            activity=self.activity,
            occurrence=self.occurrence,
            name="Quota Offer",
            unit_price=Decimal("50.00"),
            currency="USD",
            payment_mode=PaymentMode.ON_SITE,
            status=OfferStatus.ACTIVE,
        )
        self.promotion = Promotion.objects.create(
            organization=self.space,
            name="Usage unique",
            discount_type=DiscountType.PERCENT,
            discount_value=Decimal("10.00"),
            currency="USD",
            max_redemptions=1,
            max_redemptions_per_customer=10,
            created_by=self.owner,
        )
        PromotionTargeting.objects.create(promotion=self.promotion, activity=self.activity)
        PromotionOffer.objects.create(promotion=self.promotion, offer=self.offer)
        self.code = PromotionCode.objects.create(
            promotion=self.promotion,
            code="UNIQUE1",
            created_by=self.owner,
        )
        self.journeys = [
            create_journey(
                initiated_by=profile,
                beneficiary=profile,
                activity=self.activity,
                occurrence=self.occurrence,
                workflow=WorkflowKind.PURCHASE,
            )
            for profile in (self.first, self.second)
        ]

    def test_quota_one_allows_only_one_concurrent_commerce_order(self):
        barrier = threading.Barrier(2)
        results = []
        results_lock = threading.Lock()

        def attempt(journey_id, profile_id):
            close_old_connections()
            try:
                journey = type(self.journeys[0]).objects.get(pk=journey_id)
                profile = User.objects.get(pk=profile_id)
                offer = Offer.objects.get(pk=self.offer.pk)
                space = Organization.objects.get(pk=self.space.pk)
                barrier.wait()
                order = create_order(
                    journey=journey,
                    buyer=profile,
                    selections=[(offer, 1)],
                    payee_space=space,
                    promotion_code="UNIQUE1",
                )
                outcome = ("success", str(order.pk))
            except ValidationError as exc:
                outcome = ("quota", " ".join(exc.messages))
            finally:
                connection.close()
            with results_lock:
                results.append(outcome)

        threads = [
            threading.Thread(target=attempt, args=(journey.pk, profile.pk))
            for journey, profile in zip(self.journeys, (self.first, self.second))
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)

        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual([kind for kind, _value in results].count("success"), 1)
        self.assertEqual([kind for kind, _value in results].count("quota"), 1)
        self.assertEqual(CommercePromotionRedemption.objects.count(), 1)


class PromotionAudienceConcurrencyTests(TransactionTestCase):
    """P44: qualify the legacy omission against an overlapping owner edit."""

    def setUp(self):
        if connection.vendor != "postgresql":
            self.skipTest("Ce test vérifie un blocage de ligne PostgreSQL réel.")
        self.owner = User.objects.create_user(username="promo-race-owner", email="owner@race.test")
        self.first = User.objects.create_user(username="promo-race-first", email="first@race.test")
        self.second = User.objects.create_user(username="promo-race-second", email="second@race.test")
        self.outsider = User.objects.create_user(username="promo-race-third", email="third@race.test")
        self.space = Organization.objects.create(name="Audience Race Space", created_by=self.owner)
        # Explicit owner-scoped authority. This fixture also survives the
        # TransactionTestCase flush of earlier concurrency tests, without
        # depending on a flushed system-role seed or a superuser bypass.
        role = Role.objects.create(
            organization=self.space, code="promo-race-editor", name="Promotion editor",
            scope_type=AuthorityScope.SPACE, is_system=False,
        )
        for code in (PermissionCode.PROMOTIONS_VIEW, PermissionCode.PROMOTIONS_MANAGE):
            permission, _ = Permission.objects.get_or_create(
                code=code, defaults={"name": code, "domain": "promotions", "scope_type": AuthorityScope.SPACE},
            )
            RolePermission.objects.create(role=role, permission=permission)
        grant_space_role(profile=self.owner, space=self.space, role=role, granted_by=self.owner)
        self.activity = Activity.objects.create(space=self.space, created_by=self.owner, title="Audience activity")
        self.offer = Offer.objects.create(
            activity=self.activity, name="Audience Offer", unit_price=Decimal("100.00"),
            currency="USD", payment_mode=PaymentMode.ON_SITE, status=OfferStatus.ACTIVE,
        )
        self.audience_a = Audience.objects.create(organization=self.space, name="Audience A", created_by=self.owner)
        self.audience_b = Audience.objects.create(organization=self.space, name="Audience B", created_by=self.owner)
        AudienceMember.objects.create(audience=self.audience_a, profile=self.first)
        AudienceMember.objects.create(audience=self.audience_b, profile=self.second)
        self.promotion = Promotion.objects.create(
            organization=self.space, name="Restricted promotion", discount_type=DiscountType.PERCENT,
            discount_value=Decimal("15.00"), currency="USD", created_by=self.owner,
        )
        PromotionTargeting.objects.create(promotion=self.promotion, activity=self.activity, audience=self.audience_a)
        self.code = PromotionCode.objects.create(promotion=self.promotion, code="AUDIENCE-RACE", created_by=self.owner)
        self.client.force_login(self.owner)
        self.edit = reverse("promotions:edit", args=[self.promotion.pk])
        self.fields = {
            "name": self.promotion.name, "description": "",
            "event": "", "activity": str(self.activity.pk), "discount_type": "percent",
            "discount_value": "15.00", "max_discount_amount": "", "min_order_amount": "0.00",
            "currency": "USD", "eligible_ticket_types": [], "starts_at": "", "ends_at": "",
            "max_redemptions": "", "max_redemptions_per_customer": "1", "is_active": "on",
        }

    def _quote(self, buyer):
        return quote_commerce_promotion(
            code_value=self.code.code, buyer=buyer, customer_email=buyer.email,
            selections=[(self.offer, 1)], subtotal_amount=Decimal("100.00"),
            currency="USD", payee_space=self.space,
        )

    def _legacy_post(self, pid_queue, waiting_for_lock):
        close_old_connections()
        try:
            client = Client()
            client.force_login(User.objects.get(pk=self.owner.pk))
            with connection.cursor() as cursor:
                cursor.execute("SET lock_timeout = '15s'")
                cursor.execute("SELECT pg_backend_pid()")
                pid_queue.put(cursor.fetchone()[0])

            def observe_lock(execute, sql, params, many, context):
                # Observe the exact query issued by PromotionEditView without
                # replacing the service, view, transaction or database lock.
                if "promotions_promotion" in sql and "FOR UPDATE" in sql:
                    waiting_for_lock.set()
                return execute(sql, params, many, context)

            with connection.execute_wrapper(observe_lock):
                return client.post(self.edit, {**self.fields, "description": "Legacy edit"}).status_code
        finally:
            connection.close()

    def test_legacy_omission_preserves_latest_restricted_audience_after_concurrent_owner_edit(self):
        self.assertEqual(self._quote(self.first)["discount_amount"], Decimal("15.00"))
        for buyer in (self.second, self.outsider):
            with self.assertRaisesMessage(ValidationError, "réservé à une Audience"):
                self._quote(buyer)

        pid_queue = Queue(maxsize=1)
        waiting_for_lock = threading.Event()
        with ThreadPoolExecutor(max_workers=1) as executor:
            with transaction.atomic():
                # Hold the same owner row lock used by the actual edit view.
                Promotion.objects.select_for_update().get(pk=self.promotion.pk)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid()")
                    owner_pid = cursor.fetchone()[0]
                legacy = executor.submit(self._legacy_post, pid_queue, waiting_for_lock)
                legacy_pid = pid_queue.get(timeout=10)
                self.assertTrue(waiting_for_lock.wait(timeout=10), "Legacy form never reached the owner lock")
                # Verify real PostgreSQL blocking, not merely a thread barrier.
                deadline = time.monotonic() + 5
                blockers = []
                with connection.cursor() as cursor:
                    while time.monotonic() < deadline:
                        cursor.execute("SELECT pg_blocking_pids(%s)", [legacy_pid])
                        blockers = cursor.fetchone()[0]
                        if owner_pid in blockers:
                            break
                        time.sleep(0.01)
                self.assertIn(owner_pid, blockers, "The legacy request did not wait on the owner row")
                self.assertFalse(legacy.done())

                # A concurrent, explicitly authorised edit chooses B. The
                # waiting legacy form was built while the stored choice was A.
                self.assertEqual(
                    self.client.post(self.edit, {
                        **self.fields, "description": "Owner chooses B", "audience": str(self.audience_b.pk),
                    }).status_code,
                    302,
                )
                self.assertEqual(
                    PromotionTargeting.objects.get(promotion=self.promotion).audience_id,
                    self.audience_b.pk,
                )
            self.assertEqual(legacy.result(timeout=20), 302)

        self.promotion.refresh_from_db()
        target = PromotionTargeting.objects.get(promotion=self.promotion)
        self.assertEqual(self.promotion.description, "Legacy edit")
        self.assertEqual(target.audience_id, self.audience_b.pk)
        self.assertEqual(target.activity_id, self.activity.pk)
        for buyer in (self.first, self.outsider):
            with self.assertRaisesMessage(ValidationError, "réservé à une Audience"):
                self._quote(buyer)
        self.assertEqual(self._quote(self.second)["discount_amount"], Decimal("15.00"))
        self.assertEqual(CommercePromotionRedemption.objects.filter(promotion=self.promotion).count(), 0)
