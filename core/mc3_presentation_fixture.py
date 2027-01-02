"""Synthetic presentation asset restoration evidence; no production files."""
import hashlib
import io
import json
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import UserProfile
from activities.models import ActivityStatus, ActivityVisibility
from activities.services import create_activity
from presentations.asset_models import PresentationAsset
from presentations.asset_services import create_presentation_asset
from presentations.media_models import PresentationMediaPurpose, PresentationMediaUse, PresentationMediaState
from presentations.media_services import (
    associate_presentation_media, publish_presentation_media, retire_presentation_media,
)
from presentations.storage import PrivatePresentationStorage


def _image(color):
    stream = io.BytesIO()
    Image.new("RGB", (2, 2), color=color).save(stream, format="PNG")
    return SimpleUploadedFile("fixture.png", stream.getvalue(), content_type="image/png")


def _entry(use, *, protected):
    asset = use.asset
    field = asset.private_file if protected else asset.file
    with field.open("rb") as stream:
        body = stream.read()
    digest = hashlib.sha256(body).hexdigest()
    assert asset.checksum == digest and asset.size == len(body)
    return {
        "kind": "presentation", "id": str(use.pk), "asset_id": str(asset.pk),
        "activity_id": str(use.activity_id), "owner": str(asset.owner_profile_id),
        "store": "private_presentation_assets" if protected else "media",
        "name": field.name, "protected": protected, "sha256": digest,
        "size": len(body), "state": use.state, "alt_text": use.alt_text,
        "published_at": use.published_at.isoformat(),
    }


def verify_presentation_manifest(manifest_path, root):
    root = Path(root).resolve()
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    assert settings.IS_TEST
    assert Path(settings.MEDIA_ROOT).resolve() == root / "media"
    for entry in manifest:
        use = PresentationMediaUse.objects.select_related("asset", "activity").get(pk=entry["id"])
        asset = use.asset
        assert str(asset.pk) == entry["asset_id"]
        assert str(use.activity_id) == entry["activity_id"]
        assert str(asset.owner_profile_id) == str(use.activity.owner_profile_id) == entry["owner"]
        assert asset.owner_space_id is None and use.activity.space_id is None
        assert use.state == entry["state"]
        assert use.alt_text == entry["alt_text"]
        assert use.published_at.isoformat() == entry["published_at"]
        assert asset.checksum == entry["sha256"] and asset.size == entry["size"]
        assert asset.mime_type == "image/png"
        if entry["protected"]:
            assert bool(asset.private_file) and not asset.file
            field = asset.private_file
            # Independent stores may reuse the same relative name.
            public_path = root / "media" / entry["name"]
            if public_path.exists():
                assert hashlib.sha256(public_path.read_bytes()).hexdigest() != entry["sha256"]
            try:
                field.url
            except ValueError:
                pass
            else:
                raise AssertionError("Protected Presentation asset has a direct storage URL.")
        else:
            # Legacy storage remains a distinct physical reference. No
            # private-URL or access guarantee is inferred from the legacy file.
            assert bool(asset.file) and not asset.private_file
            field = asset.file
        assert field.name == entry["name"]
        assert Path(field.storage.path(field.name)).resolve() == (root / entry["store"] / entry["name"]).resolve()
        with field.open("rb") as stream:
            body = stream.read()
        assert len(body) == entry["size"] and hashlib.sha256(body).hexdigest() == entry["sha256"]
        url = reverse("presentations:published-media-file", kwargs={"use_id": use.pk})
        for actor in (None, asset.owner_profile):
            client = Client()
            if actor is not None:
                client.force_login(actor)
            response = client.get(url)
            try:
                if entry["state"] == PresentationMediaState.PUBLISHED:
                    assert response.status_code == 200
                    assert response["Cache-Control"] == "private, no-store, max-age=0"
                    assert response["X-Content-Type-Options"] == "nosniff"
                    assert b"".join(response.streaming_content) == body
                else:
                    assert response.status_code == 404
            finally:
                response.close()
    for store in ("private_presentation_assets", "media"):
        actual = {
            file.relative_to(root / store).as_posix()
            for file in (root / store).rglob("*") if file.is_file()
        }
        expected = {entry["name"] for entry in manifest if entry["store"] == store}
        assert actual == expected
    assert Client().get("/api/v1/readiness/").json() == {"status": "ready"}
    return len(manifest)


@contextmanager
def synthetic_presentation_fixture(test, source, manifest_path):
    with override_settings(MEDIA_ROOT=source / "media"):
        private_storage = PrivatePresentationStorage()
        test.assertEqual(Path(private_storage.location), source / "private_presentation_assets")
        test.assertEqual(Path(default_storage.location).resolve(), source / "media")
        with patch.object(PresentationAsset._meta.get_field("private_file"), "storage", private_storage):
            owner = get_user_model().objects.create_user(username="mc3-presentation-owner")
            UserProfile.objects.update_or_create(
                user=owner, defaults={"public_profile": True, "searchable": True},
            )
            activity = create_activity(
                owner_profile=owner, created_by=owner,
                status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC,
                title="Synthetic presentation restoration",
            )
            manifest = []
            for protected, retired, color in (
                (True, False, "red"), (True, True, "green"), (False, False, "blue"),
            ):
                asset = create_presentation_asset(
                    actor=owner, uploaded_file=_image(color), activity=activity, protected=protected,
                )
                use = associate_presentation_media(
                    actor=owner, activity=activity, asset=asset,
                    purpose=PresentationMediaPurpose.RECOGNIZE,
                    alt_text=f"Synthetic {color} presentation",
                )
                use = publish_presentation_media(actor=owner, media_use=use)
                if retired:
                    use = retire_presentation_media(actor=owner, media_use=use)
                manifest.append(_entry(use, protected=protected))
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            test.assertEqual(verify_presentation_manifest(manifest_path, source), 3)
            yield manifest
