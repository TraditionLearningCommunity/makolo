from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role
from organizations.models import Organization

from .models import CRMContact, CRMContactTag, CRMTag, MarketingConsent


class SpaceContactHandoffTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.owner = users.objects.create_user(username="contact-owner")
        self.marketing = users.objects.create_user(username="contact-marketing")
        self.reader = users.objects.create_user(username="contact-reader")
        self.platform = users.objects.create_user(username="contact-platform")
        self.finance = users.objects.create_user(username="contact-finance")
        self.space = Organization.objects.create(name="Atelier contact", created_by=self.owner)
        self.foreign = Organization.objects.create(name="Autre atelier", created_by=self.owner)
        for space in (self.space, self.foreign):
            grant_space_role(profile=self.owner, space=space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        for actor, role in [(self.marketing, SystemRoleCode.MARKETING),
                            (self.reader, SystemRoleCode.ACTIVITY_MANAGER),
                            (self.finance, SystemRoleCode.FINANCE)]:
            grant_space_role(profile=actor, space=self.space, role=role, granted_by=self.owner)
        grant_platform_role(profile=self.platform, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=self.platform)
        self.contact = CRMContact.objects.create(organization=self.space, name="Client à suivre", email="client@example.test")
        self.foreign_contact = CRMContact.objects.create(organization=self.foreign, email="foreign@example.test")
        self.tag = CRMTag.objects.create(organization=self.space, created_by=self.owner, name="Suivi")
        self.other_tag = CRMTag.objects.create(organization=self.foreign, created_by=self.owner, name="Privé")
        self.api = APIClient()
        self.suffix = f"?organization={self.space.pk}&scope=space"
        self.detail = f"/api/v1/crm/contacts/{self.contact.pk}/360/{self.suffix}"
        self.assign = f"/api/v1/crm/contacts/{self.contact.pk}/tags/{self.suffix}"
        self.remove = f"/api/v1/crm/contacts/{self.contact.pk}/tags/{self.tag.pk}/{self.suffix}"
        self.relations = f"/api/v1/organizations/workspaces/{self.space.slug}/relationships/"

    def test_exact_contact_handoff_tagging_remains_owner_and_consent_is_unchanged(self):
        self.api.force_authenticate(self.marketing)
        selected = self.api.get(self.relations, {"kind": "crm_contact", "id": self.contact.pk}).data["selection"]
        self.assertEqual(selected["links"]["owner_api"], self.detail)
        self.assertNotIn("email", selected)
        self.assertNotIn("marketing_consent", selected)
        initial = self.api.get(self.detail)
        self.assertEqual(initial.status_code, 200, initial.data)
        self.assertEqual(initial["Cache-Control"], "private, no-store")
        self.assertFalse(initial.data["financials_visible"])
        self.assertIsNone(initial.data["summary"]["financial"])
        self.assertEqual(initial.data["links"]["assign_tag"], self.assign)
        self.assertEqual([row["id"] for row in initial.data["available_tags"]], [str(self.tag.pk)])
        self.assertEqual(initial.data["assigned_tags"], [])
        for _ in range(2):
            receipt = self.api.post(self.assign, {"tag_id": self.tag.pk}, format="json")
            self.assertEqual(receipt.status_code, 200, receipt.data)
            self.assertTrue(receipt.data["assigned"])
            self.assertEqual(receipt.data["contact"]["id"], str(self.contact.pk))
            self.assertEqual(receipt.data["tag_id"], str(self.tag.pk))
        self.assertEqual(CRMContactTag.objects.filter(contact=self.contact, tag=self.tag).count(), 1)
        tag_link = CRMContactTag.objects.get(contact=self.contact, tag=self.tag)
        self.assertEqual(tag_link.assigned_by, self.marketing)
        reread = self.api.get(self.detail).data
        self.assertEqual(reread["assigned_tags"][0]["remove"], self.remove)
        self.assertEqual(reread["available_tags"], [])
        self.assertEqual(self.api.delete(self.remove).status_code, 204)
        self.assertEqual(self.api.get(self.detail).data["assigned_tags"], [])
        self.contact.refresh_from_db()
        self.assertEqual(self.contact.marketing_consent, MarketingConsent.UNKNOWN)
        self.assertEqual(self.contact.consent_source, "")

    def test_scope_authority_foreign_contact_and_tag_refused(self):
        self.api.force_authenticate(self.reader)
        read = self.api.get(self.detail)
        self.assertEqual(read.status_code, 200, read.data)
        self.assertEqual(read.data["capabilities"], [])
        self.assertEqual(read.data["available_tags"], [])
        self.assertEqual(self.api.post(self.assign, {"tag_id": self.tag.pk}, format="json").status_code, 404)
        self.assertEqual(self.api.delete(self.remove).status_code, 404)
        for actor in (self.platform, self.finance):
            self.api.force_authenticate(actor)
            self.assertEqual(self.api.get(self.detail).status_code, 404)
            self.assertEqual(self.api.post(self.assign, {"tag_id": self.tag.pk}, format="json").status_code, 404)
        # A direct Marketing mandate combined with global platform authority
        # must not accidentally expose the financial dimension in Space context.
        grant_space_role(profile=self.platform, space=self.space, role=SystemRoleCode.MARKETING, granted_by=self.owner)
        self.api.force_authenticate(self.platform)
        scoped = self.api.get(self.detail)
        self.assertEqual(scoped.status_code, 200)
        self.assertFalse(scoped.data["financials_visible"])
        self.assertIn("manage_tags", scoped.data["capabilities"])
        self.api.force_authenticate(self.owner)
        foreign_path = f"/api/v1/crm/contacts/{self.foreign_contact.pk}/tags/{self.suffix}"
        self.assertEqual(self.api.post(foreign_path, {"tag_id": self.other_tag.pk}, format="json").status_code, 404)
        self.assertEqual(self.api.post(self.assign, {"tag_id": self.other_tag.pk}, format="json").status_code, 404)
        self.assertFalse(CRMContactTag.objects.filter(contact=self.contact).exists())

    def test_web_relationship_focus_to_exact_contact_and_return(self):
        self.client.force_login(self.marketing)
        relations = reverse("organizations:space-relationships", kwargs={"slug": self.space.slug})
        detail = reverse("crm:contact-detail", kwargs={"pk": self.contact.pk}) + self.suffix
        focus = self.client.get(relations, {"kind": "crm_contact", "id": self.contact.pk})
        self.assertContains(focus, detail.replace("&", "&amp;"))
        page = self.client.get(detail)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page["Cache-Control"], "private, no-store")
        self.assertContains(page, f"{relations}?kind=crm_contact&amp;id={self.contact.pk}#relation-focus")
        assign = reverse("crm:contact-tag-add", kwargs={"pk": self.contact.pk}) + self.suffix
        self.assertContains(page, assign.replace("&", "&amp;"))
        self.assertEqual(self.client.post(assign, {"tag": self.tag.pk}).url, detail)
        self.assertTrue(CRMContactTag.objects.filter(contact=self.contact, tag=self.tag).exists())
        remove = reverse("crm:contact-tag-remove", kwargs={"pk": self.contact.pk, "tag_id": self.tag.pk}) + self.suffix
        self.assertEqual(self.client.post(remove).url, detail)
        self.assertFalse(CRMContactTag.objects.filter(contact=self.contact).exists())
        self.client.force_login(self.reader)
        self.assertEqual(self.client.post(assign, {"tag": self.tag.pk}).status_code, 404)
        self.client.force_login(self.platform)
        self.assertEqual(self.client.get(detail).status_code, 404)
