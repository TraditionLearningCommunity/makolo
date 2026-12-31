from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile, ProfileVisibilityPolicy, ProfileVisibilityTargetKind
from activities.models import Activity, ActivityStatus, OccurrenceStatus, OccurrenceTimingKind
from activities.services import create_activity, create_occurrence, reschedule_occurrence
from authorization.constants import SystemRoleCode
from authorization.models import RolePermission
from authorization.services import grant_activity_role, revoke_mandate
from capacity.models import CapacityPool, CapacityReservation, CapacityReservationStatus
from commerce.models import CommerceOrder
from domain_events.contracts import DomainEventType
from domain_events.models import DomainEventOutbox
from organizations.models import Organization
from payments.models import Payment

from .models import Access, AccessCredential, AccessStatus, AccessUse, CredentialStatus
from .services import revoke_access


class PersonalGrantTests(TestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.owner = User.objects.create_user(username="pp08_grant_owner")
        self.agent = User.objects.create_user(username="pp08_grant_agent")
        self.recipient = User.objects.create_user(username="pp08_grant_recipient")
        self.second = User.objects.create_user(username="pp08_grant_second")
        self.hidden = User.objects.create_user(username="pp08_grant_hidden")
        for user in (self.recipient, self.second):
            UserProfile.objects.update_or_create(user=user, defaults={
                "public_profile": True, "searchable": True,
            })
        UserProfile.objects.update_or_create(user=self.hidden, defaults={
            "public_profile": False, "searchable": False,
        })
        self.activity = create_activity(created_by=self.owner, owner_profile=self.owner,
                                        title="Atelier PP08", status=ActivityStatus.PUBLISHED)
        self.url = reverse("activities_api:personal")
        self.client.force_login(self.owner)

    def endpoints(self):
        rows = self.client.get(self.url).json()["data"]["items"]
        links = next(row["links"] for row in rows if row["id"] == str(self.activity.pk))
        self.assertTrue(links.get("grant_access"))
        self.assertTrue(links.get("web_grant_access"))
        return links["grant_access"], links["web_grant_access"]

    def prepare(self, endpoint, *, recipient=None, occurrence=None):
        return self.client.post(endpoint, {
            "action": "prepare", "handle": (recipient or self.recipient).username,
            "occurrence_id": str(occurrence.pk) if occurrence else None,
            "reason": "Invitation synthétique",
        }, content_type="application/json")

    def confirm(self, endpoint, preview):
        return self.client.post(endpoint, {
            "action": "confirm", "handle": preview["recipient"]["identifier"],
            "occurrence_id": preview["occurrence"]["id"] if preview["occurrence"] else None,
            "reason": preview["reason"], "expected_version": preview["expected_version"],
            "confirmed": True,
        }, content_type="application/json")

    def test_discoverable_identifier_receives_canonical_right_without_email(self):
        endpoint, web = self.endpoints()
        self.assertFalse(self.recipient.email)
        options = self.client.get(endpoint, {"q": self.recipient.username})
        self.assertEqual(options.status_code, 200)
        self.assertEqual(options["Cache-Control"], "private, no-store")
        self.assertEqual([row["identifier"] for row in options.json()["candidates"]],
                         [self.recipient.username])
        self.assertContains(self.client.get(reverse("activities:personal")), web)
        preview = self.prepare(endpoint).json()["preview"]
        self.assertFalse(Access.objects.exists())
        response = self.confirm(endpoint, preview)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["recipient_identifier"], self.recipient.username)
        access = Access.objects.get()
        self.assertEqual(access.beneficiary, self.recipient)
        self.assertEqual(access.issued_by, self.owner)
        self.assertEqual(access.status, AccessStatus.VALID)
        self.assertEqual(access.credentials.filter(status=CredentialStatus.ACTIVE).count(), 1)
        self.assertEqual(DomainEventOutbox.objects.filter(
            event_type=DomainEventType.ACCESS_ISSUED, source_id=str(access.pk),
        ).count(), 1)
        self.assertEqual(CommerceOrder.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(AccessUse.objects.count(), 0)
        self.assertEqual(self.confirm(endpoint, preview).status_code, 409)
        revoke_access(access=access, actor=self.owner)
        self.assertEqual(self.confirm(endpoint, preview).status_code, 409)
        self.assertEqual(Access.objects.count(), 1)
        fresh = self.prepare(endpoint).json()["preview"]
        self.assertNotEqual(fresh["expected_version"], preview["expected_version"])
        self.assertEqual(self.confirm(endpoint, fresh).status_code, 201)
        self.assertEqual(Access.objects.count(), 2)

    def test_hidden_recipient_or_changed_discoverability_has_no_owner_effect(self):
        endpoint, _ = self.endpoints()
        self.assertEqual(self.client.get(endpoint, {"q": self.hidden.username}).json()["candidates"], [])
        unavailable = self.prepare(endpoint, recipient=self.hidden)
        self.assertEqual(unavailable.status_code, 409)
        preview = self.prepare(endpoint).json()["preview"]
        UserProfile.objects.filter(user=self.recipient).update(searchable=False)
        self.assertEqual(self.confirm(endpoint, preview).status_code, 409)
        self.assertFalse(Access.objects.exists())

    def test_current_actor_and_context_are_revalidated_for_both_habilitated_profiles(self):
        mandate = grant_activity_role(profile=self.agent, activity=self.activity,
                                      role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        endpoint, _ = self.endpoints()
        owner_preview = self.prepare(endpoint).json()["preview"]
        self.client.force_login(self.agent)
        agent_preview = self.prepare(endpoint).json()["preview"]
        self.assertNotEqual(owner_preview["expected_version"], agent_preview["expected_version"])
        self.assertEqual(self.confirm(endpoint, owner_preview).status_code, 409)
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.confirm(endpoint, agent_preview).status_code, 404)
        self.assertFalse(Access.objects.exists())

    def test_collective_activity_is_not_a_personal_grant_destination(self):
        space = Organization.objects.create(created_by=self.owner, name="Collectif distinct")
        activity = Activity.objects.create(space=space, created_by=self.owner, title="Collectif privé PP08")
        grant_activity_role(profile=self.agent, activity=activity,
                            role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        self.client.force_login(self.agent)
        self.assertEqual(self.client.get(self.url).json()["data"]["items"], [])
        endpoint = reverse("activities_api:personal-access-grant", kwargs={"activity_id": activity.pk})
        self.assertEqual(self.client.get(endpoint).status_code, 404)
        self.assertFalse(Access.objects.exists())

    def test_owner_capacity_refusal_and_occurrence_scope_are_preserved(self):
        start = timezone.now() + timedelta(days=3)
        occurrence = create_occurrence(
            activity=self.activity, timezone="Africa/Lubumbashi",
            start_at=start, end_at=start + timedelta(hours=1), status=OccurrenceStatus.SCHEDULED,
        )
        pool = CapacityPool.objects.create(activity=self.activity, occurrence=occurrence,
                                           total_quantity=1, label="Admission")
        endpoint, _ = self.endpoints()
        self.assertEqual(self.prepare(endpoint).status_code, 409)
        first = self.prepare(endpoint, occurrence=occurrence).json()["preview"]
        self.assertEqual(first["occurrence"]["time"], occurrence.start_time.isoformat())
        second = self.prepare(endpoint, recipient=self.second, occurrence=occurrence).json()["preview"]
        self.assertEqual(self.confirm(endpoint, first).status_code, 201)
        self.assertEqual(self.confirm(endpoint, second).status_code, 409)
        self.assertEqual(Access.objects.count(), 1)
        self.assertEqual(CapacityReservation.objects.filter(
            pool=pool, status=CapacityReservationStatus.COMMITTED,
        ).count(), 1)
        self.assertFalse(CommerceOrder.objects.exists())
        self.assertFalse(Payment.objects.exists())

    def test_web_preparation_is_not_grant_and_explicit_confirmation_is_required(self):
        endpoint, web = self.endpoints()
        search = self.client.get(web, {"q": self.recipient.username})
        self.assertContains(search, self.recipient.username)
        self.assertIn("no-store", search["Cache-Control"])
        prepared = self.client.post(web, {"action": "prepare", "handle": self.recipient.username,
                                          "occurrence_id": "", "reason": "Motif\ninterne"})
        self.assertContains(prepared, "Confirmer la délivrance")
        self.assertContains(prepared, self.recipient.username)
        self.assertFalse(Access.objects.exists())
        preview = prepared.context["preview"]
        missing = self.client.post(endpoint, {
            "action": "confirm", "handle": self.recipient.username,
            "expected_version": preview["expected_version"], "reason": preview["reason"],
        }, content_type="application/json")
        self.assertEqual(missing.status_code, 400)
        self.assertFalse(Access.objects.exists())
        result = self.client.post(web, {
            "action": "confirm", "handle": self.recipient.username, "occurrence_id": "",
            "expected_version": preview["expected_version"], "reason": "Motif\r\ninterne", "confirmed": "on",
        })
        self.assertRedirects(result, reverse("activities:personal-managed-accesses"))
        self.assertEqual(Access.objects.count(), 1)
        self.assertEqual(AccessCredential.objects.count(), 1)


    def test_read_only_actor_has_no_grant_handoff(self):
        mandate = grant_activity_role(profile=self.agent, activity=self.activity,
                                      role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        endpoint, web = self.endpoints()
        RolePermission.objects.filter(role=mandate.role, permission__code="activity.access.manage").delete()
        self.client.force_login(self.agent)
        rows = self.client.get(self.url).json()["data"]["items"]
        self.assertTrue(rows)
        self.assertIsNone(rows[0]["links"]["grant_access"])
        self.assertIsNone(rows[0]["links"]["web_grant_access"])
        self.assertEqual(self.client.get(endpoint).status_code, 404)
        self.assertEqual(self.client.get(web).status_code, 404)
        self.assertFalse(Access.objects.exists())

    def test_occurrence_revised_after_observation_requires_new_preparation(self):
        start = timezone.now() + timedelta(days=3)
        occurrence = create_occurrence(
            activity=self.activity, timezone="Africa/Lubumbashi",
            start_at=start, end_at=start + timedelta(hours=1), status=OccurrenceStatus.SCHEDULED,
        )
        endpoint, _ = self.endpoints()
        preview = self.prepare(endpoint, occurrence=occurrence).json()["preview"]
        reschedule_occurrence(occurrence=occurrence, start_at=start + timedelta(days=1),
                              end_at=start + timedelta(days=1, hours=1), timezone="Africa/Lubumbashi")
        self.assertEqual(self.confirm(endpoint, preview).status_code, 409)
        self.assertFalse(Access.objects.exists())


    def test_grant_does_not_reveal_a_previously_private_name(self):
        self.recipient.first_name = "NomPrivePP08"
        self.recipient.save(update_fields=["first_name"])
        ProfileVisibilityPolicy.objects.create(owner=self.recipient,
                                              target_kind=ProfileVisibilityTargetKind.FIELD,
                                              field_key="name")
        self.second.first_name = "NomVisiblePP08"
        self.second.save(update_fields=["first_name"])
        endpoint, _ = self.endpoints()
        search = self.client.get(endpoint, {"q": self.recipient.username})
        self.assertNotContains(search, self.recipient.first_name)
        self.assertEqual(self.client.get(endpoint, {"q": self.recipient.first_name}).json()["candidates"], [])
        preparation = self.prepare(endpoint)
        self.assertNotContains(preparation, self.recipient.first_name)
        response = self.confirm(endpoint, preparation.json()["preview"])
        self.assertEqual(response.status_code, 201)
        self.assertNotContains(response, self.recipient.first_name, status_code=201)
        self.assertEqual(response.json()["access"]["holder_name"], self.recipient.username)
        visible_preview = self.prepare(endpoint, recipient=self.second).json()["preview"]
        visible_response = self.confirm(endpoint, visible_preview)
        self.assertEqual(visible_response.json()["access"]["holder_name"], self.second.first_name)
        collection = self.client.get(reverse("activities_api:personal-managed-accesses"))
        self.assertNotContains(collection, self.recipient.first_name)
        self.assertContains(collection, self.recipient.username)
        self.assertContains(collection, self.second.first_name)
        self.assertNotContains(self.client.get(reverse("activities:personal-managed-accesses")),
                               self.recipient.first_name)
        private_row = next(row for row in collection.json()["data"]["items"]
                           if row["holder_name"] == self.recipient.username)
        self.assertNotContains(self.client.get(private_row["revocation"]["web_url"]),
                               self.recipient.first_name)


    def test_date_only_scope_and_recipient_receipt_are_explicit(self):
        occurrence = create_occurrence(
            activity=self.activity, timezone="Africa/Lubumbashi",
            start_date=date(2027, 1, 6), timing_kind=OccurrenceTimingKind.DATE_ONLY,
            status=OccurrenceStatus.SCHEDULED, label="Date sans horaire",
        )
        endpoint, _ = self.endpoints()
        preview = self.prepare(endpoint, occurrence=occurrence).json()["preview"]
        self.assertEqual(preview["occurrence"], {
            "id": str(occurrence.pk), "label": occurrence.label, "date": "2027-01-06",
            "time": None, "timezone": occurrence.timezone,
        })
        self.assertFalse(Access.objects.exists())
        receipt = self.confirm(endpoint, preview)
        self.assertEqual(receipt.status_code, 201)
        self.assertEqual(receipt.json()["recipient_identifier"], self.recipient.username)
        self.assertEqual(receipt.json()["access"]["occurrence"]["date"], "2027-01-06")
        self.assertIsNone(receipt.json()["access"]["occurrence"]["time"])
        self.assertEqual(Access.objects.get().occurrence, occurrence)
