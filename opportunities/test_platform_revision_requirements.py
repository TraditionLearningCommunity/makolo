"""Owner revision condition workshop and its real public consequence."""
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from opportunities.models import OpportunityPublicationStatus
from opportunities.services import (
    add_requirement, create_opportunity, create_opportunity_revision, create_opportunity_source,
    merge_opportunities, remove_requirement, update_requirement,
)


class OpportunityRevisionRequirementsTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.curator = User.objects.create_user(username="requirements-curator")
        self.mandate = grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.member = User.objects.create_user(username="requirements-member")
        self.client.force_login(self.curator)
        self.visitor = Client()
        self.op, self.revision = self.make_draft("Fixture opportunity")
        self.route = self.requirements_url(self.op, self.revision)
        self.detail = reverse("platform_web:curation-detail", args=[self.op.pk])
        self.public = reverse("opportunities:detail", args=[self.op.pk])

    def make_draft(self, title):
        op = create_opportunity(actor=self.curator, kind="scholarship")
        revision = create_opportunity_revision(opportunity=op, actor=self.curator, title=title, issuer_name="Fixture issuer")
        create_opportunity_source(opportunity=op, actor=self.curator, source_type="official",
            source_name="Fixture source", url="https://example.test/conditions", is_primary=True)
        return op, revision

    def requirements_url(self, op, revision, requirement=None):
        args = [op.pk, revision.pk]
        if requirement is not None:
            return reverse("opportunities:staff-revision-requirement-edit", args=[*args, requirement.pk])
        return reverse("opportunities:staff-revision-requirements", args=args)

    def payload(self, route, *, title="Condition fixture", mandatory=True, position=0):
        review = self.client.get(route)
        self.assertEqual(review.status_code, 200)
        payload = {
            "action": "save", "kind": "document", "title": title, "description": "Précision fictive",
            "position": position, "expected_opportunity_version": review.context["opportunity"].updated_at.isoformat(),
        }
        if mandatory:
            payload["is_mandatory"] = "on"
        selected = review.context["selected"]
        if selected is not None:
            payload["expected_requirement_version"] = selected.updated_at.isoformat()
        return payload

    def publication_payload(self, revision):
        detail = self.client.get(self.detail)
        return {
            "action": "publish_revision", "expected_state": detail.context["opportunity"].publication_status,
            "expected_version": detail.context["version_token"], "target_id": revision.pk,
            "target_version": revision.created_at.isoformat(), "reason": "Publication synthétique revue", "confirm": "1",
        }

    def test_create_edit_remove_and_publish_reviewed_conditions_then_preserve_history(self):
        self.assertContains(self.client.get(self.detail), self.route)
        owner_editor = self.client.get(reverse("opportunities:staff-detail", args=[self.op.pk]))
        self.assertContains(owner_editor, self.route)
        self.assertContains(owner_editor, self.detail + "#revisions")
        self.assertNotContains(owner_editor, reverse("opportunities:staff-revision-publish", args=[self.op.pk, self.revision.pk]))
        review = self.client.get(self.route)
        self.assertIn("no-store", review["Cache-Control"])
        self.assertContains(review, 'hx-history="false"')
        self.assertEqual(self.visitor.get(self.public).status_code, 404)
        old_publication = self.publication_payload(self.revision)
        first = self.payload(self.route, title="Ancien intitulé")
        self.assertEqual(self.client.post(self.route, first).status_code, 302)
        self.assertEqual(self.client.post(self.route, first).status_code, 409)
        condition = self.revision.requirements.get()
        edit = self.requirements_url(self.op, self.revision, condition)
        self.assertEqual(self.client.post(edit, self.payload(edit, title="Diplôme demandé")).status_code, 302)
        condition.refresh_from_db()
        self.assertEqual(condition.title, "Diplôme demandé")
        self.assertEqual(self.client.post(self.route, self.payload(self.route, title="Expérience appréciée", mandatory=False, position=1)).status_code, 302)
        self.client.post(self.route, self.payload(self.route, title="À retirer", position=2))
        discarded = self.revision.requirements.get(title="À retirer")
        discard_url = self.requirements_url(self.op, self.revision, discarded)
        discard = self.payload(discard_url)
        discard["action"] = "remove"
        self.assertEqual(self.client.post(discard_url, discard).status_code, 400)
        self.assertEqual(self.client.post(discard_url, {**discard, "confirmed": "yes"}).status_code, 302)
        self.assertEqual(self.revision.requirements.count(), 2)
        publish_url = reverse("platform_web:curation-decision", args=[self.op.pk])
        self.assertEqual(self.client.post(publish_url, old_publication).status_code, 409)
        self.assertEqual(self.visitor.get(self.public).status_code, 404)
        self.assertEqual(self.client.post(publish_url, self.publication_payload(self.revision)).status_code, 302)
        page = self.visitor.get(self.public)
        self.assertEqual(page.context["revision"].pk, self.revision.pk)
        self.assertContains(page, "Diplôme demandé")
        self.assertContains(page, "Expérience appréciée")
        self.assertContains(page, "Obligatoire")
        self.assertContains(page, "Facultatif")
        self.assertNotContains(page, "À retirer")
        self.assertNotContains(page, "Ancien intitulé")
        read_only = self.client.get(self.route)
        self.assertContains(read_only, "Ces conditions ne peuvent plus être modifiées")
        self.assertNotContains(read_only, "Enregistrer la condition")
        self.assertEqual(self.client.post(edit, self.payload(edit, title="Altération")).status_code, 409)
        condition.refresh_from_db()
        self.assertEqual(condition.title, "Diplôme demandé")

        second = create_opportunity_revision(opportunity=self.op, actor=self.curator, title="Fixture revised", issuer_name="Fixture issuer")
        route = self.requirements_url(self.op, second)
        self.client.post(route, self.payload(route, title="Nouvelle pièce demandée"))
        self.assertContains(self.visitor.get(self.public), "Diplôme demandé")
        self.assertNotContains(self.visitor.get(self.public), "Nouvelle pièce demandée")
        self.assertEqual(self.client.post(publish_url, self.publication_payload(second)).status_code, 302)
        page = self.visitor.get(self.public)
        self.assertContains(page, "Nouvelle pièce demandée")
        self.assertNotContains(page, "Diplôme demandé")
        self.assertEqual(self.revision.requirements.count(), 2)
        self.assertEqual(page.context["revision"].pk, second.pk)

    def test_scoped_stale_tokens_and_revocation_and_owner_authority(self):
        self.client.post(self.route, self.payload(self.route))
        requirement = self.revision.requirements.get()
        edit = self.requirements_url(self.op, self.revision, requirement)
        stale = self.payload(edit, title="Modification obsolète")
        self.client.post(edit, self.payload(edit, title="Modification revue"))
        self.assertEqual(self.client.post(edit, stale).status_code, 409)
        requirement.refresh_from_db()
        self.assertEqual(requirement.title, "Modification revue")
        other, revision = self.make_draft("Autre fixture")
        self.assertEqual(self.client.get(self.requirements_url(other, self.revision)).status_code, 404)
        self.assertEqual(self.client.get(self.requirements_url(other, revision, requirement)).status_code, 404)
        with self.assertRaises(ValidationError):
            remove_requirement(revision=revision, requirement=requirement, actor=self.curator,
                expected_opportunity_version=other.updated_at.isoformat(),
                expected_requirement_version=requirement.updated_at.isoformat())
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(self.route).status_code, 403)
        self.assertEqual(self.client.post(edit, stale).status_code, 403)
        self.client.force_login(self.curator)
        merge_opportunities(canonical=other, duplicate=self.op, actor=self.curator)
        self.assertNotContains(self.client.get(self.route), "Enregistrer la condition")
        self.assertEqual(self.client.post(edit, self.payload(edit, title="Après fusion")).status_code, 409)
        RolePermission.objects.filter(role=self.mandate.role, permission__code=PermissionCode.OPPORTUNITIES_MANAGE).delete()
        self.assertEqual(self.client.get(self.detail).status_code, 200)
        self.assertNotContains(self.client.get(self.detail), self.route)
        self.assertEqual(self.client.get(self.route).status_code, 403)
        with self.assertRaises(PermissionDenied):
            add_requirement(revision=self.revision, actor=self.curator, kind="other", title="Interdite")
        revoke_mandate(mandate=self.mandate, actor=self.curator)
        self.assertEqual(self.client.post(edit, stale).status_code, 403)
        self.assertEqual(self.revision.requirements.count(), 1)
