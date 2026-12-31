"""An authorized exact target journal extends only the established control trail."""
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from core.platform_audit_projection import PAGE_SIZE
from events.models import Event, EventStatus, EventVisibility
from operations.models import OperationsAuditLog
from organizations.models import Organization


class PlatformAuditTargetHistoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.operator = users.objects.create_user(username="control-operator", first_name="Aline", last_name="Recette")
        cls.other_operator = users.objects.create_user(username="control-other-operator")
        cls.staff = users.objects.create_user(username="control-staff-only", is_staff=True)
        cls.curator = users.objects.create_user(username="control-curator")
        cls.mandate = grant_platform_role(profile=cls.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        grant_platform_role(profile=cls.other_operator, role=SystemRoleCode.PLATFORM_ADMIN)
        grant_platform_role(profile=cls.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        cls.space = Organization.objects.create(name="Nom actuel de la coopérative", slug="audit-control", created_by=cls.operator)
        cls.other_space = Organization.objects.create(name="Autre organisation", slug="audit-other", created_by=cls.operator)
        cls.event = Event.objects.create(
            organizer=cls.operator, title="Rencontre actuelle",
            status=EventStatus.PUBLISHED, visibility=EventVisibility.PUBLIC,
            start_at=timezone.now() + timedelta(days=1),
            end_at=timezone.now() + timedelta(days=1, hours=1),
        )
        cls.audit_url = reverse("platform_web:audit")
        cls.instant = timezone.now() - timedelta(days=1)
        rows = OperationsAuditLog.objects.bulk_create([
            OperationsAuditLog(
                actor=cls.operator, target_type="organization", target_id=str(cls.space.pk),
                action="platform.space_lifecycle_decision" if i % 2 else "organization.lifecycle_changed",
                summary=f"Trace historique {i}",
                before={"lifecycle": "active", "private": "private-before-marker"},
                after={"lifecycle": "suspended", "private": "private-after-marker"},
                metadata={"reason": "Contrôle synthétique", "private": "private-metadata-marker"},
            )
            for i in range(PAGE_SIZE + 3)
        ])
        # Identical timestamps stress the strict immutable UUID tie-breaker;
        # we do not infer correlation from a shared time or a title.
        OperationsAuditLog.objects.filter(pk__in=[row.pk for row in rows]).update(created_at=cls.instant)
        cls.expected = {row.summary for row in rows}
        OperationsAuditLog.objects.create(
            actor=cls.operator, target_type="organization", target_id=str(cls.space.pk),
            action="organization.ownership_transferred", summary="Trace propriétaire hors contrôle",
            after={"new_owner_profile_id": "private-ownership-reference"},
        )
        OperationsAuditLog.objects.create(
            actor=cls.operator, target_type="organization", target_id=str(cls.other_space.pk),
            action="organization.lifecycle_changed", summary="Autre cible exclue",
        )
        OperationsAuditLog.objects.create(
            actor=cls.operator, target_type="event", target_id=str(cls.event.pk),
            action="event.moderation.private", summary="Ancien nom historique de la rencontre",
            before={"status":"published", "visibility":"public"},
            after={"status":"published", "visibility":"private"},
            metadata={"reason": "Décision historique"},
        )

    def _target(self, space=None):
        return {"target_type":"organization", "target_id":str((space or self.space).pk)}

    def test_exact_history_reached_from_investigation_and_bounded_pages(self):
        self.client.force_login(self.operator)
        detail = self.client.get(reverse("platform_web:investigation-space", args=[self.space.pk]))
        self.assertContains(detail, "Consulter l’historique des interventions de contrôle")
        self.assertContains(detail, f"target_type=organization&amp;target_id={self.space.pk}")

        total = OperationsAuditLog.objects.count()
        first = self.client.get(self.audit_url, self._target())
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.headers["Cache-Control"], "private, no-store")
        self.assertEqual(first.context["audit_page_count"], PAGE_SIZE)
        self.assertEqual(first.context["audit_page_oldest"], self.instant)
        self.assertEqual(first.context["audit_page_newest"], self.instant)
        self.assertContains(first, self.space.name)
        self.assertContains(first, "Nom actuel de la cible")
        self.assertContains(first, "Situation : Actif → Suspendu")
        self.assertContains(first, "Voir les traces antérieures")
        for marker in ("Trace propriétaire hors contrôle", "Autre cible exclue",
                       "private-before-marker", "private-after-marker", "private-metadata-marker",
                       "private-ownership-reference", "Ancien nom historique de la rencontre"):
            self.assertNotContains(first, marker)

        visible_first = {row["summary"] for row in first.context["audit_rows"]}
        cursor_url = first.context["audit_next_url"]
        last = self.client.get(cursor_url)
        self.assertEqual(last.status_code, 200)
        self.assertEqual(last.context["audit_page_count"], 3)
        visible_last = {row["summary"] for row in last.context["audit_rows"]}
        self.assertFalse(visible_first & visible_last)
        self.assertEqual(visible_first | visible_last, self.expected)
        self.assertContains(last, "Fin des traces de contrôle disponibles")
        self.assertNotContains(last, "Voir les traces antérieures")
        self.assertEqual(OperationsAuditLog.objects.count(), total)

    def test_current_authority_and_cursor_binding(self):
        self.client.force_login(self.operator)
        first = self.client.get(self.audit_url, self._target())
        cursor_url = first.context["audit_next_url"]
        token = parse_qs(urlsplit(cursor_url).query)["before"][0]
        self.assertEqual(self.client.get(self.audit_url, {
            **self._target(self.other_space), "before": token,
        }).status_code, 400)
        self.assertEqual(self.client.get(self.audit_url, {"before": token}).status_code, 400)
        for user in (self.staff, self.curator):
            self.client.force_login(user)
            response = self.client.get(cursor_url)
            self.assertEqual(response.status_code, 403)
            self.assertNotContains(response, self.space.name, status_code=403)
        self.client.force_login(self.other_operator)
        self.assertEqual(self.client.get(cursor_url).status_code, 400)
        self.client.force_login(self.operator)
        revoke_mandate(mandate=self.mandate, actor=self.other_operator)
        self.assertEqual(self.client.get(cursor_url).status_code, 403)

    def test_event_name_is_current_and_other_target_excluded(self):
        self.client.force_login(self.operator)
        response = self.client.get(self.audit_url, {
            "target_type": "event", "target_id": str(self.event.pk),
        })
        self.assertContains(response, self.event.title)
        self.assertContains(response, "Ancien nom historique de la rencontre")
        self.assertContains(response, "Visibilité")
        self.assertContains(response, "Nom actuel de la cible")
        self.assertNotContains(response, "Trace historique 0")
        self.assertEqual(response.context["audit_page_count"], 1)
        self.assertEqual(response.context["audit_investigation_url"], reverse(
            "platform_web:investigation-event", args=[self.event.pk],
        ))

    def test_default_journal_remains_bounded_and_unknown_criteria_do_not_expand(self):
        self.client.force_login(self.operator)
        response = self.client.get(self.audit_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["audit_page_count"], PAGE_SIZE)
        self.assertTrue(response.context["audit_more"])
        self.assertNotContains(response, "Voir les traces antérieures")
        self.assertContains(response, "60 dernières traces disponibles")
        self.assertEqual(self.client.get(self.audit_url, {"target_type":"profile","target_id":str(self.operator.pk)}).status_code, 400)
        self.assertEqual(self.client.get(self.audit_url, {"target_type":"organization","target_id":"not-a-uuid"}).status_code, 400)
