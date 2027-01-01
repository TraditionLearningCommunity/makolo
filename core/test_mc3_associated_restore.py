"""MC-3 laboratory proof: SQLite + associated private owner files, not production."""

import hashlib
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from activities.models import Occurrence
from activities.services import create_activity
from authorization.models import Role
from journeys.models import Journey, JourneyStatus, WorkflowKind
from journeys.storage import PrivateArtifactStorage
from personal_assets.models import PersonalAssetVersion
from personal_assets.services import (
    archive_personal_asset,
    create_personal_asset,
    create_personal_asset_version,
)
from preparation.models import ActivityResource, ResourceKind, ResourceVisibility
from preparation.services import create_resource, publish_resource, retire_resource
from preparation.storage import PrivateResourceStorage
from test_support.authorization_catalog import restore_test_authority_catalog


def _upload(label):
    return SimpleUploadedFile(
        "fixture.pdf", f"%PDF-1.4\nMC3-synthetic-{label}\n%%EOF\n".encode(),
        content_type="application/pdf",
    )


def _entry(item, store, kind, success_actor, refused_actors):
    with item.file.open("rb") as stream:
        body = stream.read()
    digest = hashlib.sha256(body).hexdigest()
    assert item.content_hash == digest
    assert item.size == len(body)
    return {
        "kind": kind, "id": str(item.pk), "store": store,
        "name": item.file.name, "sha256": digest, "size": len(body),
        "allowed": success_actor, "refused": refused_actors,
        "owner": str(item.asset.controller_id)
        if kind == "asset" else str(item.activity.owner_profile_id),
        "version": item.version, "supersedes": str(item.supersedes_id or ""),
        "status": ("archived" if item.asset.archived_at else "active")
        if kind == "asset" else item.status,
    }


def _get_download(actor, url):
    client = Client()
    client.force_login(get_user_model().objects.get(username=actor))
    response = client.get(url)
    try:
        body = b"".join(response.streaming_content) if response.streaming else None
        return response.status_code, response.get("Cache-Control"), body
    finally:
        response.close()


def verify_fixture_manifest(manifest_path, root):
    """Inspect five synthetic owner references in the currently selected DB."""
    root = Path(root).resolve()
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    assert settings.IS_TEST
    assert Path(settings.MEDIA_ROOT).resolve() == root / "media"
    assert not any((root / "media" / entry["name"]).exists() for entry in manifest)
    for entry in manifest:
        if entry["kind"] == "asset":
            item = PersonalAssetVersion.objects.select_related("asset").get(pk=entry["id"])
            owner = str(item.asset.controller_id)
            status = "archived" if item.asset.archived_at else "active"
            url = reverse("personal_assets:download", kwargs={"version_id": item.pk})
        else:
            item = ActivityResource.objects.select_related("activity").get(pk=entry["id"])
            owner = str(item.activity.owner_profile_id)
            status = item.status
            url = reverse("preparation:resource-download", kwargs={"resource_id": item.pk})
        assert owner == entry["owner"]
        assert item.version == entry["version"]
        assert str(item.supersedes_id or "") == entry["supersedes"]
        assert status == entry["status"]
        assert item.file.name == entry["name"]
        assert item.content_hash == entry["sha256"] and item.size == entry["size"]
        path = Path(item.file.storage.path(item.file.name)).resolve()
        assert path == (root / entry["store"] / entry["name"]).resolve()
        with item.file.open("rb") as stream:
            body = stream.read()
        assert len(body) == entry["size"]
        assert hashlib.sha256(body).hexdigest() == entry["sha256"]
        # The real owner storage never yields a public URL.
        try:
            item.file.url
        except ValueError:
            pass
        else:
            raise AssertionError("Private owner file unexpectedly has public URL")
        if entry["allowed"]:
            status_code, cache_control, downloaded = _get_download(entry["allowed"], url)
            assert status_code == 200 and cache_control == "private, no-store"
            assert downloaded == body
        for actor in entry["refused"]:
            status_code, _, _ = _get_download(actor, url)
            assert status_code in (403, 404), status_code
    for store in ("private_media", "private_resources"):
        actual = {
            file.relative_to(root / store).as_posix()
            for file in (root / store).rglob("*") if file.is_file()
        }
        expected = {entry["name"] for entry in manifest if entry["store"] == store}
        assert actual == expected
    assert Client().get("/api/v1/readiness/").json() == {"status": "ready"}
    return len(manifest)


