"""Curation workbench vertical contract using only synthetic owner records."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from opportunities.models import Opportunity, OpportunityKind, OpportunityPublicationStatus
from opportunities.services import (
    create_opportunity, create_opportunity_revision, create_opportunity_source,
    publish_opportunity_revision, submit_opportunity,
)


class PlatformCurationQueueTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        model = get_user_model()
        cls.curator = model.objects.create_user(username="curation-f4-owner")
        cls.member = model.objects.create_user(username="curation-f4-member")
        cls.mandate = grant_platform_role(
            profile=cls.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR,
        )

    def draft(self, title):
        op = create_opportunity(actor=self.curator, kind=OpportunityKind.JOB)
        revision = create_opportunity_revision(
            opportunity=op, actor=self.curator, title=title, issuer_name="Émetteur fictif",
        )
        return op, revision

    def test_pagination_reaches_every_submission_with_search_preserved(self):
        ids = set()
        for i in range(31):
            submission = submit_opportunity(
                submitted_by=self.member, url=f"https://example.test/proposition-{i}",
                title=f"Programme synthétique {i:02}", comment="Commentaire privé de recette",
            )
            ids.add(submission.pk)
        submit_opportunity(
            submitted_by=self.member, url="https://example.test/other",
            title="Autre proposition",
        )

        url = reverse("platform_web:curation")
        self.client.force_login(self.curator)
        overview = self.client.get(url, {"q": "Programme synthétique"})
        self.assertEqual(overview.status_code, 200)
        lane = next(row for row in overview.context["curation_lanes"] if row["kind"] == "submissions")
        self.assertEqual(len(lane["page"]), 8)
        self.assertContains(overview, "Consulter toute la file (31)")
        self.assertNotContains(overview, "Commentaire privé de recette")
        self.assertNotContains(overview, "Autre proposition")
        result = set()
        for page, size in ((1, 25), (2, 6)):
            response = self.client.get(url, {"lane": "submissions", "q": "Programme synthétique", "page": page})
            self.assertEqual(response.status_code, 200)
            rows = response.context["curation_lanes"]
            self.assertEqual(len(rows), 1)
            page_ids = {row.pk for row in rows[0]["page"]}
            self.assertEqual(len(page_ids), size)
            self.assertFalse(result & page_ids)
            result |= page_ids
        self.assertEqual(result, ids)

    def test_authorized_catalogue_finds_draft_and_preserves_published_filter(self):
        draft, _ = self.draft("Brouillon recherche F4")
        published, revision = self.draft("Publication recherche F4")
        create_opportunity_source(
            opportunity=published, actor=self.curator, source_type="official",
            source_name="Institution fictive", url="https://example.test/public", is_primary=True,
        )
        publish_opportunity_revision(opportunity=published, revision=revision, actor=self.curator)
        self.client.force_login(self.curator)
        url = reverse("platform_web:curation")
        response = self.client.get(url, {"lane": "catalogue", "q": "recherche F4"})
        self.assertContains(response, "Brouillon recherche F4")
        self.assertContains(response, "Publication recherche F4")
        self.assertContains(response, reverse("platform_web:curation-detail", args=[draft.pk]))
        filtered = self.client.get(url, {
            "lane": "catalogue", "q": "recherche F4", "status": OpportunityPublicationStatus.PUBLISHED,
        })
        self.assertContains(filtered, "Publication recherche F4")
        self.assertNotContains(filtered, "Brouillon recherche F4")

    def test_only_existing_authority_exposes_work_and_create_form(self):
        # The fixture-only narrowed bundle proves that review authority does
        # not lead to the management or source-control work lanes.
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.OPPORTUNITIES_REVIEW_SUBMISSIONS,
        ).delete()
        self.client.force_login(self.curator)
        url = reverse("platform_web:curation")
        response = self.client.get(url)
        self.assertEqual({lane["kind"] for lane in response.context["curation_lanes"]}, {"submissions", "catalogue"})
        self.assertNotContains(response, "Créer le brouillon")
        self.assertNotContains(response, "Sources à contrôler")
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_owner_create_revision_source_publish_and_public_read_same_record(self):
        self.client.force_login(self.curator)
        response = self.client.get(reverse("platform_web:curation"))
        create_url = reverse("platform_web:curation-create")
        self.assertContains(response, create_url)
        old_ids = set(Opportunity.objects.values_list("pk", flat=True))
        create = self.client.post(create_url, {"kind": OpportunityKind.SCHOLARSHIP})
        self.assertEqual(create.status_code, 302)
        op = Opportunity.objects.exclude(pk__in=old_ids).get()
        platform_detail = reverse("platform_web:curation-detail", args=[op.pk])
        public_detail = reverse("opportunities:detail", args=[op.pk])
        self.assertEqual(self.client.get(public_detail).status_code, 404)
        self.assertRedirects(create, platform_detail)
        editor = self.client.get(create["Location"])
        self.assertIn("private, no-store", editor["Cache-Control"])
        decision = reverse("platform_web:curation-decision", args=[op.pk])
        self.assertEqual(self.client.post(
            decision,
            {"action": "create_revision", "expected_state": op.publication_status,
             "expected_version": editor.context["version_token"], "reason": "Préparation synthétique",
             "confirm": "1", "title": "Bourse de recette F4", "issuer_name": "Fondation synthétique",
             "timezone_name": "Africa/Lubumbashi", "remote_allowed": "unknown"},
        ).status_code, 302)
        op.refresh_from_db()
        self.assertEqual(self.client.post(
            decision,
            {"action": "create_source", "expected_state": op.publication_status,
             "expected_version": self.client.get(platform_detail).context["version_token"],
             "reason": "Déclaration de source synthétique", "confirm": "1",
             "source_type": "official", "source_name": "Source fictive",
             "url": "https://example.test/recette-f4", "is_primary": "on"},
        ).status_code, 302)
        self.assertEqual(self.client.get(public_detail).status_code, 404)
        op.refresh_from_db()
        revision = op.revisions.get()
        detail = self.client.get(platform_detail)
        self.assertContains(detail, revision.title)
        self.assertContains(detail, "Source fictive")
        payload = {
            "action": "publish_revision", "expected_state": op.publication_status,
            "expected_version": detail.context["version_token"],
            "target_id": revision.pk, "target_version": revision.created_at.isoformat(),
            "reason": "Publication synthétique après contrôle", "confirm": "1",
        }
        self.assertRedirects(self.client.post(
            reverse("platform_web:curation-decision", args=[op.pk]), payload,
        ), platform_detail)
        op.refresh_from_db()
        self.assertEqual(op.current_revision_id, revision.pk)
        self.assertEqual(op.publication_status, OpportunityPublicationStatus.PUBLISHED)
        self.assertTrue(OperationsAuditLog.objects.filter(
            action="platform.opportunity.publish_revision", target_id=str(op.pk),
        ).exists())
        self.client.force_login(self.member)
        public = self.client.get(public_detail)
        self.assertContains(public, revision.title)
        self.assertEqual(public.context["opportunity"].pk, op.pk)

    def test_dossier_continuation_preserves_all_versions_and_sources(self):
        op, first = self.draft("Première version synthétique")
        for i in range(26):
            create_opportunity_revision(
                opportunity=op, actor=self.curator, title=f"Version suivante {i:02}",
                issuer_name="Émetteur fictif",
            )
            create_opportunity_source(
                opportunity=op, actor=self.curator, source_type="official",
                source_name=f"Source synthétique {i:02}", url=f"https://example.test/source-{i}",
            )
        self.client.force_login(self.curator)
        url = reverse("platform_web:curation-detail", args=[op.pk])
        first_page = self.client.get(url)
        self.assertEqual(len(first_page.context["revision_rows"]), 25)
        self.assertEqual(len(first_page.context["source_rows"]), 25)
        self.assertContains(first_page, 'aria-label="Pages des versions"')
        self.assertContains(first_page, 'aria-label="Pages des sources"')
        second_page = self.client.get(url, {"revisions_page": 2, "sources_page": 2})
        self.assertContains(second_page, first.title)
        self.assertContains(second_page, "Source synthétique 25")
        self.assertEqual(len(second_page.context["revision_rows"]), 2)
        self.assertEqual(len(second_page.context["source_rows"]), 1)
