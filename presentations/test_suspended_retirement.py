"""A retired pin remains renderable; retirement must not undo a security suspension."""
from threading import Barrier, Lock, Thread
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from activities.services import create_activity
from authorization.constants import PermissionCode, SystemRoleCode
from authorization.platform_services import grant_platform_role
from presentations.catalog import ensure_builtin_catalog
from presentations.enums import PresentationPurpose, VersionStatus
from presentations.library_services import (
    community_publication_revision, duplicate_template, publish_template_version,
    retire_template_version, submit_template_version, suspend_reviewed_community_publication,
)
from presentations.resolver import resolve_presentation
from presentations.services import configure_activity_presentation, publish_activity_presentation


class SuspendedRetirementTests(TestCase):
    def test_owner_retirement_cannot_restore_a_suspended_community_pin(self):
        User = get_user_model()
        owner = User.objects.create_user(username="retire-suspended-author")
        operator = User.objects.create_user(username="retire-suspended-operator")
        holder = User.objects.create_user(username="retire-suspended-holder")
        grant_platform_role(profile=operator, role=SystemRoleCode.PLATFORM_ADMIN)
        templates, themes = ensure_builtin_catalog(actor=owner)
        template, version = duplicate_template(actor=owner, source_version=templates["formal"],
            slug="suspended-retirement", name="Contribution synthétique")
        moderation = submit_template_version(actor=owner, version=version)
        version = publish_template_version(actor=operator, version=version)
        moderation.refresh_from_db()
        template.refresh_from_db()
        activity = create_activity(owner_profile=holder, created_by=holder, title="Activité synthétique")
        binding = configure_activity_presentation(actor=holder, activity=activity, purpose=PresentationPurpose.PUBLIC_PAGE,
            template_version=version, theme_version=themes["makolo-violet"])
        publish_activity_presentation(actor=holder, presentation=binding)
        suspend_reviewed_community_publication(actor=operator, moderation=moderation,
            expected_revision=community_publication_revision(moderation, version, template), reason="Suspension synthétique")
        self.assertEqual(resolve_presentation(activity=activity, purpose=PresentationPurpose.PUBLIC_PAGE).fallback_reason, "makolo-essential")
        # The caller's instance is deliberately stale (still PUBLISHED).
        with self.assertRaises(ValidationError):
            retire_template_version(actor=owner, version=version)
        version.refresh_from_db()
        self.assertEqual(version.status, VersionStatus.SUSPENDED)
        self.client.force_login(owner)
        response = self.client.post(reverse("presentations:moderate-template", args=[version.pk, "retire"]))
        self.assertRedirects(response, reverse("presentations:library"))
        version.refresh_from_db()
        binding.refresh_from_db()
        self.assertEqual(version.status, VersionStatus.SUSPENDED)
        self.assertEqual(binding.template_version_id, version.pk)
        self.assertEqual(resolve_presentation(activity=activity, purpose=PresentationPurpose.PUBLIC_PAGE).fallback_reason, "makolo-essential")

    def test_normal_retirement_preserves_existing_pin_until_reviewed_suspension(self):
        User = get_user_model()
        owner = User.objects.create_user(username="retirement-normal-owner")
        operator = User.objects.create_user(username="retirement-normal-operator")
        grant_platform_role(profile=operator, role=SystemRoleCode.PLATFORM_ADMIN)
        templates, themes = ensure_builtin_catalog(actor=owner)
        template, version = duplicate_template(actor=owner, source_version=templates["formal"],
            slug="normal-retirement", name="Contribution synthétique retirée")
        moderation = submit_template_version(actor=owner, version=version)
        version = publish_template_version(actor=operator, version=version)
        activity = create_activity(owner_profile=owner, created_by=owner, title="Activité synthétique")
        binding = configure_activity_presentation(actor=owner, activity=activity, purpose=PresentationPurpose.PUBLIC_PAGE,
            template_version=version, theme_version=themes["makolo-violet"])
        publish_activity_presentation(actor=owner, presentation=binding)
        version = retire_template_version(actor=owner, version=version)
        self.assertEqual(version.status, VersionStatus.RETIRED)
        self.assertEqual(resolve_presentation(activity=activity, purpose=PresentationPurpose.PUBLIC_PAGE).template_version.pk, version.pk)
        moderation.refresh_from_db()
        template.refresh_from_db()
        suspend_reviewed_community_publication(actor=operator, moderation=moderation,
            expected_revision=community_publication_revision(moderation, version, template), reason="Suspension synthétique")
        with self.assertRaises(ValidationError):
            retire_template_version(actor=owner, version=version)
        self.assertEqual(resolve_presentation(activity=activity, purpose=PresentationPurpose.PUBLIC_PAGE).fallback_reason, "makolo-essential")


@skipUnless(connection.vendor == "postgresql", "PostgreSQL row locks required")
class SuspendedRetirementConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def test_owner_retirement_and_reviewed_suspension_cannot_both_win(self):
        from test_support.platform_authority import grant_test_platform_permissions

        User = get_user_model()
        owner = User.objects.create_user(username="retirement-race-owner")
        operator = User.objects.create_user(username="retirement-race-operator")
        grant_test_platform_permissions(operator, PermissionCode.PLATFORM_MANAGE)
        templates, _ = ensure_builtin_catalog(actor=owner)
        template, version = duplicate_template(actor=owner, source_version=templates["formal"],
            slug="retirement-race", name="Contribution synthétique")
        moderation = submit_template_version(actor=owner, version=version)
        version = publish_template_version(actor=operator, version=version)
        moderation.refresh_from_db()
        template.refresh_from_db()
        confirmation = community_publication_revision(moderation, version, template)
        barrier, lock = Barrier(2), Lock()
        results = []

        def decide(action):
            close_old_connections()
            try:
                actor = User.objects.get(pk=owner.pk if action == "retire" else operator.pk)
                barrier.wait(timeout=10)
                if action == "retire":
                    retire_template_version(actor=actor, version=version)
                else:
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
                results.append((action, result))

        workers = [Thread(target=decide, args=(action,)) for action in ("retire", "suspend")]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=30)
        self.assertFalse(any(worker.is_alive() for worker in workers))
        self.assertCountEqual([result for _, result in results], ["ok", "stale"])
        version.refresh_from_db()
        if dict(results)["suspend"] == "ok":
            self.assertEqual(version.status, VersionStatus.SUSPENDED)
        else:
            self.assertEqual(version.status, VersionStatus.RETIRED)