@skipUnless(connection.vendor == "sqlite", "SQLite laboratory backup only")
class AssociatedRestoreTests(TransactionTestCase):
    def test_associated_private_owner_files_restore_with_database(self):
        self.assertTrue(settings.IS_TEST)
        self.assertTrue(str(connection.settings_dict["NAME"]).startswith("file:memorydb_"))
        # Earlier TransactionTestCase flushes retain migration history but
        # remove migration-seeded reference rows. Restore only the canonical
        # test catalogue on the still-empty fixture DB, as in prepare_e2e.
        if not Role.objects.exists():
            restore_test_authority_catalog()
        with tempfile.TemporaryDirectory(prefix="makolo-mc3-") as directory:
            root = Path(directory).resolve()
            source, backup, target = (root / name for name in ("source", "backup", "restored"))
            for path in (source, backup, target):
                path.mkdir()
            manifest_path = backup / "synthetic-owner-manifest.json"
            # Isolate both actual owner storage instances before creating files.
            with override_settings(MEDIA_ROOT=source / "media"):
                artifact_storage = PrivateArtifactStorage()
                resource_storage = PrivateResourceStorage()
                with (
                    patch.object(PersonalAssetVersion._meta.get_field("file"), "storage", artifact_storage),
                    patch.object(ActivityResource._meta.get_field("file"), "storage", resource_storage),
                ):
                    self.assertEqual(Path(artifact_storage.location), source / "private_media")
                    self.assertEqual(Path(resource_storage.location), source / "private_resources")
                    user = get_user_model()
                    operator = user.objects.create_user(username="mc3-controller")
                    participant = user.objects.create_user(username="mc3-participant")
                    user.objects.create_user(username="mc3-outsider")
                    asset = create_personal_asset(
                        controller=operator, subject_profile=participant,
                        title="Synthetic versioned document",
                    )
                    first = create_personal_asset_version(
                        actor=operator, asset=asset, uploaded_file=_upload("original"),
                    )
                    second = create_personal_asset_version(
                        actor=operator, asset=asset, uploaded_file=_upload("revision"),
                    )
                    archived_asset = create_personal_asset(
                        controller=operator, subject_profile=operator, title="Synthetic archive",
                    )
                    archived = create_personal_asset_version(
                        actor=operator, asset=archived_asset, uploaded_file=_upload("archive"),
                    )
                    archive_personal_asset(actor=operator, asset=archived_asset)
                    archived.refresh_from_db()
                    activity = create_activity(
                        owner_profile=operator, created_by=operator, title="Synthetic activity",
                    )
                    occurrence = Occurrence.objects.create(
                        activity=activity, label="Synthetic date",
                        start_at=timezone.now() + timedelta(days=4),
                    )
                    Journey.objects.create(
                        initiated_by=participant, beneficiary=participant, activity=activity,
                        occurrence=occurrence, workflow=WorkflowKind.RESERVATION,
                        status=JourneyStatus.CONFIRMED,
                    )

                    def resource(label):
                        row = create_resource(
                            activity=activity, actor=operator, key=label, title=label,
                            kind=ResourceKind.FILE, uploaded_file=_upload(label),
                            visibility=ResourceVisibility.PARTICIPANT,
                        )
                        return publish_resource(resource=row, actor=operator)

                    active_resource = resource("active")
                    retired_resource = retire_resource(
                        resource=resource("retired"), actor=operator,
                    )
                    manifest = [
                        _entry(first, "private_media", "asset", "mc3-controller", ["mc3-participant", "mc3-outsider"]),
                        _entry(second, "private_media", "asset", "mc3-controller", ["mc3-participant", "mc3-outsider"]),
                        _entry(archived, "private_media", "asset", None, ["mc3-controller", "mc3-outsider"]),
                        _entry(active_resource, "private_resources", "resource", "mc3-participant", ["mc3-outsider"]),
                        _entry(retired_resource, "private_resources", "resource", "mc3-controller", ["mc3-participant", "mc3-outsider"]),
                    ]
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                    self.assertEqual(verify_fixture_manifest(manifest_path, source), 5)
                    # Quiescent source: no mutation after this recovery point.
                    recovery_point = timezone.now()
                    output = io.StringIO()
                    call_command("backup_database", output_dir=backup, stdout=output)
                    db_backup = Path(output.getvalue().strip().splitlines()[-1])
                    for store in ("private_media", "private_resources"):
                        shutil.copytree(source / store, backup / store)

            restored_db = target / "restored.sqlite3"
            restore_started = timezone.now()
            started = time.monotonic()
            shutil.copy2(db_backup, restored_db)
            # A DB-only copy demonstrably lacks all five referenced files.
            self.assertTrue(all(
                not (target / row["store"] / row["name"]).exists() for row in manifest
            ))
            for store in ("private_media", "private_resources"):
                shutil.copytree(backup / store, target / store)
            with closing(sqlite3.connect(restored_db)) as db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

            # Fresh subprocess uses no inherited service configuration. Only
            # generic OS variables needed to execute the same local interpreter.
            env = {name: os.environ[name] for name in (
                "PATH", "SystemRoot", "WINDIR", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL",
            ) if name in os.environ}
            env.update({
                "DJANGO_ENV": "test", "DJANGO_DEBUG": "False",
                "DJANGO_ALLOWED_HOSTS": "127.0.0.1,localhost,testserver",
                "DJANGO_DATABASE_ENGINE": "sqlite", "DJANGO_DB_PATH": str(restored_db),
                "DJANGO_MEDIA_ROOT": str(target / "media"),
                "DJANGO_STATIC_ROOT": str(target / "staticfiles"),
                "DJANGO_DEFAULT_STORAGE_BACKEND": "django.core.files.storage.FileSystemStorage",
                "MAKOLO_FIREBASE_PUSH_ENABLED": "False", "PAYMENTS_SANDBOX_ENABLED": "True",
                "MAKOLO_PUBLIC_BASE_URL": "http://127.0.0.1:9999",
                "PYTHONIOENCODING": "utf-8",
            })
            (target / "staticfiles").mkdir()
            commands = [
                ["migrate", "--noinput"], ["migrate", "--check"], ["check"],
                ["shell", "-c", (
                    "from django.conf import settings; from pathlib import Path; "
                    f"assert Path(settings.DATABASES['default']['NAME']).resolve() == Path({str(restored_db)!r}).resolve(); "
                    "from core.test_mc3_associated_restore import verify_fixture_manifest; "
                    f"assert verify_fixture_manifest({str(manifest_path)!r}, {str(target)!r}) == 5"
                )],
            ]
            for command in commands:
                result = subprocess.run(
                    [sys.executable, "manage.py", *command], cwd=settings.BASE_DIR,
                    env=env, capture_output=True, text=True, encoding="utf-8", check=False,
                )
                self.assertEqual(result.returncode, 0, msg=result.stderr)
            elapsed = time.monotonic() - started
            point_age = (restore_started - recovery_point).total_seconds()
            print(
                f"MC3 synthetic: recovery-point age {point_age:.3f}s; "
                f"restore-to-verification {elapsed:.3f}s; 5/5 manifest references; "
                "zero of five manifest references omitted in the quiescent fixture."
            )
