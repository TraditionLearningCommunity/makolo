from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from activities.services import create_activity
from authorization.constants import SystemRoleCode
from authorization.models import RolePermission
from authorization.services import grant_activity_role, revoke_mandate
from capacity.models import CapacityReservation
from organizations.models import Organization
from activities.models import Activity
from payments.models import Payment

from .models import Access, AccessCredential, AccessStatus, AccessUse
from .services import issue_access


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
        self.assertEqual(set(rows[0]), {"id","status","status_label","activity","occurrence","holder_name","valid_from","valid_until","single_use"})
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
