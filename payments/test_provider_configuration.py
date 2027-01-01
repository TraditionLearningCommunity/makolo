"""Provider visibility follows owner authorization; fixtures never initiate a payment."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from events.permissions import user_can_manage_event, user_can_manage_event_finance
from payments.forms import PaymentStartForm, CommercePaymentStartForm
from payments.obligation_forms import ObligationPaymentStartForm
from payments.models import Payment, PaymentProvider
from payments.tests import make_paid_order


class PaymentProviderConfigurationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.organizer = User.objects.create_user(username="config-organizer", email="owner@example.test")
        self.buyer = User.objects.create_user(username="config-buyer", email="buyer@example.test")
        self.manager = User.objects.create_user(username="config-manager", email="manager@example.test")
        self.finance = User.objects.create_user(username="config-finance", email="finance@example.test")
        self.operator = User.objects.create_user(username="config-operator", email="operator@example.test")
        self.event, _, self.order = make_paid_order(self.organizer, self.buyer)
        grant_space_role(profile=self.manager, space=self.event.activity.space, role=SystemRoleCode.SPACE_ACTIVITY_MANAGER)
        self.finance_mandate = grant_space_role(profile=self.finance, space=self.event.activity.space, role=SystemRoleCode.FINANCE)
        grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.start = reverse("payments:start", args=[self.order.pk])

    def provider_codes(self, form):
        return {value for value, label in form.fields["provider"].choices}

    @override_settings(PAYMENTS_SANDBOX_ENABLED=True)
    def test_event_manager_and_finance_see_only_their_owner_authority(self):
        self.assertTrue(user_can_manage_event(self.manager, self.event))
        self.assertFalse(user_can_manage_event_finance(self.manager, self.event))
        self.assertTrue(user_can_manage_event_finance(self.finance, self.event))
        self.client.force_login(self.manager)
        manager = self.client.get(self.start)
        self.assertEqual(manager.status_code, 200)
        self.assertEqual(self.provider_codes(manager.context["form"]), {PaymentProvider.SANDBOX})
        self.client.force_login(self.finance)
        finance = self.client.get(self.start)
        self.assertEqual(finance.status_code, 200)
        self.assertEqual(self.provider_codes(finance.context["form"]), {PaymentProvider.SANDBOX, PaymentProvider.MANUAL})
        self.client.force_login(self.buyer)
        self.assertEqual(self.provider_codes(self.client.get(self.start).context["form"]), {PaymentProvider.SANDBOX})
        revoke_mandate(mandate=self.finance_mandate, actor=self.organizer)
        self.assertNotIn(PaymentProvider.MANUAL, self.provider_codes(PaymentStartForm(order=self.order, user=self.finance)))
        self.assertEqual(Payment.objects.count(), 0)

    def test_sandbox_configuration_matches_owner_forms_api_platform_observation(self):
        api = APIClient()
        api.force_authenticate(self.buyer)
        self.client.force_login(self.operator)
        for enabled in (True, False):
            with override_settings(PAYMENTS_SANDBOX_ENABLED=enabled,
                                   PAYMENTS_WEBHOOK_SECRET="synthetic-private-value"):
                config = api.get("/api/v1/payments/configuration/")
                self.assertEqual(config.status_code, 200)
                expected = {PaymentProvider.SANDBOX} if enabled else set()
                self.assertEqual({row["value"] for row in config.data["providers"]}, expected)
                self.assertEqual(config.data["sandbox_enabled"], enabled)
                for form in (PaymentStartForm(order=self.order, user=self.buyer),
                             CommercePaymentStartForm(order=self.order.commerce_order, user=self.buyer),
                             ObligationPaymentStartForm(user=self.buyer)):
                    self.assertEqual(self.provider_codes(form), expected)
                observed = self.client.get("/api/v1/platform/interoperability/")
                self.assertEqual(observed.status_code, 200)
                rows = {row["code"]: row for row in observed.json()["owner_services"]}
                self.assertEqual(rows["payments.sandbox"]["configuration_state"], "enabled" if enabled else "disabled")
                self.assertEqual(rows["payments.manual"]["configuration_state"], "installed")
                self.assertEqual(rows["payments.manual"]["verification_state"], "not_checked")
                self.assertNotIn("synthetic-private-value", str(observed.json()))
                self.assertNotIn("payments.manual", str(observed.json()["providers"]))
                self.assertNotIn("payments.sandbox", str(observed.json()["connections"]))
                page = self.client.get(reverse("platform_web:interoperability"))
                self.assertContains(page, "Paiement de recette (Sandbox)")
                self.assertContains(page, "Enregistrement manuel")
        self.assertEqual(Payment.objects.count(), 0)


    def test_existing_synthetic_pending_payment_hides_completion_when_sandbox_disabled(self):
        payment = Payment.objects.create(order=self.order, amount=self.order.total_amount,
                                         currency=self.order.currency, provider=PaymentProvider.SANDBOX,
                                         initiated_by=self.buyer)
        self.client.force_login(self.buyer)
        url = reverse("payments:detail", args=[payment.pk])
        action = reverse("payments:sandbox-complete", args=[payment.pk])
        with override_settings(PAYMENTS_SANDBOX_ENABLED=True):
            self.assertContains(self.client.get(url), action)
        with override_settings(PAYMENTS_SANDBOX_ENABLED=False):
            self.assertNotContains(self.client.get(url), action)
        payment.refresh_from_db()
        self.assertEqual(payment.status, "pending")
