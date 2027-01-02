"""F19: explicit Community submissions, owner publication and Platform boundaries."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from presentations.catalog import ensure_builtin_catalog
from presentations.enums import VersionStatus, Visibility
from presentations.essential import ESSENTIAL_MANIFEST
from presentations.library_services import duplicate_template, submit_template_version
from presentations.models import PresentationTemplateVersion


class PlatformCommunityReviewTests(TestCase):
    def setUp(self):
        model = get_user_model()
        self.owner = model.objects.create_user(username="f19-owner")
        self.operator = model.objects.create_user(username="f19-operator")
        self.outsider = model.objects.create_user(username="f19-outsider")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.builtins, self.themes = ensure_builtin_catalog(actor=self.owner)
        self.template, self.version = duplicate_template(
            actor=self.owner, source_version=self.builtins["formal"], slug="f19-submitted", name="F19 contribution",
        )
        self.submission = submit_template_version(actor=self.owner, version=self.version)
        self.other, self.other_version = duplicate_template(
            actor=self.owner, source_version=self.builtins["formal"], slug="f19-private", name="F19 private draft",
        )
        self.queue = reverse("platform_web:community-queue")
        self.review = reverse("platform_web:community-review", args=[self.submission.pk])
        self.preview = reverse("platform_web:community-preview", args=[self.submission.pk])
        self.client.force_login(self.operator)

    def payload(self):
        response = self.client.get(self.review)
        self.assertContains(response, "Raison de la publication")
        return {
            "reason": "Revue synthétique du modèle",
            "confirmed": "yes",
            "expected_revision": response.context["review_revision"],
        }

    def test_explicit_submission_appears_and_authorized_preview_uses_demo_facts(self):
        self.assertFalse(self.operator.is_staff)
        page = self.client.get(self.queue)
        self.assertContains(page, self.review)
        self.assertContains(page, self.template.name)
        self.assertNotContains(page, self.other.name)
        self.assertEqual([item.pk for item in page.context["submissions"]], [self.submission.pk])
        review = self.client.get(self.review)
        self.assertContains(review, self.preview)
        preview = self.client.get(self.preview)
        self.assertContains(preview, "Activité Makolo")
        self.assertIn("no-store", preview["Cache-Control"])
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(self.queue).status_code, 403)
        self.assertEqual(self.client.get(self.review).status_code, 403)
        self.assertEqual(self.client.get(self.preview).status_code, 403)
        self.version.refresh_from_db()
        self.assertEqual(self.version.status, VersionStatus.SUBMITTED)

    def test_publication_goes_to_same_community_version_and_keeps_other_versions_private(self):
        payload = self.payload()
        self.client.post(self.review, {})
        self.version.refresh_from_db()
        self.assertEqual(self.version.status, VersionStatus.SUBMITTED)
        draft = PresentationTemplateVersion.objects.create(
            template=self.template, version_number=2, status=VersionStatus.DRAFT,
            manifest=ESSENTIAL_MANIFEST, created_by=self.owner,
        )
        self.assertRedirects(self.client.post(self.review, payload), self.queue)
        self.version.refresh_from_db()
        self.template.refresh_from_db()
        self.submission.refresh_from_db()
        self.assertEqual(self.version.status, VersionStatus.PUBLISHED)
        self.assertEqual(self.template.visibility, Visibility.PUBLIC)
        self.assertEqual(self.template.owner_profile, self.owner)
        self.assertEqual(self.submission.reviewed_by, self.operator)
        self.assertEqual(self.submission.decision_note, payload["reason"])
        first_reviewed_at = self.submission.reviewed_at
        self.assertEqual(self.client.post(self.review, payload).status_code, 404)
        self.submission.refresh_from_db()
        self.assertEqual(self.submission.reviewed_at, first_reviewed_at)
        self.assertEqual(self.client.get(self.preview).status_code, 404)
        self.client.force_login(self.outsider)
        library = self.client.get(reverse("presentations:library"))
        self.assertContains(library, self.template.name)
        self.assertNotContains(library, self.other.name)
        self.assertEqual(self.client.get(reverse("presentations:template-preview", args=[self.version.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("presentations:template-preview", args=[draft.pk])).status_code, 403)
        self.client.force_login(self.owner)
        own = self.client.get(reverse("presentations:library"))
        self.assertContains(own, self.other.name)
        self.assertContains(own, reverse("presentations:template-preview", args=[draft.pk]))
        self.other_version.refresh_from_db()
        self.assertEqual(self.other_version.status, VersionStatus.DRAFT)
        self.builtins["formal"].refresh_from_db()
        self.assertEqual(self.builtins["formal"].status, VersionStatus.PUBLISHED)

    def test_stale_review_and_lost_authority_do_not_publish(self):
        payload = self.payload()
        self.template.description = "Contribution révisée"
        self.template.save(update_fields=["description", "updated_at"])
        self.assertRedirects(self.client.post(self.review, payload), self.review)
        self.version.refresh_from_db()
        self.submission.refresh_from_db()
        self.assertEqual(self.version.status, VersionStatus.SUBMITTED)
        self.assertIsNone(self.submission.reviewed_at)
        fresh = self.payload()
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.review, fresh).status_code, 403)
        self.version.refresh_from_db()
        self.assertEqual(self.version.status, VersionStatus.SUBMITTED)
