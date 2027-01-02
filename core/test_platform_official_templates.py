"""F19: official Makolo catalogue governance and real presentation consequences."""
from copy import deepcopy
from base64 import b64decode
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from activities.services import create_activity
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from operations.models import OperationsAuditLog
from presentations.catalog import ensure_builtin_catalog
from presentations.enums import PresentationPurpose, Provenance, VersionStatus, Visibility
from presentations.library_services import activate_template_version, duplicate_template, govern_official_template_version, publish_template_version, submit_template_version
from presentations.models import PresentationAsset, PresentationTemplateVersion
from presentations.resolver import resolve_presentation
from presentations.services import configure_activity_presentation, publish_activity_presentation


class PlatformOfficialTemplateTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="f19-official-operator")
        self.owner = User.objects.create_user(username="f19-official-holder")
        self.staff = User.objects.create_user(username="f19-official-technical-staff", is_staff=True)
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.templates, self.themes = ensure_builtin_catalog(actor=self.owner)
        self.official = self.templates["professional"]
        self.private, self.private_version = duplicate_template(actor=self.owner, source_version=self.templates["formal"],
            slug="f19-private-official-boundary", name="F19 modèle privé synthétique")
        self.activity = create_activity(owner_profile=self.owner, created_by=self.owner, title="Activité de recette F19")
        self.binding = configure_activity_presentation(actor=self.owner, activity=self.activity,
            purpose=PresentationPurpose.PUBLIC_PAGE, template_version=self.official,
            theme_version=self.themes["makolo-violet"])
        publish_activity_presentation(actor=self.owner, presentation=self.binding)
        self.client.force_login(self.operator)
        self.holder_client = Client()
        self.holder_client.force_login(self.owner)
        self.operations = reverse("platform_web:operations")
        self.catalogue = self.operations + "official-templates/"
        self.detail = self.catalogue + f"{self.official.pk}/"
        self.preview = self.detail + "preview/"
        self.library = reverse("presentations:library")
        self.studio = reverse("presentations:studio", kwargs={"activity_id": self.activity.pk})

    def payload(self, action, expected_status=VersionStatus.PUBLISHED):
        return {"action": action, "expected_status": expected_status, "reason": "Recette gouvernance officielle F19", "confirmed": "yes"}

    def test_official_catalogue_and_preview_are_separate_from_private_or_community(self):
        self.assertFalse(self.operator.is_staff)
        self.assertContains(self.client.get(self.operations), self.catalogue)
        response = self.client.get(self.catalogue, {"q": "Professional"})
        self.assertContains(response, self.detail)
        self.assertNotContains(response, self.private.name)
        self.assertEqual([row.pk for row in response.context["versions"]], [self.official.pk])
        self.assertIn("no-store", response["Cache-Control"])
        self.assertContains(self.client.get(self.detail), self.preview)
        preview = self.client.get(self.preview)
        self.assertContains(preview, "Activité Makolo")
        self.assertNotContains(preview, self.activity.title)
        self.assertIn("no-store", preview["Cache-Control"])
        private_path = self.catalogue + f"{self.private_version.pk}/"
        self.assertEqual(self.client.get(private_path).status_code, 404)
        self.assertEqual(self.client.get(private_path + "preview/").status_code, 404)
        self.assertEqual(self.client.post(private_path, self.payload("suspend")).status_code, 404)
        self.private_version.refresh_from_db()
        self.assertEqual(self.private_version.status, VersionStatus.DRAFT)
        self.assertEqual(self.private.provenance, Provenance.USER)
        for profile in (self.owner, self.staff):
            self.client.force_login(profile)
            self.assertEqual(self.client.get(self.catalogue).status_code, 403)
            self.assertEqual(self.client.get(self.detail).status_code, 403)
            self.assertEqual(self.client.post(self.detail, self.payload("retire")).status_code, 403)

    def test_retire_ends_new_selection_suspend_changes_actual_pinned_resolution(self):
        self.assertContains(self.holder_client.get(self.library), self.official.template.name)
        studio = self.holder_client.get(self.studio)
        self.assertIn(self.official, [item["version"] for item in studio.context["template_options"]])
        before_manifest = deepcopy(self.official.manifest)
        self.assertEqual(self.client.post(self.detail, {"action": "retire"}).status_code, 400)
        self.assertRedirects(self.client.post(self.detail, self.payload("retire")), self.detail)
        self.official.refresh_from_db()
        self.assertEqual(self.official.status, VersionStatus.RETIRED)
        self.assertNotContains(self.holder_client.get(self.library), self.official.template.name)
        self.assertNotIn(self.official, [item["version"] for item in self.holder_client.get(self.studio).context["template_options"]])
        retained = resolve_presentation(activity=self.activity, purpose=PresentationPurpose.PUBLIC_PAGE)
        self.assertEqual(retained.binding.pk, self.binding.pk)
        self.assertEqual(retained.template_version.pk, self.official.pk)
        self.assertEqual(retained.manifest, before_manifest)
        self.assertEqual(self.client.post(self.detail, self.payload("retire")).status_code, 409)
        self.assertRedirects(self.client.post(self.detail, self.payload("suspend", VersionStatus.RETIRED)), self.detail)
        self.official.refresh_from_db()
        self.binding.refresh_from_db()
        self.assertEqual(self.official.status, VersionStatus.SUSPENDED)
        self.assertEqual(self.official.manifest, before_manifest)
        self.assertEqual(self.binding.template_version_id, self.official.pk)
        fallback = resolve_presentation(activity=self.activity, purpose=PresentationPurpose.PUBLIC_PAGE)
        self.assertEqual(fallback.fallback_reason, "makolo-essential")
        self.assertIsNone(fallback.binding)
        self.assertEqual(self.client.get(self.preview).status_code, 404)
        self.assertEqual(self.client.post(self.detail, self.payload("suspend", VersionStatus.RETIRED)).status_code, 409)
        self.assertEqual(self.client.post(self.detail, self.payload("retire", VersionStatus.SUSPENDED)).status_code, 409)
        self.assertEqual(OperationsAuditLog.objects.filter(target_id=str(self.official.pk),
            action__in=("presentation.official_template.retire", "presentation.official_template.suspend")).count(), 2)
        self.assertEqual(self.official.template.visibility, Visibility.PUBLIC)

    def test_revocation_and_unpublished_official_version_do_not_make_content_public(self):
        unpublished = PresentationTemplateVersion.objects.create(template=self.official.template, version_number=2,
            status=VersionStatus.DRAFT, manifest=deepcopy(self.official.manifest), created_by=self.operator)
        unpublished_path = self.catalogue + f"{unpublished.pk}/"
        self.assertNotContains(self.client.get(self.catalogue), unpublished_path)
        self.assertEqual(self.client.post(unpublished_path, self.payload("retire", VersionStatus.DRAFT)).status_code, 404)
        self.assertEqual(self.client.get(unpublished_path + "preview/").status_code, 404)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.post(self.detail, self.payload("suspend")).status_code, 403)
        self.official.refresh_from_db()
        unpublished.refresh_from_db()
        self.assertEqual(self.official.status, VersionStatus.PUBLISHED)
        self.assertEqual(unpublished.status, VersionStatus.DRAFT)
        self.assertFalse(OperationsAuditLog.objects.filter(action__startswith="presentation.official_template.").exists())

    def test_preloaded_studio_refuses_retired_selection_before_synthetic_upload(self):
        self.assertEqual(self.holder_client.get(self.studio).status_code, 200)
        self.assertRedirects(self.client.post(self.detail, self.payload("retire")), self.detail)
        self.holder_client.raise_request_exception = False
        baseline_assets = PresentationAsset.objects.count()
        png = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/9V0AAAAASUVORK5CYII=")
        storage = {"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                   "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory, STORAGES=storage):
            response = self.holder_client.post(self.studio, {"purpose": PresentationPurpose.PUBLIC_PAGE,
                "template_version": self.official.pk, "theme_version": self.themes["makolo-violet"].pk,
                "action": "publish", "hero_image": SimpleUploadedFile("synthetic.png", png, content_type="image/png")})
            self.assertContains(response, "Sélection indisponible", status_code=409)
            self.assertFalse(any(path.is_file() for path in Path(directory).rglob("*")))
            self.assertEqual(PresentationAsset.objects.count(), baseline_assets)
            foreign, foreign_version = duplicate_template(actor=self.operator, source_version=self.templates["formal"],
                slug="f19-foreign-upload", name="Foreign synthetic private template")
            activate_template_version(actor=self.operator, version=foreign_version)
            denied = self.holder_client.post(self.studio, {"purpose": PresentationPurpose.PUBLIC_PAGE,
                "template_version": foreign_version.pk, "theme_version": self.themes["makolo-violet"].pk,
                "action": "publish", "hero_image": SimpleUploadedFile("synthetic.png", png, content_type="image/png")})
            self.assertEqual(denied.status_code, 403)
            self.assertFalse(any(path.is_file() for path in Path(directory).rglob("*")))
            self.assertEqual(PresentationAsset.objects.count(), baseline_assets)
        self.binding.refresh_from_db()
        self.assertEqual(self.binding.template_version_id, self.official.pk)
        self.assertEqual(self.binding.editorial_data, {})
        self.assertEqual(self.binding.state, "published")

    def test_community_is_not_official_and_suspended_pin_uses_previous_healthy_version(self):
        community, community_version = duplicate_template(actor=self.owner, source_version=self.templates["formal"],
            slug="f19-community-boundary", name="Contribution communautaire de recette")
        submit_template_version(actor=self.owner, version=community_version)
        publish_template_version(actor=self.operator, version=community_version, note="Recette synthétique")
        self.assertNotContains(self.client.get(self.catalogue), community.name)
        community_path = self.catalogue + f"{community_version.pk}/"
        self.assertEqual(self.client.get(community_path).status_code, 404)
        self.assertEqual(self.client.post(community_path, self.payload("suspend")).status_code, 404)
        with self.assertRaises(PermissionDenied):
            govern_official_template_version(actor=self.operator, version=community_version, action="suspend",
                expected_status=VersionStatus.PUBLISHED, reason="Recette synthétique")
        with self.assertRaises(PermissionDenied):
            govern_official_template_version(actor=self.owner, version=self.official, action="retire",
                expected_status=VersionStatus.PUBLISHED, reason="Recette synthétique")
        next_version = PresentationTemplateVersion.objects.create(template=self.official.template, version_number=2,
            status=VersionStatus.PUBLISHED, manifest=deepcopy(self.official.manifest), created_by=self.operator)
        binding = configure_activity_presentation(actor=self.owner, activity=self.activity,
            purpose=PresentationPurpose.PUBLIC_PAGE, template_version=next_version,
            theme_version=self.themes["makolo-violet"])
        publish_activity_presentation(actor=self.owner, presentation=binding)
        detail = self.catalogue + f"{next_version.pk}/"
        self.assertRedirects(self.client.post(detail, self.payload("suspend")), detail)
        resolved = resolve_presentation(activity=self.activity, purpose=PresentationPurpose.PUBLIC_PAGE)
        self.assertEqual(resolved.fallback_reason, "previous-healthy-version")
        self.assertEqual(resolved.template_version.pk, self.official.pk)
        binding.refresh_from_db()
        community_version.refresh_from_db()
        self.assertEqual(binding.template_version_id, next_version.pk)
        self.assertEqual(community_version.status, VersionStatus.PUBLISHED)

    def test_official_history_paginates_without_publishing_drafts(self):
        for number in range(2, 30):
            PresentationTemplateVersion.objects.create(template=self.official.template, version_number=number,
                status=VersionStatus.RETIRED, manifest=deepcopy(self.official.manifest), created_by=self.operator)
        pages = [self.client.get(self.catalogue, {"q": "Professional", "status": "retired", "page": number})
                 for number in (1, 2)]
        self.assertEqual([len(page.context["versions"]) for page in pages], [25, 3])
        ids = [row.pk for page in pages for row in page.context["versions"]]
        self.assertEqual(len(set(ids)), 28)
        self.assertEqual(ids, list(self.official.template.versions.filter(status=VersionStatus.RETIRED)
                                  .order_by("-version_number", "pk").values_list("pk", flat=True)))
        self.assertContains(pages[0], "q=Professional")
        self.assertContains(pages[0], "status=retired")
        invalid = self.client.get(self.catalogue, {"status": "unknown"})
        self.assertTrue(invalid.context["invalid_filter"])
        self.assertEqual(invalid.context["versions"].paginator.count, 0)
