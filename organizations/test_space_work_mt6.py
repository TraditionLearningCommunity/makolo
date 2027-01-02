"""MT6: real Creative/Media N2 and N3 owner boundaries."""
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

from django.core.files.storage import InMemoryStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from activities.models import Activity, ActivityStatus, Occurrence, OccurrenceStatus
from authorization.constants import SystemRoleCode
from authorization.services import (
    grant_activity_role, grant_space_role, revoke_mandate,
)
from organizations.models import Organization, SpaceArchetype


class MT6CreativeMediaDepthTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="mt6-owner", password="x",
        )
        self.operator = User.objects.create_user(
            username="mt6-operator", password="x",
        )
        self.outsider = User.objects.create_user(
            username="mt6-outsider", password="x",
        )
        self.space = Organization.objects.create(
            name="Studio MT6", slug="studio-mt6",
            created_by=self.owner, archetype=SpaceArchetype.CREATIVE,
        )
        grant_space_role(
            profile=self.owner, space=self.space,
            role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner,
        )
        self.client.force_login(self.owner)
        self.api = APIClient()
        self.api.force_authenticate(self.owner)
        self.work_url = reverse(
            "organizations_api:workspace-work",
            kwargs={"slug": self.space.slug},
        )

    def activity(self, title="Œuvre durable", status=ActivityStatus.PUBLISHED):
        return Activity.objects.create(
            space=self.space, created_by=self.owner,
            title=title, short_description="Création réelle",
            description="Notes de création", status=status,
        )

    def depth(self, kind, identity, **params):
        from urllib.parse import urlencode
        path = reverse(
            "organizations:space-work-depth-g4",
            kwargs={"slug": self.space.slug, "kind": kind,
                    "owner_id": identity},
        )
        return path + ("?" + urlencode(params) if params else "")

    def test_creative_n1_n2_related_and_owner_handoffs(self):
        work = self.activity()
        occurrence = Occurrence.objects.create(
            activity=work, label="Présentation publique",
            start_at=timezone.now() + timedelta(days=3),
            status=OccurrenceStatus.SCHEDULED,
        )
        root = self.client.get(reverse(
            "organizations:space-work", kwargs={"slug": self.space.slug},
        ))
        self.assertEqual(root.status_code, 200)
        entry = next(
            item for section in root.context["work_sections"]
            for item in section["items"]
            if item["source"] == {"kind": "activity", "id": str(work.pk)}
        )
        self.assertIn("/work/g4/activity/", entry["owner_url"])
        detail = self.client.get(entry["owner_url"])
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Notes de création")
        self.assertContains(detail, "Présentations et réalisations")
        self.assertContains(detail, "Présentation publique")
        self.assertContains(detail, "Gérer les ressources")
        self.assertNotContains(detail, "Acheter")
        item = detail.context["work_g4"]["related"][0]
        self.assertEqual(item["source"]["id"], str(occurrence.pk))
        self.assertTrue(item["url"])
        child = self.client.get(item["url"])
        self.assertEqual(child.status_code, 200)
        self.assertEqual(child.context["work_g4"]["kind"], "occurrence")
        self.assertContains(child, "Images de cette présentation")
        self.assertIn("/work/g4/activity/", child.context["work_g4"]["back_url"])

    def test_media_production_is_not_an_edition_and_has_no_fake_feed(self):
        self.space.archetype = SpaceArchetype.MEDIA
        self.space.save(update_fields=["archetype", "updated_at"])
        production = self.activity("Journal du soir")
        edition = Occurrence.objects.create(
            activity=production, label="Édition du soir",
            start_at=timezone.now() + timedelta(days=2),
            status=OccurrenceStatus.SCHEDULED,
        )
        response = self.api.get(self.work_url, {
            "kind": "activity", "id": str(production.pk),
        })
        self.assertEqual(response.status_code, 200, response.data)
        item = response.data["selection"]
        self.assertEqual(item["g4_detail"]["language"], "Production")
        self.assertEqual(item["related_occurrences"]["items"][0]["source"]["id"],
                         str(edition.pk))
        self.assertEqual(
            item["context"]["next_occurrence"]["id"], str(edition.pk),
        )
        self.assertNotIn("feed", str(item).lower())
        self.assertNotIn("portfolio", str(item).lower())
        detail = self.client.get(self.depth("activity", production.pk))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Éditions et réalisations")
        self.assertContains(detail, "Édition du soir")

    def test_related_is_bounded_and_stale_scheduled_not_openable(self):
        work = self.activity()
        expired = Occurrence.objects.create(
            activity=work, label="Ancienne date encore planifiée",
            start_at=timezone.now() - timedelta(days=8),
            end_at=timezone.now() - timedelta(days=7),
            status=OccurrenceStatus.SCHEDULED,
        )
        for i in range(13):
            Occurrence.objects.create(
                activity=work, label=f"Date {i}",
                start_at=timezone.now() + timedelta(days=i + 1),
                status=OccurrenceStatus.SCHEDULED,
            )
        response = self.api.get(self.work_url, {
            "kind": "activity", "id": str(work.pk),
        })
        self.assertEqual(response.status_code, 200)
        dates = response.data["selection"]["related_occurrences"]
        self.assertEqual(len(dates["items"]), 12)
        self.assertTrue(dates["has_more"])
        first = next(x for x in dates["items"]
                     if x["source"]["id"] == str(expired.pk))
        self.assertFalse(first["openable"])
        second = self.api.get(self.work_url, {
            "kind": "activity", "id": str(work.pk), "related_offset": 12,
        })
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.data["selection"]["related_occurrences"]["offset"], 12)
        self.assertEqual(len(second.data["selection"]["related_occurrences"]["items"]), 2)
        detail = self.client.get(self.depth("activity", work.pk, page="2"))
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(len(detail.context["work_g4"]["related"]), 2)

    def test_mandate_limits_details_and_revocation_removes_access(self):
        allowed = self.activity("Œuvre autorisée")
        other = self.activity("Œuvre interdite")
        mandate = grant_activity_role(
            profile=self.operator, activity=allowed,
            role_code=SystemRoleCode.ACTIVITY_MANAGER,
            granted_by=self.owner,
        )
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(self.depth("activity", allowed.pk)).status_code, 200)
        self.assertEqual(self.client.get(self.depth("activity", other.pk)).status_code, 404)
        self.api.force_authenticate(self.operator)
        denied = self.api.get(self.work_url, {
            "kind": "activity", "id": str(other.pk),
        })
        self.assertEqual(denied.status_code, 404)
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.client.get(self.depth("activity", allowed.pk)).status_code, 404)
        self.client.force_login(self.outsider)
        self.assertNotEqual(
            self.client.get(self.depth("activity", allowed.pk)).status_code, 200,
        )

    def test_native_creation_uses_activity_owner_and_rejects_forgery(self):
        create = reverse(
            "organizations_api:workspace-work-activity-create",
            kwargs={"slug": self.space.slug},
        )
        data = {
            "title": "Nouveau spectacle", "short_description": "Brouillon",
            "description": "", "visibility": "private",
        }
        response = self.api.post(create, data, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        work = Activity.objects.get(pk=response.data["activity"]["id"])
        self.assertEqual(work.space_id, self.space.pk)
        self.assertEqual(work.status, ActivityStatus.DRAFT)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(self.api.post(
            create, {**data, "organization": str(self.space.pk)},
            format="json",
        ).status_code, 400)
        self.api.force_authenticate(self.outsider)
        self.assertEqual(self.api.post(create, data, format="json").status_code, 404)

    def test_media_edition_images_have_an_exact_owner_and_normal_return(self):
        from presentations.asset_models import PresentationAsset
        from presentations.media_models import PresentationMediaState, PresentationMediaUse

        self.space.archetype = SpaceArchetype.MEDIA
        self.space.save(update_fields=["archetype", "updated_at"])
        production = self.activity("Journal du soir")
        other = self.activity("Autre production")
        when = timezone.now() + timedelta(days=2)
        edition = Occurrence.objects.create(
            activity=production, label="Édition de mardi", start_at=when,
            status=OccurrenceStatus.SCHEDULED,
        )
        sibling = Occurrence.objects.create(
            activity=production, label="Édition suivante", start_at=when + timedelta(days=1),
            status=OccurrenceStatus.SCHEDULED,
        )
        foreign = Occurrence.objects.create(
            activity=other, label="Autre édition", start_at=when,
            status=OccurrenceStatus.SCHEDULED,
        )
        studio = reverse("presentations:studio", kwargs={"activity_id": production.pk})
        upload = reverse("presentations:media-upload", kwargs={"activity_id": production.pk})
        scoped_studio = f"{studio}?occurrence_id={edition.pk}"
        detail_url = self.depth("occurrence", edition.pk)

        detail = self.client.get(detail_url)
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Images de cette édition")
        self.assertContains(detail, scoped_studio)
        form = self.client.get(scoped_studio)
        self.assertEqual(form.status_code, 200)
        self.assertEqual(form.context["media_occurrence"], edition)
        self.assertContains(form, f'name="occurrence_id" value="{edition.pk}"')
        self.assertContains(form, detail_url)
        self.assertNotContains(form, "Modèles disponibles")
        self.assertEqual(form["Cache-Control"], "private, no-store")

        def image():
            buffer = BytesIO()
            Image.new("RGB", (4, 4), (130, 70, 35)).save(buffer, format="PNG")
            return SimpleUploadedFile("edition.png", buffer.getvalue(), content_type="image/png")

        def payload(occurrence, text):
            return {"image": image(), "occurrence_id": str(occurrence.pk),
                    "alt_text": text, "publish": "1"}

        field = PresentationAsset._meta.get_field("private_file")
        with patch.object(field, "storage", InMemoryStorage()):
            self.assertEqual(self.client.get(f"{studio}?occurrence_id={foreign.pk}").status_code, 404)
            self.assertEqual(self.client.get(f"{studio}?occurrence_id=invalid").status_code, 404)
            self.assertEqual(self.client.post(upload, payload(foreign, "Étrangère")).status_code, 404)
            self.assertEqual(PresentationMediaUse.objects.count(), 0)
            self.assertEqual(PresentationAsset.objects.count(), 0)

            created = self.client.post(upload, payload(edition, "Image de mardi"))
            self.assertRedirects(created, scoped_studio, fetch_redirect_response=False)
            media = PresentationMediaUse.objects.get(activity=production, occurrence=edition)
            self.assertEqual(media.state, PresentationMediaState.PUBLISHED)
            self.assertEqual(media.asset.owner_space_id, self.space.pk)
            self.assertTrue(media.asset.private_file)
            self.assertFalse(media.asset.file)
            self.assertContains(self.client.get(scoped_studio), "Image de mardi")
            self.assertNotContains(self.client.get(f"{studio}?occurrence_id={sibling.pk}"),
                                   "Image de mardi")
            self.assertContains(self.client.get(studio), "Image de mardi")
            self.assertEqual(PresentationMediaUse.objects.filter(occurrence__isnull=True).count(), 0)
            delivery = reverse("presentations:published-media-file", kwargs={"use_id": media.pk})
            self.assertContains(self.client.get(detail_url), delivery)
            delivered = self.client.get(delivery)
            self.assertEqual(delivered.status_code, 200)
            self.assertEqual(delivered["Content-Type"], "image/png")
            try:
                self.assertEqual(b"".join(delivered.streaming_content), image().read())
            finally:
                delivered.close()
            self.assertNotContains(self.client.get(self.depth("occurrence", sibling.pk)), delivery)
            self.assertNotContains(self.client.get(self.depth("activity", production.pk)), delivery)

            retire = reverse("presentations:media-retire", kwargs={
                "activity_id": production.pk, "use_id": media.pk,
            })
            self.assertEqual(self.client.post(retire, {"occurrence_id": sibling.pk}).status_code, 404)
            media.refresh_from_db()
            self.assertEqual(media.state, PresentationMediaState.PUBLISHED)

            mandate = grant_activity_role(profile=self.operator, activity=production,
                role_code=SystemRoleCode.ACTIVITY_MANAGER, granted_by=self.owner)
            self.client.force_login(self.operator)
            self.assertEqual(self.client.get(scoped_studio).status_code, 200)
            revoke_mandate(mandate=mandate, actor=self.owner)
            self.assertEqual(self.client.get(scoped_studio).status_code, 403)
            self.assertEqual(self.client.post(upload, payload(edition, "Révoquée")).status_code, 403)
            self.assertEqual(self.client.post(retire, {"occurrence_id": edition.pk}).status_code, 403)
            self.assertEqual(PresentationMediaUse.objects.count(), 1)

            self.client.force_login(self.owner)
            retired = self.client.post(retire, {"occurrence_id": edition.pk})
            self.assertRedirects(retired, scoped_studio, fetch_redirect_response=False)
            media.refresh_from_db()
            self.assertEqual(media.state, PresentationMediaState.RETIRED)
            self.assertNotContains(self.client.get(detail_url), delivery)
            self.assertEqual(self.client.get(delivery).status_code, 404)

        production.refresh_from_db()
        edition.refresh_from_db()
        self.assertEqual(production.status, ActivityStatus.PUBLISHED)
        self.assertEqual(edition.status, OccurrenceStatus.SCHEDULED)
