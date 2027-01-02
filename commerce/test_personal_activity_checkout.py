from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from activities.models import Activity, ActivityStatus, ActivityVisibility
from accounts.models import UserProfile
from commerce.models import CommerceOrder, OfferStatus, PaymentMode
from commerce.services import create_offer
from payments.models import Payment, PaymentObligation
from journeys.models import Journey

class PersonalActivityCommerceTests(TestCase):
    def setUp(self):
        user = get_user_model()
        self.owner = user.objects.create_user(username="pp12-owner")
        self.buyer = user.objects.create_user(username="pp12-buyer")
        UserProfile.objects.update_or_create(user=self.owner, defaults={"public_profile": True, "searchable": True})
        self.activity = Activity.objects.create(owner_profile=self.owner, created_by=self.owner, title="Offre personnelle", status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC)
        self.url = reverse("commerce_api:activity-checkout", kwargs={"activity_id": self.activity.pk})
        self.client.force_login(self.buyer)

    def checkout(self, price, mode):
        offer = create_offer(activity=self.activity, name="Offre", unit_price=Decimal(price), currency="USD",
                             status=OfferStatus.ACTIVE, payment_mode=mode)
        browse = self.client.get(self.url)
        self.assertEqual(browse.status_code, 200)
        self.assertEqual(browse.json()["offers"][0]["id"], str(offer.pk))
        payload = {"idempotency_key": "pp12-checkout-0001", "offer_id": str(offer.pk), "quantity": 1, "payment_mode": mode}
        return self.client.post(self.url, data=payload, content_type="application/json"), payload

    def test_free_personal_checkout_has_no_payment(self):
        response, payload = self.checkout("0.00", PaymentMode.NONE)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "confirmed")
        self.assertEqual(PaymentObligation.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)
        replay = self.client.post(self.url, data=payload, content_type="application/json")
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(CommerceOrder.objects.count(), 1)
        self.assertEqual(Journey.objects.count(), 1)

    def test_paid_personal_checkout_has_canonical_profile_obligation_not_payment(self):
        response, _ = self.checkout("19.00", PaymentMode.UPFRONT)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "pending")
        order = CommerceOrder.objects.get()
        obligation = PaymentObligation.objects.get(commerce_order=order)
        self.assertEqual(obligation.payee_profile_id, self.owner.pk)
        self.assertIsNone(obligation.payee_space_id)
        self.assertEqual(obligation.payer_profile_id, self.buyer.pk)
        self.assertEqual(obligation.amount, Decimal("19.00"))
        self.assertEqual(obligation.currency, "USD")
        self.assertEqual(Payment.objects.count(), 0)

    def test_hidden_personal_owner_not_discoverable_for_checkout(self):
        UserProfile.objects.filter(user=self.owner).update(searchable=False)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(Journey.objects.count(), 0)
