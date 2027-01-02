from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from events.models import Event, EventStatus, EventVisibility
from organizations.models import Organization, OrganizationMembership, OrganizationRole
from payments.models import PaymentMethod, PaymentProvider
from payments.services import complete_sandbox_payment, initiate_payment
from tickets.models import TicketType
from tickets.services import create_order

from .models import AffiliateCampaign, CampaignStatus, CommissionType, Partner, PartnerCommission, ReferralAttribution, ReferralCode
from .services import attribute_order


User = get_user_model()


@override_settings(PAYMENTS_SANDBOX_ENABLED=True)
class PartnerManagementAPITests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="api-partner-owner", email="api-owner@example.com", password="Strong-password-2026!")
        self.marketing = User.objects.create_user(username="api-partner-marketing", email="api-marketing@example.com", password="Strong-password-2026!")
        self.finance = User.objects.create_user(username="api-partner-finance", email="api-finance@example.com", password="Strong-password-2026!")
        self.buyer = User.objects.create_user(username="api-partner-buyer", email="api-buyer@example.com", password="Strong-password-2026!")
        self.organization = Organization.objects.create(name="API Partner Org", created_by=self.owner)
        for user, role in ((self.owner, OrganizationRole.OWNER), (self.marketing, OrganizationRole.MARKETING), (self.finance, OrganizationRole.FINANCE)):
            OrganizationMembership.objects.create(organization=self.organization, user=user, role=role)
        start = timezone.now() + timedelta(days=12)
        self.event = Event.objects.create(
            organizer=self.owner,
            organization=self.organization,
            title="API Affiliate Event",
            status=EventStatus.PUBLISHED,
            visibility=EventVisibility.PUBLIC,
            start_at=start,
            end_at=start + timedelta(hours=2),
            published_at=timezone.now(),
        )
        self.ticket_type = TicketType.objects.create(event=self.event, name="Standard", price=Decimal("40.00"), currency="USD", quantity_total=50)

    def test_marketing_can_create_partner_campaign_and_code_via_api(self):
        self.client.force_login(self.marketing)
        partner_response = self.client.post(
            reverse("partners_api:partners"),
            {
                "organization_id": str(self.organization.pk),
                "name": "API Creator",
                "kind": "influencer",
                "email": "creator-api@example.com",
            },
            content_type="application/json",
        )
        self.assertEqual(partner_response.status_code, 201)
        partner_id = partner_response.json()["id"]

        campaign_response = self.client.post(
            reverse("partners_api:campaigns"),
            {
                "organization_id": str(self.organization.pk),
                "event_id": str(self.event.pk),
                "name": "API Launch",
                "status": CampaignStatus.ACTIVE,
                "commission_type": CommissionType.PERCENTAGE,
                "commission_value": "8.00",
                "commission_currency": "USD",
                "attribution_window_days": 21,
            },
            content_type="application/json",
        )
        self.assertEqual(campaign_response.status_code, 201)
        campaign_id = campaign_response.json()["id"]

        code_response = self.client.post(
            reverse("partners_api:codes"),
            {"campaign_id": campaign_id, "partner_id": partner_id, "code": "APICREATOR8"},
            content_type="application/json",
        )
        self.assertEqual(code_response.status_code, 201)
        self.assertEqual(code_response.json()["code"], "APICREATOR8")

    def test_explicit_space_partner_reads_do_not_inherit_personal_or_platform_rights(self):
        from authorization.constants import SystemRoleCode
        from authorization.platform_services import grant_platform_role
        from authorization.services import grant_space_role

        personal = Partner.objects.create(
            organization=self.organization, name="Personal partner",
            user=self.buyer, created_by=self.owner,
        )
        Partner.objects.create(
            organization=self.organization, name="Other partner",
            created_by=self.owner,
        )
        self.client.force_login(self.buyer)
        url = reverse("partners_api:partners")
        query = {"organization": self.organization.slug}
        # Unscoped personal owner path remains usable.
        personal_response = self.client.get(url, query)
        self.assertEqual(personal_response.status_code, 200)
        self.assertEqual([row["id"] for row in personal_response.json()], [str(personal.pk)])
        scoped = dict(query, scope="space")
        self.assertEqual(self.client.get(url, scoped).status_code, 404)
        grant_platform_role(
            profile=self.buyer, role=SystemRoleCode.PLATFORM_ADMIN,
            granted_by=self.owner,
        )
        self.assertEqual(self.client.get(url, scoped).status_code, 404)
        self.assertEqual(self.client.get(url, {"scope": "space"}).status_code, 404)

        self.client.force_login(self.marketing)
        grant_platform_role(
            profile=self.marketing, role=SystemRoleCode.PLATFORM_ADMIN,
            granted_by=self.owner,
        )
        response = self.client.get(url, scoped)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 2)
        # Even combined Platform and Marketing permissions do not establish
        # a direct Finance mandate for this collective context.
        for route in ("partners_api:commissions", "partners_api:payouts"):
            self.assertEqual(self.client.get(reverse(route), scoped).status_code, 404)
        self.client.force_login(self.finance)
        for route in ("partners_api:commissions", "partners_api:payouts"):
            response = self.client.get(reverse(route), scoped)
            self.assertEqual(response.status_code, 200)

    def test_explicit_space_mutation_uses_direct_permission_and_same_owner(self):
        from authorization.constants import SystemRoleCode
        from authorization.platform_services import grant_platform_role
        url = reverse("partners_api:partners")
        scoped_url = f"{url}?organization={self.organization.slug}&scope=space"
        payload = {
            "organization_id": str(self.organization.pk),
            "name": "Owner backed partner",
        }
        grant_platform_role(
            profile=self.buyer, role=SystemRoleCode.PLATFORM_ADMIN,
            granted_by=self.owner,
        )
        self.client.force_login(self.buyer)
        response = self.client.post(scoped_url, payload, content_type="application/json")
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Partner.objects.filter(organization=self.organization, name=payload["name"]).exists())
        denied = self.client.post(
            scoped_url, {**payload, "account_email": "unknown@example.test"},
            content_type="application/json",
        )
        self.assertEqual(denied.status_code, 404)
        self.client.force_login(self.marketing)
        response = self.client.post(
            f"{url}?organization=foreign&scope=space", payload,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 404)
        response = self.client.post(scoped_url, payload, content_type="application/json")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Partner.objects.filter(organization=self.organization, name=payload["name"]).exists())

    def test_space_partner_handoff_and_creation_by_marketing_not_finance(self):
        hub = reverse("organizations:console-partners", kwargs={"slug": self.organization.slug})
        workspace_url = reverse("partners:organization", kwargs={"slug": self.organization.slug})
        create_url = reverse("partners:partner-create", kwargs={"slug": self.organization.slug})
        self.client.force_login(self.marketing)
        page = self.client.get(hub)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, workspace_url)
        owner_page = self.client.get(workspace_url)
        self.assertContains(owner_page, create_url)
        form = self.client.get(create_url)
        self.assertEqual(form.status_code, 200)
        result = self.client.post(create_url, {
            "name": "Réseau jeunesse Web", "kind": "community",
            "email": "partenaire-test@example.test",
            "phone": "", "notes": "", "public_label": "", "account_email": "",
        }, follow=True)
        self.assertEqual(result.status_code, 200)
        self.assertContains(result, "Réseau jeunesse Web")
        partner = Partner.objects.get(organization=self.organization, name="Réseau jeunesse Web")
        self.assertEqual(partner.created_by, self.marketing)
        self.assertIsNone(partner.user_id)
        self.client.force_login(self.finance)
        self.assertEqual(self.client.get(hub).status_code, 200)
        self.assertNotContains(self.client.get(workspace_url), create_url)
        self.assertEqual(self.client.get(create_url).status_code, 403)
        scoped = reverse("partners_api:partners") + f"?organization={self.organization.pk}&scope=space"
        denied = self.client.post(scoped, {
            "organization_id": str(self.organization.pk), "name": "Interdit",
        }, content_type="application/json")
        self.assertEqual(denied.status_code, 404)
        self.assertFalse(Partner.objects.filter(name="Interdit").exists())

    def test_finance_cannot_create_marketing_campaign_via_api(self):
        self.client.force_login(self.finance)
        response = self.client.post(
            reverse("partners_api:campaigns"),
            {
                "organization_id": str(self.organization.pk),
                "event_id": str(self.event.pk),
                "name": "Forbidden Finance Campaign",
                "status": CampaignStatus.ACTIVE,
                "commission_type": CommissionType.PERCENTAGE,
                "commission_value": "5.00",
                "commission_currency": "USD",
                "attribution_window_days": 30,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_finance_can_create_and_complete_payout_via_api(self):
        partner = Partner.objects.create(organization=self.organization, name="Payout Partner", email="payout@example.com", created_by=self.owner)
        campaign = AffiliateCampaign.objects.create(
            organization=self.organization,
            event=self.event,
            name="Payout Campaign",
            status=CampaignStatus.ACTIVE,
            commission_type=CommissionType.PERCENTAGE,
            commission_value=Decimal("10.00"),
            created_by=self.owner,
        )
        code = ReferralCode.objects.create(campaign=campaign, partner=partner, code="PAYOUT10")
        order = create_order(
            buyer=self.buyer,
            event=self.event,
            customer_name="API Buyer",
            customer_email=self.buyer.email,
            selections=[(self.ticket_type, 1)],
        )
        attribute_order(order=order, referral_code=code)
        payment = initiate_payment(order=order, actor=self.buyer, provider=PaymentProvider.SANDBOX, method=PaymentMethod.CARD)
        complete_sandbox_payment(payment=payment, actor=self.buyer)
        self.assertEqual(PartnerCommission.objects.get(order=order).amount, Decimal("4.00"))

        self.client.force_login(self.finance)
        response = self.client.post(
            reverse("partners_api:payouts"),
            {"partner_id": str(partner.pk), "currency": "USD", "reference": "API-PAYOUT"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        payout_id = response.json()["id"]
        paid_response = self.client.post(
            reverse("partners_api:payout-paid", kwargs={"pk": payout_id}),
            {"reference": "BANK-API-001"},
            content_type="application/json",
        )
        self.assertEqual(paid_response.status_code, 200)
        self.assertEqual(paid_response.json()["status"], "paid")

    def test_marketing_cannot_create_payout(self):
        partner = Partner.objects.create(organization=self.organization, name="No Payout", created_by=self.owner)
        self.client.force_login(self.marketing)
        response = self.client.post(
            reverse("partners_api:payouts"),
            {"partner_id": str(partner.pk), "currency": "USD"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
