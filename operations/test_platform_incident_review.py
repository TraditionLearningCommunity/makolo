"""F20/F22: operator decisions are bound to the reviewed owner record."""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate

from .incident_services import create_incident
from .models import IncidentCategory, IncidentSeverity, IncidentStatus, OperationsAuditLog


class PlatformIncidentReviewTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="f20-incident-operator", is_staff=False)
        self.other = User.objects.create_user(username="f20-incident-operator-other")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        grant_platform_role(profile=self.other, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.other_client = Client()
        self.other_client.force_login(self.other)
        self.incident = create_incident(actor=self.operator, title="Assistance F20 synthétique", category=IncidentCategory.SUPPORT,
            severity=IncidentSeverity.MEDIUM, description="Situation synthétique de qualification.")
        self.detail = reverse("operations:incident-detail", args=[self.incident.pk])
        self.api = reverse("operations_api:incident-detail", args=[self.incident.pk])

    def payload(self, *, version=None, status=IncidentStatus.INVESTIGATING, resolution="", severity=IncidentSeverity.MEDIUM):
        return {"expected_version": version or self.incident.updated_at.isoformat(), "status": status,
                "severity": severity, "assigned_to": "", "resolution": resolution}

    def updates(self):
        return OperationsAuditLog.objects.filter(target_id=str(self.incident.pk), action="incident.updated")

    def test_reviewed_resolution_survives_stale_other_tab_and_requires_fresh_review(self):
        first = self.client.get(self.detail)
        other = self.other_client.get(self.detail)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(other.status_code, 200)
        token = self.incident.updated_at.isoformat()
        self.assertRedirects(self.client.post(self.detail, self.payload(version=token, status=IncidentStatus.RESOLVED,
                            resolution="Résolution réellement enregistrée")), self.detail)
        self.incident.refresh_from_db()
        resolved_at = self.incident.resolved_at
        old_payload = self.payload(version=token, status=IncidentStatus.INVESTIGATING,
                                   resolution="Note concurrente non enregistrée", severity=IncidentSeverity.HIGH)
        rejected = self.other_client.post(self.detail, old_payload)
        self.assertEqual(rejected.status_code, 409)
        self.assertIn("no-store", rejected["Cache-Control"])
        self.assertEqual(rejected.context["incident"].status, IncidentStatus.RESOLVED)
        self.assertEqual(rejected.context["incident"].resolution, "Résolution réellement enregistrée")
        self.assertContains(rejected, "Note concurrente non enregistrée", status_code=409)
        self.assertEqual(rejected.context["form"].initial["expected_version"], self.incident.updated_at.isoformat())
        self.incident.refresh_from_db()
        self.assertEqual(self.incident.status, IncidentStatus.RESOLVED)
        self.assertEqual(self.incident.resolved_at, resolved_at)
        self.assertEqual(self.incident.severity, IncidentSeverity.MEDIUM)
        self.assertEqual(self.updates().count(), 1)
        # The existing owner transition policy allows reopening; a fresh review,
        # not a new status rule, is what makes the second decision legitimate.
        fresh = self.other_client.get(self.detail).context["form"].initial["expected_version"]
        self.assertRedirects(self.other_client.post(self.detail, self.payload(version=fresh,
                             status=IncidentStatus.INVESTIGATING, resolution="Nouvelle décision après lecture")), self.detail)
        self.incident.refresh_from_db()
        self.assertEqual(self.incident.status, IncidentStatus.INVESTIGATING)
        self.assertIsNone(self.incident.resolved_at)
        self.assertIsNotNone(self.incident.acknowledged_at)
        self.assertEqual(self.updates().count(), 2)

    def test_invalid_form_reports_persisted_truth_and_missing_version_is_refused(self):
        rejected = self.client.post(self.detail, self.payload(status=IncidentStatus.RESOLVED, resolution=""))
        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(rejected.context["incident"].status, IncidentStatus.OPEN)
        self.assertEqual(rejected.context["form"]["status"].value(), IncidentStatus.RESOLVED)
        self.assertIn("no-store", rejected["Cache-Control"])
        missing = self.payload()
        del missing["expected_version"]
        self.assertEqual(self.client.post(self.detail, missing).status_code, 400)
        self.incident.refresh_from_db()
        self.assertEqual(self.incident.status, IncidentStatus.OPEN)
        self.assertFalse(self.updates().exists())

    def test_existing_api_update_invalidates_web_review_and_revoked_operator_cannot_write(self):
        token = self.incident.updated_at.isoformat()
        # The existing API remains compatible. Its actual database update is
        # reflected in the Web review version and cannot be silently overwritten.
        response = self.other_client.patch(self.api, data={"status": IncidentStatus.MONITORING}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        stale = self.client.post(self.detail, self.payload(version=token, status=IncidentStatus.RESOLVED,
                                  resolution="Ancienne décision"))
        self.assertEqual(stale.status_code, 409)
        self.incident.refresh_from_db()
        self.assertEqual(self.incident.status, IncidentStatus.MONITORING)
        self.assertEqual(self.updates().count(), 1)
        fresh = self.incident.updated_at.isoformat()
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.detail, self.payload(version=fresh)).status_code, 403)
        self.assertEqual(self.updates().count(), 1)
