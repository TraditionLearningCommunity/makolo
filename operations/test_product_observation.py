from datetime import timedelta
from uuid import uuid4
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from core.demo_markers import DEMO_SEED
from events.models import Event
from payments.models import Payment, PaymentStatus, PaymentObligation
from scanner.models import ScanLog, ScanResult
from operations.product_overview import build_product_operations_overview


class ProductObservationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="quality-operator")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.holder = User.objects.create_user(username="quality-private-holder")
        self.event = Event.objects.create(organizer=self.holder, title="Private synthetic event",
                                         start_at=timezone.now(), end_at=timezone.now()+timedelta(hours=2))
        self.url = reverse("platform_web:operations")
        self.client.force_login(self.operator)

    def payment(self, status, *, old=False, demo=False):
        obligation = PaymentObligation.objects.create(reason="other", label="Private fixture", amount=Decimal("42.00"), processing_mode="makolo_provider", payer_profile=self.holder, payee_platform=True)
        payment = Payment.objects.create(obligation=obligation, status=status, amount=Decimal("42.00"),
                                         payer_email="private-test@example.test",
                                         provider_reference="private-provider-" + uuid4().hex,
                                         initiated_by=self.holder, succeeded_at=timezone.now() if status == PaymentStatus.SUCCEEDED else None,
                                         metadata={"seed": DEMO_SEED} if demo else {})
        if old:
            Payment.objects.filter(pk=payment.pk).update(created_at=timezone.now()-timedelta(hours=25))

    def scan(self, result, *, old=False, demo=False):
        ScanLog.objects.create(event=self.event, scanner=self.holder, result=result,
                               message="Private synthetic message", qr_fingerprint="f"*64,
                               scanned_at=timezone.now()-timedelta(minutes=20 if old else 2),
                               metadata={"seed": DEMO_SEED} if demo else {})

    def test_absence_of_observation_does_not_mean_success(self):
        self.payment(PaymentStatus.FAILED, old=True)
        self.payment(PaymentStatus.FAILED, demo=True)
        self.scan(ScanResult.DUPLICATE, old=True)
        self.scan(ScanResult.INVALID_TOKEN, demo=True)
        response = self.client.get(self.url)
        self.assertContains(response, "Aucun paiement enregistré dans cette fenêtre")
        self.assertContains(response, "Aucun scan Event enregistré dans cette fenêtre")
        self.assertContains(response, "Couverture non établie")
        old = self.client.get(reverse("operations:dashboard"))
        self.assertNotContains(old, "% / 0")
        self.assertNotContains(old, "HEALTHY")

    def test_owner_counts_scope_and_existing_incident_handoff(self):
        for status in PaymentStatus.values:
            self.payment(status)
        self.payment(PaymentStatus.FAILED, demo=True)
        self.payment(PaymentStatus.FAILED, old=True)
        for result in ScanResult.values:
            self.scan(result)
        self.scan(ScanResult.INVALID_TOKEN, old=True)
        self.scan(ScanResult.INVALID_TOKEN, demo=True)
        response = self.client.get(self.url)
        self.assertContains(response, "Paiements enregistrés")
        self.assertContains(response, "Journal des scans Event")
        self.assertContains(response, "6 paiements")
        self.assertContains(response, "8 scans")
        self.assertContains(response, "Refus ne signifie pas panne")
        self.assertContains(response, reverse("operations:incident-new")+"?category=payment")
        self.assertContains(response, reverse("operations:incident-new")+"?category=access")
        self.assertIn("no-store", response["Cache-Control"])
        obs = response.context["overview"]
        self.assertEqual(obs["metrics"]["payment_attempts_24h"], 6)
        self.assertEqual(obs["metrics"]["failed_payments_24h"], 1)
        self.assertEqual(obs["metrics"]["scans_15m"], 8)
        self.assertEqual(obs["metrics"]["rejected_scans_15m"], 7)
        self.assertEqual(obs["payment_observation"]["total"], 6)
        self.assertEqual(obs["scan_observation"]["total"], 8)
        for secret in ("private-test@example.test", "private-provider", "Private synthetic message", "f"*64):
            self.assertNotContains(response, secret)
        self.assertEqual(self.client.get(reverse("operations:incident-new")+"?category=payment").context["form"].initial["category"], "payment")

    def test_signal_leads_to_observation_below_no_new_action(self):
        for _ in range(5):
            self.payment(PaymentStatus.FAILED)
        for _ in range(10):
            self.scan(ScanResult.DUPLICATE)
        counts_before = (Payment.objects.count(), ScanLog.objects.count())
        home = self.client.get(reverse("platform_web:home"))
        self.assertContains(home, self.url + "#payment-observation")
        self.assertContains(home, self.url + "#scan-observation")
        self.assertContains(self.client.get(self.url), "5 paiements")
        self.assertEqual((Payment.objects.count(), ScanLog.objects.count()), counts_before)

    def test_no_operations_authority_and_revocation(self):
        self.client.force_login(self.holder)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(self.url).status_code, 403)
