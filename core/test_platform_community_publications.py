"""F19: reviewed public Community versions remain governable, never private drafts."""
from threading import Barrier, Lock, Thread
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from activities.services import create_activity
from authorization.constants import PermissionCode, SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from presentations.catalog import ensure_builtin_catalog
from presentations.enums import PresentationPurpose, VersionStatus
from presentations.library_services import (
    activate_template_version, community_publication_revision, duplicate_template, publish_template_version,
    submit_template_version, suspend_reviewed_community_publication,
)
from presentations.resolver import resolve_presentation
from presentations.services import configure_activity_presentation, publish_activity_presentation

class PlatformCommunityPublicationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="community-author")
        self.operator = User.objects.create_user(username="community-operator")
        self.reader = User.objects.create_user(username="community-reader")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.templates, self.themes = ensure_builtin_catalog(actor=self.owner)
        self.template, self.version = duplicate_template(actor=self.owner, source_version=self.templates["formal"],
            slug="reviewed-community", name="Contribution publique de recette")
        self.moderation = submit_template_version(actor=self.owner, version=self.version)
        self.version = publish_template_version(actor=self.operator, version=self.version, note="Décision de publication originale")
        self.moderation.refresh_from_db()
        self.client.force_login(self.operator)
        self.other = Client()
        self.other.force_login(self.reader)
        self.register = reverse("platform_web:community-publications")
        self.detail = reverse("platform_web:community-publication", args=[self.moderation.pk])
        self.preview = reverse("platform_web:community-publication-preview", args=[self.moderation.pk])

    def payload(self):
        response = self.client.get(self.detail)
        self.assertContains(response, "Suspendre cette version")
        return {"expected_revision": response.context["review_revision"], "reason": "Suspendre version synthétique", "confirmed": "yes"}

    def test_suspension_fallback_and_historical_decision(self):
        activity = create_activity(owner_profile=self.reader, created_by=self.reader, title="Activité synthétique")
        binding = configure_activity_presentation(actor=self.reader, activity=activity,
            purpose=PresentationPurpose.PUBLIC_PAGE, template_version=self.version,
            theme_version=self.themes["makolo-violet"])
        publish_activity_presentation(actor=self.reader, presentation=binding)
        self.assertEqual(resolve_presentation(activity=activity, purpose=PresentationPurpose.PUBLIC_PAGE).template_version.pk, self.version.pk)
        self.assertContains(self.other.get(reverse("presentations:library")), self.template.name)
        self.assertContains(self.client.get(reverse("platform_web:community-queue")), self.register)
        self.assertContains(self.client.get(self.register), self.detail)
        preview = self.client.get(self.preview)
        self.assertContains(preview, "Activité Makolo")
        self.assertNotContains(preview, activity.title)
        self.assertIn("no-store", preview["Cache-Control"])
        old_date = self.moderation.reviewed_at
        old_published = self.version.published_at
        payload = self.payload()
        self.assertEqual(self.client.post(self.detail, {**payload, "confirmed": ""}).status_code, 400)
        self.assertRedirects(self.client.post(self.detail, payload), self.detail)
        self.version.refresh_from_db()
        self.moderation.refresh_from_db()
        binding.refresh_from_db()
        self.assertEqual(self.version.status, VersionStatus.SUSPENDED)
        self.assertEqual(self.version.published_at, old_published)
        self.assertEqual(binding.template_version_id, self.version.pk)
        self.assertEqual(binding.state, "published")
        self.assertEqual(resolve_presentation(activity=activity, purpose=PresentationPurpose.PUBLIC_PAGE).fallback_reason, "makolo-essential")
        self.assertNotContains(self.other.get(reverse("presentations:library")), self.template.name)
        self.assertEqual(self.other.get(reverse("presentations:template-preview", args=[self.version.pk])).status_code, 403)
        self.assertEqual(self.client.get(self.preview).status_code, 404)
        self.assertContains(self.client.get(self.register), self.detail)
        response = self.client.get(self.detail)
        self.assertNotContains(response, "Suspendre cette version")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(self.client.post(self.detail, payload).status_code, 409)
        audit = OperationsAuditLog.objects.get(action="presentation.community_template.suspend", target_id=str(self.version.pk))
        self.assertEqual(audit.before["prior_decision_note"], "Décision de publication originale")
        self.assertEqual(audit.before["prior_reviewed_by"], str(self.operator.pk))
        self.assertEqual(audit.before["prior_reviewed_at"], old_date.isoformat())
        self.assertEqual(audit.after, {"status": VersionStatus.SUSPENDED})
        self.assertEqual(audit.metadata["reason"], payload["reason"])
        self.assertEqual(self.moderation.decision_note, payload["reason"])

    def test_audit_preserves_last_recorded_decision_without_inventing_original_review(self):
        # A legacy record may already have a more recent decision. The current
        # owner row cannot establish which note belongs to initial publication.
        self.moderation.decision_note = "Décision antérieure enregistrée"
        self.moderation.save(update_fields=["decision_note"])
        self.assertRedirects(self.client.post(self.detail, self.payload()), self.detail)
        audit = OperationsAuditLog.objects.get(action="presentation.community_template.suspend", target_id=str(self.version.pk))
        self.assertEqual(audit.before["prior_decision_note"], "Décision antérieure enregistrée")
        self.assertNotIn("publication_decision_note", audit.before)

    def test_publication_register_is_scoped_and_paginates(self):
        private, private_version = duplicate_template(actor=self.owner, source_version=self.templates["formal"],
            slug="private-model", name="Modèle privé")
        activate_template_version(actor=self.owner, version=private_version)
        submitted, submitted_version = duplicate_template(actor=self.owner, source_version=self.templates["formal"],
            slug="submitted-only", name="Contribution non publiée")
        submission = submit_template_version(actor=self.owner, version=submitted_version)
        for i in range(26):
            template, version = duplicate_template(actor=self.owner, source_version=self.templates["formal"],
                slug=f"other-contribution-{i}", name=f"Contribution publique {i:02}")
            submit_template_version(actor=self.owner, version=version)
            publish_template_version(actor=self.operator, version=version)
        first = self.client.get(self.register, {"q": "Contribution publique"})
        second = self.client.get(self.register, {"q": "Contribution publique", "page": 2})
        ids = [item.pk for page in [first, second] for item in page.context["publications"]]
        self.assertEqual(len(ids), 27)
        self.assertEqual(len(set(ids)), 27)
        self.assertNotContains(first, private.name)
        self.assertNotContains(first, submitted.name)
        self.assertNotContains(first, self.templates["formal"].template.name)
        self.assertContains(first, "q=Contribution+publique")
        self.assertEqual(self.client.get(reverse("platform_web:community-publication", args=[submission.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("platform_web:community-publication-preview", args=[submission.pk])).status_code, 404)
        with self.assertRaises(PermissionDenied):
            suspend_reviewed_community_publication(actor=self.operator, moderation=submission, expected_revision="", reason="Refus")
        submitted_version.refresh_from_db()
        self.assertEqual(submitted_version.status, VersionStatus.SUBMITTED)

    def test_stale_revoke_and_audit_failure_preserve_version(self):
        old = self.payload()
        self.template.description = "Description publique modifiée"
        self.template.save(update_fields=["description", "updated_at"])
        self.assertEqual(self.client.post(self.detail, old).status_code, 409)
        fresh = self.payload()
        with patch("operations.services.audit_action", side_effect=RuntimeError("synthetic audit failure")):
            with self.assertRaises(RuntimeError):
                suspend_reviewed_community_publication(actor=self.operator, moderation=self.moderation,
                    expected_revision=fresh["expected_revision"], reason=fresh["reason"])
        self.version.refresh_from_db()
        self.moderation.refresh_from_db()
        self.assertEqual(self.version.status, VersionStatus.PUBLISHED)
        self.assertEqual(self.moderation.decision_note, "Décision de publication originale")
        self.assertEqual(self.other.get(self.register).status_code, 403)
        self.assertEqual(self.other.get(self.detail).status_code, 403)
        self.assertEqual(self.other.get(self.preview).status_code, 403)
        self.assertEqual(self.other.post(self.detail, fresh).status_code, 403)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.detail, fresh).status_code, 403)
        self.version.refresh_from_db()
        self.assertEqual(self.version.status, VersionStatus.PUBLISHED)
        self.assertFalse(OperationsAuditLog.objects.filter(action="presentation.community_template.suspend").exists())


