"""F09: full, bounded duplicate search without changing the merge owner."""
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from opportunities.models import Opportunity, OpportunityPublicationStatus, OpportunitySave
from opportunities.services import (
    create_opportunity_revision,
    merge_opportunities,
    save_opportunity,
)


class PlatformMergeContinuationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="f09-merge-operator")
        self.holder = User.objects.create_user(username="f09-merge-holder")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.client.force_login(self.operator)
        self.survivor = self.opportunity()
        self.path = reverse("platform_web:opportunity-merge", kwargs={"pk": self.survivor.pk})

    def opportunity(self):
        return Opportunity.objects.create(kind="job", created_by=self.operator)

    def revision(self, opportunity, title, issuer="Organisme vérifié de recette"):
        return create_opportunity_revision(
            opportunity=opportunity, actor=self.operator, title=title, issuer_name=issuer,
        )

    def candidate_ids(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        return [option["id"] for option in response.context["candidates"]]

    def payload(self, response, duplicate, confirm=True):
        target = next(option for option in response.context["candidates"] if option["id"] == str(duplicate.pk))
        return {
            "duplicate": f"{target['id']}|{target['version']}",
            "expected_canonical": response.context["canonical_version"],
            "reason": "Doublon confirmé pour recette synthétique",
            **({"confirm": "1"} if confirm else {}),
        }

    def test_every_eligible_candidate_is_reachable_without_duplicates_or_infinite_cap(self):
        earliest = self.opportunity()
        self.revision(earliest, "Brouillon à retrouver")
        self.revision(earliest, "Nouvelle préparation à retrouver")
        newer = Opportunity.objects.bulk_create([
            Opportunity(kind="job", created_by=self.operator) for _ in range(104)
        ])
        merged = self.opportunity()
        merge_opportunities(canonical=self.survivor, duplicate=merged, actor=self.operator)
        expected = [str(row.pk) for row in [earliest, *newer]]
        all_ids = []
        for number in range(1, 6):
            page = self.client.get(self.path, {"page": number})
            self.assertEqual(page.context["candidate_page"].paginator.count, len(expected))
            ids = self.candidate_ids(page)
            self.assertLessEqual(len(ids), 25)
            all_ids.extend(ids)
            if number < 5:
                self.assertContains(page, f"?page={number + 1}")
            self.assertNotIn(str(self.survivor.pk), ids)
            self.assertNotIn(str(merged.pk), ids)
        self.assertCountEqual(all_ids, expected)
        self.assertIn(str(earliest.pk), self.candidate_ids(self.client.get(self.path, {"page": 5})))
        self.assertEqual(self.candidate_ids(self.client.get(self.path, {"q": "retrouver"})), [str(earliest.pk)])
        self.assertEqual(self.candidate_ids(self.client.get(self.path, {"q": "Organisme vérifié"})), [str(earliest.pk)])
        self.assertEqual(self.candidate_ids(self.client.get(self.path, {"q": str(earliest.pk)})), [str(earliest.pk)])
        self.assertEqual(self.candidate_ids(self.client.get(self.path, {"q": str(self.survivor.pk)})), [])
        self.assertEqual(self.candidate_ids(self.client.get(self.path, {"q": str(merged.pk)})), [])
        self.assertEqual(self.candidate_ids(self.client.get(self.path, {"q": str(uuid4())})), [])

    def test_pinned_exact_target_is_merged_only_after_confirmation_and_retains_history(self):
        duplicate = self.opportunity()
        revision = self.revision(duplicate, "Préparation du doublon")
        save_opportunity(profile=self.holder, opportunity=duplicate)
        save_opportunity(profile=self.holder, opportunity=self.survivor)
        page = self.client.get(self.path, {"q": str(duplicate.pk)})
        self.assertContains(page, "Préparation du doublon")
        self.assertContains(page, "sans publication")
        form = self.payload(page, duplicate, confirm=False)
        self.assertEqual(self.client.post(self.path, form).status_code, 400)
        self.assertEqual(OpportunitySave.objects.filter(profile=self.holder).count(), 2)
        self.assertEqual(self.client.post(self.path, {**form, "confirm": "1"}).status_code, 302)
        duplicate.refresh_from_db()
        self.survivor.refresh_from_db()
        self.assertEqual(duplicate.publication_status, OpportunityPublicationStatus.MERGED)
        self.assertEqual(duplicate.merged_into_id, self.survivor.pk)
        self.assertEqual(self.survivor.publication_status, OpportunityPublicationStatus.DRAFT)
        self.assertIsNone(self.survivor.current_revision_id)
        self.assertTrue(duplicate.revisions.filter(pk=revision.pk).exists())
        self.assertEqual(list(OpportunitySave.objects.filter(profile=self.holder).values_list(
            "opportunity_id", flat=True,
        )), [self.survivor.pk])
        self.assertEqual(self.client.post(self.path, {**form, "confirm": "1"}).status_code, 409)
        self.assertEqual(OperationsAuditLog.objects.filter(
            target_id=str(duplicate.pk), action="opportunity.merge_decision",
        ).count(), 1)

    def test_stale_candidate_and_revoked_authority_have_no_effect(self):
        duplicate = self.opportunity()
        page = self.client.get(self.path, {"q": str(duplicate.pk)})
        form = self.payload(page, duplicate)
        self.revision(duplicate, "Révision préparée après lecture")
        self.assertEqual(self.client.post(self.path, form).status_code, 409)
        duplicate.refresh_from_db()
        self.assertEqual(duplicate.publication_status, OpportunityPublicationStatus.DRAFT)
        fresh = self.payload(self.client.get(self.path, {"q": str(duplicate.pk)}), duplicate)
        self.client.force_login(self.holder)
        self.assertEqual(self.client.get(self.path, {"q": str(duplicate.pk)}).status_code, 403)
        self.assertEqual(self.client.post(self.path, fresh).status_code, 403)
        self.client.force_login(self.operator)
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.get(self.path).status_code, 403)
        self.assertEqual(self.client.post(self.path, fresh).status_code, 403)
        duplicate.refresh_from_db()
        self.assertEqual(duplicate.publication_status, OpportunityPublicationStatus.DRAFT)
        self.assertFalse(OperationsAuditLog.objects.filter(
            target_id=str(duplicate.pk), action="opportunity.merge_decision",
        ).exists())
