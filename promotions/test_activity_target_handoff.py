from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from commerce.models import Offer, OfferStatus, PaymentMode
from crm.canonical_models import Audience, AudienceMember
from organizations.models import Organization
from promotions.canonical_models import PromotionOffer, PromotionTargeting
from promotions.canonical_services import quote_commerce_promotion
from promotions.models import Promotion, PromotionCode


User = get_user_model()


class PromotionActivityHandoffTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="promo-non-event-owner", email="owner@promo.test")
        self.other = User.objects.create_user(username="promo-non-event-other", email="other@promo.test")
        self.space = Organization.objects.create(name="Promotion activité", created_by=self.owner)
        self.other_space = Organization.objects.create(name="Second Space", created_by=self.owner)
        for space in (self.space, self.other_space):
            grant_space_role(profile=self.owner, space=space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        self.activity = Activity.objects.create(title="Cours", space=self.space, created_by=self.owner)
        self.other_activity = Activity.objects.create(title="Excursion", space=self.space, created_by=self.owner)
        self.foreign_activity = Activity.objects.create(title="Autre", space=self.other_space, created_by=self.owner)
        self.offer, self.other_offer = [Offer.objects.create(
            activity=activity, name="Participation", unit_price=Decimal("100.00"),
            currency="USD", payment_mode=PaymentMode.ON_SITE, status=OfferStatus.ACTIVE,
        ) for activity in (self.activity, self.other_activity)]
        self.audience = Audience.objects.create(organization=self.space, name="Public choisi", created_by=self.owner)
        self.client.force_login(self.owner)
        self.api = APIClient()
        self.api.force_authenticate(self.owner)
        self.fields = {
            "name": "Réduction du cours", "description": "",
            "event": "", "activity": str(self.activity.pk), "discount_type": "percent",
            "discount_value": "15.00", "max_discount_amount": "", "min_order_amount": "0.00",
            "currency": "USD", "eligible_ticket_types": [], "starts_at": "", "ends_at": "",
            "max_redemptions": "", "max_redemptions_per_customer": "1", "is_active": "on",
            "audience": "",
        }

    def _create_web(self):
        url = reverse("promotions:create", args=[self.space.slug])
        self.assertContains(self.client.get(url), self.activity.title)
        response = self.client.post(url, self.fields)
        self.assertEqual(response.status_code, 302)
        return Promotion.objects.get(organization=self.space, name=self.fields["name"])

    def _quote(self, code, offer):
        return quote_commerce_promotion(
            code_value=code.code, buyer=self.other, customer_email=self.other.email,
            selections=[(offer, 1)], subtotal_amount=Decimal("100.00"),
            currency="USD", payee_space=self.space,
        )

    def test_web_create_edit_and_toggle_preserve_non_event_owner_and_checkout(self):
        promotion = self._create_web()
        target = PromotionTargeting.objects.get(promotion=promotion)
        self.assertEqual(target.activity_id, self.activity.pk)
        self.assertIsNone(promotion.event_id)
        self.assertContains(self.client.get(reverse("promotions:detail", args=[promotion.pk])), self.activity.title)
        self.assertContains(self.client.get(reverse("promotions:organization", args=[self.space.slug])), self.activity.title)
        self.assertContains(self.client.get(reverse("organizations:console-promotions", args=[self.space.slug])), self.activity.title)
        code = PromotionCode.objects.create(promotion=promotion, code="NON-EVENT", created_by=self.owner)
        self.assertEqual(self._quote(code, self.offer)["discount_amount"], Decimal("15.00"))
        with self.assertRaises(ValidationError):
            self._quote(code, self.other_offer)

        edit = reverse("promotions:edit", args=[promotion.pk])
        # Verify selected non-Event activity is restored when editing.
        self.assertContains(self.client.get(edit), f'value="{self.activity.pk}" selected', html=False)
        response = self.client.post(edit, {**self.fields, "description": "Règle modifiée"})
        self.assertEqual(response.status_code, 302)
        toggle = reverse("promotions:toggle", args=[promotion.pk])
        self.assertEqual(self.client.post(toggle).status_code, 302)
        self.assertEqual(self.client.post(toggle).status_code, 302)
        target.refresh_from_db()
        self.assertEqual(target.activity_id, self.activity.pk)
        with self.assertRaises(ValidationError):
            self._quote(code, self.other_offer)
        self.assertEqual(self._quote(code, self.offer)["discount_amount"], Decimal("15.00"))

    def test_omitted_audience_on_web_edit_does_not_make_restricted_code_public(self):
        AudienceMember.objects.create(audience=self.audience, profile=self.owner)
        self.fields["audience"] = str(self.audience.pk)
        promotion = self._create_web()
        edit = reverse("promotions:edit", args=[promotion.pk])
        code = PromotionCode.objects.create(promotion=promotion, code="AUDIENCE-EDIT", created_by=self.owner)
        self.assertContains(self.client.get(edit), f'value="{self.audience.pk}" selected', html=False)
        with self.assertRaisesMessage(ValidationError, "réservé à une Audience"):
            self._quote(code, self.offer)

        # A legacy or incomplete form has not requested public eligibility.
        legacy = {k: v for k, v in self.fields.items() if k != "audience"}
        legacy["description"] = "Description révisée"
        self.assertEqual(self.client.post(edit, legacy).status_code, 302)
        promotion.refresh_from_db()
        self.assertEqual(promotion.description, "Description révisée")
        with self.assertRaisesMessage(ValidationError, "réservé à une Audience"):
            self._quote(code, self.offer)
        self.assertEqual(PromotionTargeting.objects.get(promotion=promotion).audience_id, self.audience.pk)
        member_quote = quote_commerce_promotion(
            code_value=code.code, buyer=self.owner, customer_email=self.owner.email,
            selections=[(self.offer, 1)], subtotal_amount=Decimal("100.00"),
            currency="USD", payee_space=self.space,
        )
        self.assertEqual(member_quote["discount_amount"], Decimal("15.00"))

        # A third party still cannot broaden the offer via an explicit blank.
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(edit, {**self.fields, "audience": ""}).status_code, 403)
        self.assertEqual(PromotionTargeting.objects.get(promotion=promotion).audience_id, self.audience.pk)

        # The actual owner may deliberately select the existing public choice.
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(edit, {**self.fields, "audience": ""}).status_code, 302)
        self.assertIsNone(PromotionTargeting.objects.get(promotion=promotion).audience_id)
        self.assertEqual(self._quote(code, self.offer)["discount_amount"], Decimal("15.00"))
        with self.assertRaises(ValidationError):
            self._quote(code, self.other_offer)

    def test_web_refuses_foreign_target_and_incompatible_canonical_offer(self):
        url = reverse("promotions:create", args=[self.space.slug])
        forbidden = self.client.post(url, {**self.fields, "activity": str(self.foreign_activity.pk)})
        self.assertEqual(forbidden.status_code, 200)
        self.assertFalse(Promotion.objects.filter(organization=self.space, name=self.fields["name"]).exists())
        promotion = self._create_web()
        PromotionOffer.objects.create(promotion=promotion, offer=self.offer)
        denied = self.client.post(reverse("promotions:edit", args=[promotion.pk]), {
            **self.fields, "activity": str(self.other_activity.pk),
        })
        self.assertEqual(denied.status_code, 200)
        self.assertEqual(PromotionTargeting.objects.get(promotion=promotion).activity_id, self.activity.pk)
        self.assertEqual(promotion.offer_targets.get().offer_id, self.offer.pk)

    def test_api_create_reads_explicit_target_and_workspace_list_stays_scoped(self):
        body = {
            "organization_id": str(self.space.pk), "activity_id": str(self.activity.pk),
            "audience_id": str(self.audience.pk), "name": "Ciblage API",
            "discount_type": "percent", "discount_value": "10.00", "currency": "USD",
        }
        path = "/api/v1/promotions/promotions/"
        result = self.api.post(path, body, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.data["activity_id"], str(self.activity.pk))
        self.assertEqual(result.data["audience_id"], str(self.audience.pk))
        self.assertEqual(self.api.post(path, {**body, "name": "Wrong", "activity_id": str(self.foreign_activity.pk)}, format="json").status_code, 400)
        self.assertFalse(Promotion.objects.filter(name="Wrong", organization=self.space).exists())
        Promotion.objects.create(organization=self.other_space, name="Foreign", discount_type="percent", discount_value=5, created_by=self.owner)
        rows = self.api.get(path, {"organization": str(self.space.pk)}).json()
        self.assertEqual([row["id"] for row in rows], [result.data["id"]])
        self.api.force_authenticate(self.other)
        self.assertEqual(self.api.get(path, {"organization": str(self.space.pk)}).json(), [])
        self.assertEqual(self.api.post(path, body, format="json").status_code, 403)

    def test_legacy_event_quote_cannot_bypass_canonical_activity_target(self):
        from datetime import timedelta
        from django.utils import timezone
        from events.models import Event, EventStatus, EventVisibility
        from promotions.services import quote_promotion

        promotion = self._create_web()
        code = PromotionCode.objects.create(promotion=promotion, code="LEGACY-RESTRICTED", created_by=self.owner)
        unrelated_event = Event.objects.create(
            organizer=self.owner, organization=self.space, title="Autre événement",
            status=EventStatus.PUBLISHED, visibility=EventVisibility.PUBLIC,
            start_at=timezone.now() + timedelta(days=2),
            end_at=timezone.now() + timedelta(days=2, hours=2),
            published_at=timezone.now(), capacity=20,
        )
        with self.assertRaisesMessage(ValidationError, "pas valable pour cette activité"):
            quote_promotion(
                code_value=code.code, event=unrelated_event, buyer=self.other,
                customer_email=self.other.email, selections=[], subtotal_amount=Decimal("100.00"),
                currency="USD",
            )
