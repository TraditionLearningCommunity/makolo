from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activities.services import create_activity, create_occurrence
from authorization.constants import SystemRoleCode
from authorization.models import RolePermission
from authorization.services import grant_activity_role, revoke_mandate
from capacity.models import CapacityReservation
from organizations.models import Organization
from activities.models import Activity, OccurrenceTimingKind
from payments.models import Payment

from .models import Access, AccessCredential, AccessStatus, AccessUse, CredentialStatus
from .services import issue_access
from domain_events.contracts import DomainEventType
from domain_events.models import DomainEventOutbox


class PersonalManagedAccessTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="pp08-owner", email="owner@example.test")
        self.holder = User.objects.create_user(username="pp08-holder", email="holder@example.test")
        self.agent = User.objects.create_user(username="pp08-agent", email="agent@example.test")
        self.other = User.objects.create_user(username="pp08-other", email="other@example.test")
        self.activity = create_activity(created_by=self.owner, owner_profile=self.owner, title="Activité personnelle PP08")
        foreign = create_activity(created_by=self.other, owner_profile=self.other, title="Activité étrangère")
        space = Organization.objects.create(created_by=self.owner, name="Space distinct")
        space_activity = Activity.objects.create(created_by=self.owner, space=space, title="Activité collective")
        grant_activity_role(profile=self.agent, activity=space_activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        self.valid = issue_access(beneficiary=self.holder, activity=self.activity, create_credential=False)
        self.revoked = issue_access(beneficiary=self.holder, activity=self.activity, status=AccessStatus.REVOKED, create_credential=False)
        self.foreign = issue_access(beneficiary=self.holder, activity=foreign, create_credential=False)
        self.collective = issue_access(beneficiary=self.holder, activity=space_activity, create_credential=False)
        self.api = reverse("activities_api:personal-managed-accesses")
        self.web = reverse("activities:personal-managed-accesses")

    def assert_unchanged(self):
        self.assertEqual(Access.objects.count(), 4)
        self.valid.refresh_from_db()
        self.assertEqual(self.valid.status, AccessStatus.VALID)
        self.assertEqual(AccessCredential.objects.count(), 0)
        self.assertEqual(AccessUse.objects.count(), 0)
        self.assertEqual(CapacityReservation.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)

    def test_owner_api_and_web_only_existing_rights(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("activities_api:personal")).json()["data"]["links"]["managed_accesses"], self.api)
        response = self.client.get(self.api)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        rows = response.json()["data"]["items"]
        self.assertEqual({row["id"] for row in rows}, {str(self.valid.pk), str(self.revoked.pk)})
        base_fields = {"id","status","status_label","activity","occurrence","holder_name","valid_from","valid_until","single_use"}
        self.assertEqual(set(rows[0]) - {"revocation"}, base_fields)
        self.assertNotContains(response, self.holder.email)
        self.assertEqual(self.client.get(self.api, {"state":"revoked"}).json()["data"]["items"][0]["id"], str(self.revoked.pk))
        self.assertEqual(self.client.get(self.api, {"limit":1}).json()["data"]["page"]["has_more"], True)
        self.assertContains(self.client.get(reverse("activities:personal")), self.web)
        page = self.client.get(self.web)
        self.assertContains(page, self.holder.username)
        self.assertNotContains(page, self.holder.email)
        self.assertNotContains(page, self.foreign.activity.title)
        self.assertNotContains(page, self.collective.activity.title)
        self.assertEqual(self.client.post(self.api, {}).status_code, 405)
        self.assertEqual(self.client.post(self.web, {}).status_code, 405)
        self.assert_unchanged()

    def test_holder_and_scanner_do_not_gain_operator_read(self):
        grant_activity_role(profile=self.holder, activity=self.activity, role=SystemRoleCode.ACTIVITY_SCANNER, granted_by=self.owner)
        self.client.force_login(self.holder)
        self.assertEqual(self.client.get(self.api).json()["data"]["items"], [])
        self.assertNotIn("managed_accesses",self.client.get(reverse("activities_api:personal")).json()["data"]["links"])
        self.assertNotContains(self.client.get(self.web), self.activity.title)
        self.assert_unchanged()

    def test_view_only_mandate_revocation_and_space_exclusion(self):
        mandate=grant_activity_role(profile=self.agent, activity=self.activity, role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        RolePermission.objects.filter(role=mandate.role,permission__code="activity.access.manage").delete()
        self.client.force_login(self.agent)
        rows=self.client.get(self.api).json()["data"]["items"]
        self.assertEqual({r["id"] for r in rows}, {str(self.valid.pk),str(self.revoked.pk)})
        self.assertContains(self.client.get(self.web), self.activity.title)
        revoke_mandate(mandate=mandate,actor=self.owner)
        self.assertEqual(self.client.get(self.api).json()["data"]["items"], [])
        self.assertNotIn("managed_accesses",self.client.get(reverse("activities_api:personal")).json()["data"]["links"])
        self.assertNotContains(self.client.get(self.web),self.activity.title)
        self.assert_unchanged()


    def test_owner_revoke_existing_access_with_explicit_confirmation(self):
        occurrence = create_occurrence(
            activity=self.activity, timezone="Africa/Lubumbashi", start_date=date(2027, 1, 3),
            timing_kind=OccurrenceTimingKind.DATE_ONLY, label="Date sans heure PP08",
        )
        active = issue_access(beneficiary=self.holder, activity=self.activity,
                              occurrence=occurrence, create_credential=True)
        credential = active.credentials.get()
        self.client.force_login(self.owner)
        rows = self.client.get(self.api).json()["data"]["items"]
        row = next(item for item in rows if item["id"] == str(active.pk))
        self.assertIn("revocation", row)
        action = row["revocation"]
        self.assertEqual(row["occurrence"], {
            "id": str(occurrence.pk), "start_at": None, "date": "2027-01-03",
            "time": None, "timezone": "Africa/Lubumbashi", "label": occurrence.label,
        })
        self.assertNotIn("revocation", next(item for item in rows if item["id"] == str(self.revoked.pk)))
        self.assertContains(self.client.get(self.web), action["web_url"])
        confirmation = self.client.get(action["web_url"])
        self.assertContains(confirmation, self.activity.title)
        self.assertContains(confirmation, self.holder.username)
        self.assertContains(confirmation, occurrence.label)
        self.assertEqual(confirmation.context["item"]["display_occurrence_date"], occurrence.start_date)
        self.assertIsNone(confirmation.context["item"]["display_occurrence_time"])
        self.assertIn("no-store", confirmation["Cache-Control"])
        self.assertEqual(self.client.post(action["api_url"], {"expected_version": action["expected_version"]},
                                          content_type="application/json").status_code, 400)
        active.refresh_from_db()
        self.assertEqual(active.status, AccessStatus.VALID)
        result = self.client.post(action["api_url"], {
            "expected_version": action["expected_version"], "confirmed": True,
        }, content_type="application/json")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result["Cache-Control"], "private, no-store")
        active.refresh_from_db()
        credential.refresh_from_db()
        self.assertEqual(active.status, AccessStatus.REVOKED)
        self.assertEqual(credential.status, CredentialStatus.REVOKED)
        self.assertEqual(result.json()["status"], AccessStatus.REVOKED)
        self.assertNotIn("revocation", result.json())
        self.assertEqual(self.client.post(action["api_url"], {
            "expected_version": action["expected_version"], "confirmed": True,
        }, content_type="application/json").status_code, 409)
        self.assertEqual(DomainEventOutbox.objects.filter(
            source_id=str(active.pk), event_type=DomainEventType.ACCESS_REVOKED,
        ).count(), 1)
        self.assertEqual(AccessUse.objects.count(), 0)
        self.assertEqual(CapacityReservation.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(Access.objects.count(), 5)

    def test_web_confirmation_respects_read_only_and_revoked_mandate(self):
        mandate = grant_activity_role(profile=self.agent, activity=self.activity,
                                      role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        self.client.force_login(self.agent)
        action = next(item for item in self.client.get(self.api).json()["data"]["items"]
                      if item["id"] == str(self.valid.pk))["revocation"]
        self.assertContains(self.client.get(action["web_url"]), self.holder.username)
        RolePermission.objects.filter(role=mandate.role, permission__code="activity.access.manage").delete()
        items = self.client.get(self.api).json()["data"]["items"]
        self.assertTrue(items)
        self.assertTrue(all("revocation" not in item for item in items))
        self.assertEqual(self.client.get(action["web_url"]).status_code, 403)
        self.assertEqual(self.client.post(action["api_url"], {
            "expected_version": action["expected_version"], "confirmed": True,
        }, content_type="application/json").status_code, 403)
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.client.get(self.api).json()["data"]["items"], [])
        self.assertEqual(self.client.post(action["web_url"], {
            "expected_version": action["expected_version"], "confirmed": "on",
        }).status_code, 404)
        self.assert_unchanged()

    def test_terminal_right_and_expired_window_have_no_revocation_command(self):
        used = issue_access(beneficiary=self.holder, activity=self.activity,
                            status=AccessStatus.USED, create_credential=False)
        expired_window = issue_access(
            beneficiary=self.holder, activity=self.activity,
            valid_from=timezone.now() - timedelta(days=2),
            valid_until=timezone.now() - timedelta(days=1), status=AccessStatus.PENDING,
            create_credential=False,
        )
        self.client.force_login(self.owner)
        rows = self.client.get(self.api).json()["data"]["items"]
        for access in (used, expired_window, self.revoked):
            self.assertNotIn("revocation", next(item for item in rows if item["id"] == str(access.pk)))
        used.refresh_from_db()
        expired_window.refresh_from_db()
        self.assertEqual(used.status, AccessStatus.USED)
        self.assertEqual(expired_window.status, AccessStatus.PENDING)

    def test_web_confirmation_rejects_an_old_version_and_preserves_terminal_right(self):
        self.client.force_login(self.owner)
        row = next(item for item in self.client.get(self.api).json()["data"]["items"]
                   if item["id"] == str(self.valid.pk))
        action = row["revocation"]
        self.valid.save(update_fields=["updated_at"])
        stale = self.client.post(action["web_url"], {
            "expected_version": action["expected_version"], "confirmed": "on",
        })
        self.assertEqual(stale.status_code, 409)
        self.assert_unchanged()
        current = next(item for item in self.client.get(self.api).json()["data"]["items"]
                       if item["id"] == str(self.valid.pk))["revocation"]
        response = self.client.post(current["web_url"], {
            "expected_version": current["expected_version"], "confirmed": "on",
        })
        self.assertRedirects(response, self.web)
        self.valid.refresh_from_db()
        self.assertEqual(self.valid.status, AccessStatus.REVOKED)
        self.assertEqual(Access.objects.count(), 4)
        self.assertEqual(AccessUse.objects.count(), 0)
        self.assertEqual(CapacityReservation.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)


    def test_observed_confirmation_belongs_to_current_authorized_profile(self):
        grant_activity_role(profile=self.agent, activity=self.activity,
                            role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner)
        self.client.force_login(self.owner)
        owner_action = next(item for item in self.client.get(self.api).json()["data"]["items"]
                            if item["id"] == str(self.valid.pk))["revocation"]
        self.client.force_login(self.agent)
        agent_action = next(item for item in self.client.get(self.api).json()["data"]["items"]
                            if item["id"] == str(self.valid.pk))["revocation"]
        self.assertNotEqual(owner_action["expected_version"], agent_action["expected_version"])
        stale = self.client.post(owner_action["api_url"], {
            "expected_version": owner_action["expected_version"], "confirmed": True,
        }, content_type="application/json")
        self.assertEqual(stale.status_code, 409)
        self.assert_unchanged()
        self.assertContains(self.client.get(agent_action["web_url"]), self.holder.username)
        result = self.client.post(agent_action["api_url"], {
            "expected_version": agent_action["expected_version"], "confirmed": True,
        }, content_type="application/json")
        self.assertEqual(result.status_code, 200)
        self.valid.refresh_from_db()
        self.assertEqual(self.valid.status, AccessStatus.REVOKED)
        self.assertEqual(DomainEventOutbox.objects.filter(
            source_id=str(self.valid.pk), event_type=DomainEventType.ACCESS_REVOKED,
        ).count(), 1)


    def test_exact_occurrence_projection_keeps_owner_local_date_time_and_label(self):
        from datetime import time
        occurrence = create_occurrence(
            activity=self.activity, timezone="Africa/Lubumbashi",
            start_date=date(2027, 1, 5), start_time=time(14, 30, 15),
            timing_kind=OccurrenceTimingKind.EXACT, label="Session locale",
        )
        active = issue_access(beneficiary=self.holder, activity=self.activity,
                              occurrence=occurrence, create_credential=False)
        self.client.force_login(self.owner)
        row = next(item for item in self.client.get(self.api).json()["data"]["items"]
                   if item["id"] == str(active.pk))
        self.assertEqual(row["occurrence"]["date"], "2027-01-05")
        self.assertEqual(row["occurrence"]["time"], "14:30:15")
        self.assertEqual(row["occurrence"]["timezone"], "Africa/Lubumbashi")
        self.assertEqual(row["occurrence"]["label"], "Session locale")
        self.assertIsNotNone(row["occurrence"]["start_at"])
