"""F09: owner geographic composition of Opportunity revisions, not Geography editing."""
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from geography.models import Place, Zone, ZoneType
from operations.models import OperationsAuditLog
from opportunities.models import OpportunityKind, OpportunityZoneRole
from opportunities.selectors import opportunities_for_zone
from opportunities.services import (
    add_opportunity_zone, create_opportunity, create_opportunity_revision,
    create_opportunity_source, publish_opportunity_revision, remove_opportunity_zone,
)


class PlatformCurationZonesTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.curator = users.objects.create_user(username="f09-zone-curator")
        self.reader = users.objects.create_user(username="f09-zone-reader", is_staff=True)
        self.mandate = grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.zone = Zone.objects.create(name="Zone publique synthétique", country_code="CD", locality="Ville test")
        self.inactive = Zone.objects.create(name="Zone inactive", country_code="CD", is_active=False)
        center = Place.objects.create(name="Centre privé synthétique", latitude=0, longitude=0)
        self.radius = Zone.objects.create(name="Rayon privé synthétique", zone_type=ZoneType.RADIUS, center_place=center, radius_m=1000)
        self.op = create_opportunity(actor=self.curator, kind=OpportunityKind.SCHOLARSHIP)
        self.rev = create_opportunity_revision(opportunity=self.op, actor=self.curator, title="V1", issuer_name="Test")
        self.url = reverse("opportunities:staff-revision-zones", args=[self.op.pk, self.rev.pk])
        self.detail = reverse("platform_web:curation-detail", args=[self.op.pk])
        self.decision = reverse("platform_web:curation-decision", args=[self.op.pk])
        self.public = reverse("opportunities:detail", args=[self.op.pk])
        self.client.force_login(self.curator)

    def payload(self, action, **data):
        page = self.client.get(self.url)
        return {"action": action, "expected_opportunity_version": page.context["version_token"],
                "reason": "Recette synthétique", "confirm": "1", **data}

    def publication(self, rev):
        page = self.client.get(self.detail)
        return {"action": "publish_revision", "expected_state": page.context["opportunity"].publication_status,
                "expected_version": page.context["version_token"], "target_id": rev.pk,
                "target_version": rev.created_at.isoformat(), "reason": "Publication synthétique", "confirm": "1"}

    def test_draft_roles_and_public_effect_only_after_publication(self):
        create_opportunity_source(opportunity=self.op, actor=self.curator, source_type="official",
                                  source_name="Source", url="https://example.test/zones", is_primary=True)
        self.assertContains(self.client.get(self.detail), self.url)
        old = self.publication(self.rev)
        add = self.payload("attach", zone_id=self.zone.pk, role=OpportunityZoneRole.LOCATION)
        self.assertRedirects(self.client.post(self.url, add), self.url)
        self.assertEqual(self.client.post(self.url, add).status_code, 409)
        self.assertEqual(self.client.post(self.decision, old).status_code, 409)
        self.assertNotIn(self.op, opportunities_for_zone(self.zone, role=OpportunityZoneRole.LOCATION))
        self.assertEqual(self.client.get(self.public).status_code, 404)
        other = self.payload("attach", zone_id=self.zone.pk, role=OpportunityZoneRole.ELIGIBILITY)
        self.assertRedirects(self.client.post(self.url, other), self.url)
        self.assertEqual(self.rev.zones.count(), 2)
        self.assertEqual(self.client.post(self.url, self.payload("attach", zone_id=self.zone.pk, role="location")).status_code, 409)
        location = self.rev.zones.get(role="location")
        remove = self.payload("remove", relation_id=location.pk)
        self.assertRedirects(self.client.post(self.url, remove), self.url)
        self.assertEqual(self.client.post(self.url, remove).status_code, 404)
        self.assertTrue(Zone.objects.filter(pk=self.zone.pk).exists())
        self.assertRedirects(self.client.post(self.decision, self.publication(self.rev)), self.detail)
        self.assertIn(self.op, opportunities_for_zone(self.zone, role=OpportunityZoneRole.ELIGIBILITY))
        self.assertNotIn(self.op, opportunities_for_zone(self.zone, role=OpportunityZoneRole.LOCATION))
        self.client.force_login(self.reader)
        response = self.client.get(self.public)
        self.assertContains(response, self.zone.name)
        self.assertContains(response, "Éligibilité")
        self.client.force_login(self.curator)
        self.assertNotContains(self.client.get(self.url), "Retirer le rattachement")
        self.assertEqual(self.client.post(self.url, self.payload("remove", relation_id=self.rev.zones.get().pk)).status_code, 409)
        self.assertEqual(OperationsAuditLog.objects.filter(action="platform.opportunity.zone_attach", target_id=str(self.op.pk)).count(), 2)
        self.assertEqual(OperationsAuditLog.objects.filter(action="platform.opportunity.zone_remove", target_id=str(self.op.pk)).count(), 1)

    def test_later_revision_changes_public_geography_without_rewriting_history(self):
        create_opportunity_source(opportunity=self.op, actor=self.curator, source_type="official",
                                  source_name="Source", url="https://example.test/zone-v2", is_primary=True)
        self.assertRedirects(self.client.post(self.url, self.payload("attach", zone_id=self.zone.pk, role="eligibility")), self.url)
        self.assertRedirects(self.client.post(self.decision, self.publication(self.rev)), self.detail)
        second = create_opportunity_revision(opportunity=self.op, actor=self.curator, title="V2", issuer_name="Test")
        second_zone = Zone.objects.create(name="Autre territoire", country_code="CD")
        old_url = self.url
        self.url = reverse("opportunities:staff-revision-zones", args=[self.op.pk, second.pk])
        self.assertRedirects(self.client.post(self.url, self.payload("attach", zone_id=second_zone.pk, role="location")), self.url)
        self.assertIn(self.op, opportunities_for_zone(self.zone, role="eligibility"))
        self.assertNotIn(self.op, opportunities_for_zone(second_zone, role="location"))
        self.assertRedirects(self.client.post(self.decision, self.publication(second)), self.detail)
        self.assertNotIn(self.op, opportunities_for_zone(self.zone, role="eligibility"))
        self.assertIn(self.op, opportunities_for_zone(second_zone, role="location"))
        self.assertContains(self.client.get(old_url), self.zone.name)
        self.assertEqual(self.rev.zones.get().zone_id, self.zone.pk)
        self.assertFalse(self.rev.zones.filter(zone=second_zone).exists())

    def test_catalogue_bounded_private_historical_radius_and_no_authority_extension(self):
        add_opportunity_zone(revision=self.rev, zone=self.radius, role=OpportunityZoneRole.LOCATION, actor=self.curator)
        for i in range(26):
            Zone.objects.create(name=f"Catalogue test {i:02d}", country_code="CD")
        first = self.client.get(self.url, {"q": "Catalogue test"})
        second = self.client.get(self.url, {"q": "Catalogue test", "catalogue_page": 2})
        self.assertIn("no-store", first["Cache-Control"])
        self.assertEqual(len(first.context["catalogue_page"]), 25)
        self.assertEqual(len(second.context["catalogue_page"]), 1)
        self.assertNotContains(first, self.radius.name)
        self.assertNotContains(first, "Centre privé synthétique")
        self.assertContains(first, "Zone non administrative")
        self.assertNotContains(first, self.inactive.name)
        self.assertEqual(self.client.post(self.url, self.payload("attach", zone_id=self.radius.pk, role="location")).status_code, 404)
        self.assertEqual(self.client.post(self.url, self.payload("attach", zone_id=self.inactive.pk, role="location")).status_code, 404)
        self.assertEqual(self.client.post(self.url, self.payload("remove", relation_id=self.rev.zones.get().pk)).status_code, 404)
        self.assertEqual(self.rev.zones.count(), 1)
        own_payload = self.payload("attach", zone_id=self.zone.pk, role="location")
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, own_payload).status_code, 403)
        revoke_mandate(mandate=self.mandate)
        self.client.force_login(self.curator)
        self.assertEqual(self.client.post(self.url, own_payload).status_code, 403)
        with self.assertRaises(PermissionDenied):
            add_opportunity_zone(revision=self.rev, zone=self.zone, role="location", actor=self.curator)

    def test_reject_wrong_parent_and_revalidate_zone_at_owner(self):
        foreign = create_opportunity(actor=self.curator, kind=OpportunityKind.SCHOLARSHIP)
        foreign_rev = create_opportunity_revision(opportunity=foreign, actor=self.curator, title="Autre", issuer_name="Test")
        relation = add_opportunity_zone(revision=foreign_rev, zone=self.zone, role="eligibility", actor=self.curator)
        self.assertEqual(self.client.post(self.url, self.payload("remove", relation_id=relation.pk)).status_code, 404)
        self.op.refresh_from_db()
        expected = self.op.updated_at.isoformat()
        self.zone.is_active = False
        self.zone.save()
        with self.assertRaises(ValidationError):
            add_opportunity_zone(revision=self.rev, zone=self.zone, role="location", actor=self.curator,
                                 expected_opportunity_version=expected)
        with self.assertRaises(ValidationError):
            remove_opportunity_zone(revision=self.rev, relation=relation, actor=self.curator,
                                    expected_opportunity_version=expected)
        self.assertFalse(self.rev.zones.exists())
        self.assertTrue(foreign_rev.zones.filter(pk=relation.pk).exists())
