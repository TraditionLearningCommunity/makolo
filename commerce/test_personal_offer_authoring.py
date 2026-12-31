from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from activities.models import ActivityStatus
from activities.services import create_activity, update_activity_common
from authorization.constants import PermissionCode, SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_activity_role, revoke_mandate
from authorization.selectors import has_direct_activity_permission
from commerce.models import Offer, OfferStatus, CommerceOrder, PaymentMode
from payments.models import Payment, PaymentObligation
from capacity.models import CapacityPool
from journeys.models import Journey
from access.models import Access
from services.models import ServiceDetails, ServiceKind
from authorization.models import Mandate
from commerce.services import create_offer, set_offer_payment_modes
from organizations.models import Organization


class PersonalOfferPreparationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="pp11-owner")
        self.other = User.objects.create_user(username="pp11-other")
        self.activity = create_activity(created_by=self.owner, owner_profile=self.owner, title="Préparation PP11")
        self.foreign = create_activity(created_by=self.other, owner_profile=self.other, title="Autre activité")
        self.api = APIClient()
        self.api.force_authenticate(self.owner)
        self.client.force_login(self.owner)
        self.url = reverse("activities_api:personal-offers", kwargs={"activity_id": self.activity.pk})
        self.payload = {"name": "Tarif synthétique", "description": "", "unit_price": "12.50",
                        "currency": "USD", "payment_mode": "upfront", "min_quantity": 1}

    def test_api_owner_draft_create_and_edit_preserve_modes_and_no_orders(self):
        self.assertTrue(has_direct_activity_permission(self.owner, self.activity, PermissionCode.ACTIVITY_COMMERCE_MANAGE))
        landing = self.api.get(reverse("activities_api:personal-draft", kwargs={"pk": self.activity.pk}))
        self.assertEqual(landing.json()["links"]["offers"], self.url)
        self.assertEqual(self.api.get(self.url)["Cache-Control"], "private, no-store")
        for invalid in ({"status": "active"}, {"capacity_pool": "other"}, {"activity": str(self.foreign.pk)},
                        {"unit_price": "0"}, {"min_quantity": 3, "max_quantity": 2}):
            self.assertEqual(self.api.post(self.url, {**self.payload, **invalid}, format="json").status_code, 400)
        self.assertFalse(Offer.objects.exists())
        response = self.api.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        offer = Offer.objects.get()
        self.assertEqual(offer.status, OfferStatus.DRAFT)
        self.assertEqual(offer.activity, self.activity)
        self.assertIsNone(offer.occurrence_id)
        self.assertIsNone(offer.capacity_pool_id)
        set_offer_payment_modes(offer=offer, modes=[PaymentMode.UPFRONT, PaymentMode.LATER])
        edit = response.json()["offer"]["links"]["draft"]
        self.assertEqual(self.api.post(edit, {**self.payload, "name": "Tarif modifié"}, format="json").status_code, 200)
        offer.refresh_from_db()
        self.assertEqual(offer.payment_options.count(), 2)
        self.assertEqual(offer.status, OfferStatus.DRAFT)
        for model in (CommerceOrder, Payment, PaymentObligation, CapacityPool, Journey, Access):
            self.assertFalse(model.objects.exists(), model.__name__)
        self.assertEqual(self.api.get(self.url).json()["page"]["count"], 1)

    def test_web_shared_form_and_collection_handoffs(self):
        list_url = reverse("activities:personal-offers", kwargs={"activity_id": self.activity.pk})
        new = reverse("activities:personal-offer-new", kwargs={"activity_id": self.activity.pk})
        self.assertContains(self.client.get(reverse("activities:personal", kwargs={})), list_url)
        self.assertContains(self.client.get(list_url), new)
        self.assertTemplateUsed(self.client.get(new), "commerce/offer_owner_authoring.html")
        response = self.client.post(new, self.payload)
        offer = Offer.objects.get()
        edit = reverse("activities:personal-offer-draft", kwargs={"activity_id": self.activity.pk, "offer_id": offer.pk})
        self.assertRedirects(response, edit)
        self.assertContains(self.client.get(list_url), edit)
        self.assertEqual(self.client.post(edit, {**self.payload, "owner_profile": str(self.other.pk)}).status_code, 403)
        self.assertContains(self.client.post(edit, {**self.payload, "status": "active"}), "Tarif")
        offer.refresh_from_db()
        self.assertEqual(offer.status, OfferStatus.DRAFT)

    def test_direct_permission_revocation_platform_and_scope(self):
        grant_platform_role(profile=self.other, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=self.other)
        self.api.force_authenticate(self.other)
        self.assertEqual(self.api.get(self.url).status_code, 404)
        mandate = grant_activity_role(profile=self.other, activity=self.activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        response = self.api.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        edit = response.json()["offer"]["links"]["draft"]
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.api.get(self.url).status_code, 404)
        self.assertEqual(self.api.post(edit, self.payload, format="json").status_code, 404)
        self.api.force_authenticate(self.owner)
        self.assertEqual(self.api.get(reverse("activities_api:personal-offers", kwargs={"activity_id": self.foreign.pk})).status_code, 404)
        foreign_edit = reverse("activities_api:personal-offer-draft", kwargs={"activity_id": self.foreign.pk, "offer_id": Offer.objects.get().pk})
        self.api.force_authenticate(self.other)
        self.assertEqual(self.api.get(foreign_edit).status_code, 404)
        self.api.force_authenticate(self.owner)
        update_activity_common(activity=self.activity, status=ActivityStatus.PUBLISHED)
        self.assertEqual(self.api.get(edit).status_code, 404)
        self.assertEqual(self.api.post(edit, self.payload, format="json").status_code, 404)

    def test_active_or_space_offer_not_edited_in_personal_context(self):
        active = create_offer(activity=self.activity, name="Active", status=OfferStatus.ACTIVE,
                              payment_mode=PaymentMode.NONE, unit_price=0)
        self.assertEqual(self.api.get(self.url).json()["page"]["count"], 0)
        self.assertEqual(self.api.get(reverse("activities_api:personal-offer-draft",
                             kwargs={"activity_id": self.activity.pk, "offer_id": active.pk})).status_code, 404)
        space = Organization.objects.create(name="PP11 Space", created_by=self.owner)
        space_activity = create_activity(created_by=self.owner, space=space, title="Space")
        grant_activity_role(profile=self.owner, activity=space_activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        url = reverse("activities_api:personal-offers", kwargs={"activity_id": space_activity.pk})
        self.assertEqual(self.api.get(url).status_code, 404)

    def test_vertical_and_owner_relationship_alone_are_not_authority(self):
        ServiceDetails.objects.create(activity=self.activity, service_kind=ServiceKind.OTHER)
        self.assertEqual(self.api.get(self.url).status_code, 404)
        self.assertEqual(self.api.post(self.url, self.payload, format="json").status_code, 404)
        draft = self.api.get(reverse("activities_api:personal-draft", kwargs={"pk": self.activity.pk}))
        self.assertIsNone(draft.json()["links"]["offers"])
        own = create_activity(created_by=self.owner, owner_profile=self.owner, title="Propriétaire sans mandat")
        mandate = Mandate.objects.get(activity=own, profile=self.owner)
        revoke_mandate(mandate=mandate, actor=self.owner)
        url = reverse("activities_api:personal-offers", kwargs={"activity_id": own.pk})
        self.assertEqual(self.api.get(url).status_code, 404)
        listing = self.api.get(reverse("activities_api:personal")).json()["data"]["items"]
        self.assertTrue(all(item["links"]["offers"] is None for item in listing))
        self.assertFalse(Offer.objects.exists())