@skipUnless(connection.vendor == "postgresql", "PostgreSQL row locks required")
class PlatformCommunityPublicationConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def test_two_reviewed_suspensions_cannot_both_commit(self):
        from test_support.platform_authority import grant_test_platform_permissions

        User = get_user_model()
        operator = User.objects.create_user(username="community-suspension-race")
        owner = User.objects.create_user(username="community-suspension-author")
        grant_test_platform_permissions(operator, PermissionCode.PLATFORM_MANAGE)
        templates, _ = ensure_builtin_catalog(actor=owner)
        template, version = duplicate_template(actor=owner, source_version=templates["formal"],
            slug="community-race", name="Contribution synthétique")
        moderation = submit_template_version(actor=owner, version=version)
        version = publish_template_version(actor=operator, version=version, note="Publication initiale")
        moderation.refresh_from_db()
        template.refresh_from_db()
        confirmation = community_publication_revision(moderation, version, template)
        barrier, lock = Barrier(2), Lock()
        results = []

        def decide():
            close_old_connections()
            try:
                actor = User.objects.get(pk=operator.pk)
                barrier.wait(timeout=10)
                suspend_reviewed_community_publication(actor=actor, moderation=moderation,
                    expected_revision=confirmation, reason="Suspension synthétique")
                result = "ok"
            except ValidationError:
                result = "stale"
            except Exception as exc:
                result = repr(exc)
            finally:
                connections.close_all()
            with lock:
                results.append(result)

        workers = [Thread(target=decide) for _ in range(2)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=30)
        self.assertFalse(any(worker.is_alive() for worker in workers))
        self.assertCountEqual(results, ["ok", "stale"])
        version.refresh_from_db()
        self.assertEqual(version.status, VersionStatus.SUSPENDED)
        self.assertEqual(OperationsAuditLog.objects.filter(action="presentation.community_template.suspend",
            target_id=str(version.pk)).count(), 1)
