"""Opt-in PostgreSQL + associated files restoration laboratory (test data only)."""
import hashlib
import ipaddress
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import skipUnless
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from activities.models import Activity
from conversations.media_models import ConversationPointAttachment
from authorization.models import Role
from journeys.models import Journey
from journeys.collaboration_models import JourneyArtifact
from organizations.models import Organization
from personal_assets.models import PersonalAssetVersion
from preparation.models import ActivityResource
from presentations.asset_models import PresentationAsset
from test_support.authorization_catalog import restore_test_authority_catalog
from .test_mc3_associated_restore import synthetic_owner_fixture
from .mc3_presentation_fixture import synthetic_presentation_fixture
from .mc3_conversation_fixture import synthetic_conversation_fixture
from .mc3_journey_artifact_fixture import synthetic_journey_artifact_fixture
from .mc3_event_checkpoint_fixture import synthetic_event_checkpoint


def _os_environment():
    return {name: os.environ[name] for name in (
        "PATH", "SystemRoot", "WINDIR", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL",
    ) if name in os.environ}


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class _NativeRestoreHarness:
    def _run(self, command, *, env, timeout=300):
        result = subprocess.run(
            command, env=env, cwd=settings.BASE_DIR, capture_output=True,
            text=True, encoding="utf-8", check=False, timeout=timeout,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        return result.stdout

    def _restore_fixture(self, fixture, stores, expected_count, verifier_import, label, *, file_references=True):
        self.assertTrue(file_references or not stores)
        record_label = 'manifest references' if file_references else 'database checkpoint records'
        # Never use this harness with an application or real service database.
        self.assertTrue(settings.IS_TEST)
        self.assertFalse(connection.in_atomic_block)
        db = connection.settings_dict
        source_name = str(db["NAME"])
        self.assertRegex(source_name, r"^test_[A-Za-z0-9_]+$")
        self.assertIn(db["HOST"], ("127.0.0.1", "::1", "localhost"))
        self.assertTrue(db["USER"])
        for model in (get_user_model(), Organization, Activity, Journey, PersonalAssetVersion, ActivityResource, PresentationAsset, ConversationPointAttachment, JourneyArtifact):
            self.assertFalse(model.objects.exists(), "Expected empty synthetic fixture DB.")
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), inet_server_addr()::text, current_user, current_setting('server_version')")
            current, address, actor, server_version = cursor.fetchone()
        self.assertEqual(current, source_name)
        self.assertEqual(actor, db["USER"])
        self.assertIsNotNone(address)
        self.assertTrue(ipaddress.ip_address(address.split("/")[0]).is_loopback)
        host = str(ipaddress.ip_address(address.split("/")[0]))
        port = str(db["PORT"] or "5432")
        self.assertRegex(port, r"^[0-9]+$")
        # A new unpredictable name in the synthetic namespace. Never drop an
        # existing database if creation fails, and never restore with --clean.
        target_name = "test_makolo_mc3_restore_" + uuid4().hex
        self.assertNotEqual(target_name, source_name)
        tools = {name: shutil.which(name) for name in ("pg_dump", "pg_restore", "createdb", "dropdb")}
        self.assertTrue(all(tools.values()), "Native PostgreSQL client tools are required for an opted-in run.")
        pg_env = _os_environment()
        pg_env.update({
            "PGHOST": host, "PGPORT": port, "PGUSER": db["USER"],
            "PGPASSWORD": db["PASSWORD"] or "", "PGCONNECT_TIMEOUT": "5",
        })
        # Connection is restricted to an already verified loopback cluster.
        if db["OPTIONS"].get("sslmode"):
            pg_env["PGSSLMODE"] = db["OPTIONS"]["sslmode"]
        if db["OPTIONS"].get("sslrootcert"):
            pg_env["PGSSLROOTCERT"] = db["OPTIONS"]["sslrootcert"]
        if not Role.objects.exists():
            restore_test_authority_catalog()

        with tempfile.TemporaryDirectory(prefix="makolo-mc3-pg-") as directory:
            root = Path(directory).resolve()
            source, backup, target = (root / name for name in ("source", "backup", "restored"))
            for path in (source, backup, target):
                path.mkdir()
            manifest_path = backup / "synthetic-owner-manifest.json"
            archive = backup / "makolo-test.dump"
            with fixture(self, source, manifest_path) as manifest:
                self.assertEqual(len(manifest), expected_count)
                recovery_point = timezone.now()
                self._run([
                    tools["pg_dump"], "--no-password", "--format=custom",
                    "--no-owner", "--no-privileges", "--file", str(archive),
                    "--dbname", source_name,
                ], env=pg_env)
                self.assertGreater(archive.stat().st_size, 0)
                self._run([tools["pg_restore"], "--list", str(archive)], env=pg_env)
                for store in stores:
                    shutil.copytree(source / store, backup / store)
            dump_digest = _sha256(archive)
            # Manifest is local synthetic provenance, not production metadata.
            client_version = self._run([tools["pg_dump"], "--version"], env=pg_env).strip()
            provenance = {
                "declared_candidate_sha": os.environ.get("MAKOLO_MC3_SHA", ""),
                "postgresql_server": server_version,
                "pg_dump": client_version,
                "recovery_point_utc": recovery_point.isoformat(),
                "archive_bytes": archive.stat().st_size,
                "archive_sha256": dump_digest,
                "owner_manifest_sha256": _sha256(manifest_path),
                "references": len(manifest) if file_references else 0,
                "database_checkpoint_records": 0 if file_references else len(manifest),
            }
            (backup / "provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
            created = False
            restore_started = timezone.now()
            started = time.monotonic()
            try:
                self._run([
                    tools["createdb"], "--no-password", "--template=template0", target_name,
                ], env=pg_env)
                created = True
                self.assertEqual(_sha256(archive), dump_digest)
                self._run([
                    tools["pg_restore"], "--no-password", "--exit-on-error",
                    "--no-owner", "--no-privileges", "--dbname", target_name, str(archive),
                ], env=pg_env)
                # Database-only restoration cannot supply the owner files.
                if file_references:
                    self.assertTrue(all(
                        not (target / row["store"] / row["name"]).exists() for row in manifest
                    ))
                for store in stores:
                    shutil.copytree(backup / store, target / store)
                child_env = _os_environment()
                child_env.update({
                    "DJANGO_ENV": "test", "DJANGO_DEBUG": "False",
                    "DJANGO_ALLOWED_HOSTS": "127.0.0.1,localhost,testserver",
                    "DJANGO_DATABASE_ENGINE": "postgresql", "DJANGO_DATABASE_NAME": target_name,
                    "DJANGO_DATABASE_USER": db["USER"], "DJANGO_DATABASE_PASSWORD": db["PASSWORD"] or "",
                    "DJANGO_DATABASE_HOST": host, "DJANGO_DATABASE_PORT": port,
                    "DJANGO_DATABASE_CONN_MAX_AGE": "0",
                    "DJANGO_MEDIA_ROOT": str(target / "media"),
                    "DJANGO_STATIC_ROOT": str(target / "staticfiles"),
                    "DJANGO_DEFAULT_STORAGE_BACKEND": "django.core.files.storage.FileSystemStorage",
                    "MAKOLO_FIREBASE_PUSH_ENABLED": "False", "PAYMENTS_SANDBOX_ENABLED": "True",
                    "MAKOLO_PUBLIC_BASE_URL": "http://127.0.0.1:9999",
                    "PYTHONIOENCODING": "utf-8",
                    "MAKOLO_MC3_PG_LAB": "1",
                })
                if db["OPTIONS"].get("sslmode"):
                    child_env["DJANGO_DATABASE_SSLMODE"] = db["OPTIONS"]["sslmode"]
                if db["OPTIONS"].get("sslrootcert"):
                    child_env["DJANGO_DATABASE_SSLROOTCERT"] = db["OPTIONS"]["sslrootcert"]
                (target / "staticfiles").mkdir()
                check_code = (
                    "from django.conf import settings; from django.db import connection; "
                    f"assert settings.IS_TEST and connection.vendor == 'postgresql' and connection.settings_dict['NAME'] == {target_name!r}; "
                    f"{verifier_import}; "
                    f"assert verify_manifest({str(manifest_path)!r}, {str(target)!r}) == {expected_count}"
                )
                for command in (["migrate", "--check"], ["check"], ["shell", "-c", check_code]):
                    self._run([sys.executable, "manage.py", *command], env=child_env)
                elapsed = time.monotonic() - started
                point_age = (restore_started - recovery_point).total_seconds()
                self.assertEqual(_sha256(manifest_path), provenance["owner_manifest_sha256"])
                print(
                    f"MC3 PostgreSQL synthetic: {client_version}; server {server_version}; "
                    f"declared candidate {provenance['declared_candidate_sha'] or 'not supplied'}; "
                    f"dump {provenance['archive_bytes']} bytes sha256 {dump_digest}; "
                    f"recovery-point age {point_age:.3f}s; restore-to-verification {elapsed:.3f}s; "
                    f"{label}: {expected_count}/{expected_count} {record_label}; "
                    "zero omissions at the quiescent fixture checkpoint."
                )
            finally:
                if created:
                    self._run([tools["dropdb"], "--no-password", target_name], env=pg_env)


@skipUnless(
    connection.vendor == "postgresql" and os.environ.get("MAKOLO_MC3_PG_LAB") == "1",
    "Explicit opt-in on a disposable local PostgreSQL test cluster required",
)
class AssociatedPostgreSQLRestoreTests(_NativeRestoreHarness, TransactionTestCase):
    def test_native_postgresql_dump_restore_with_associated_owner_files(self):
        self._restore_fixture(
            synthetic_owner_fixture, ("private_media", "private_resources"), 5,
            "from core.test_mc3_associated_restore import verify_fixture_manifest as verify_manifest",
            "Personal Assets and Preparation",
        )


@skipUnless(
    connection.vendor == "postgresql" and os.environ.get("MAKOLO_MC3_PG_LAB") == "1",
    "Explicit opt-in on a disposable local PostgreSQL test cluster required",
)
class PresentationPostgreSQLRestoreTests(_NativeRestoreHarness, TransactionTestCase):
    def test_native_postgresql_restore_preserves_presentation_and_legacy_files(self):
        self._restore_fixture(
            synthetic_presentation_fixture, ("private_presentation_assets", "media"), 3,
            "from core.mc3_presentation_fixture import verify_presentation_manifest as verify_manifest",
            "Presentation protected and legacy",
        )


@skipUnless(
    connection.vendor == "postgresql" and os.environ.get("MAKOLO_MC3_PG_LAB") == "1",
    "Explicit opt-in on a disposable local PostgreSQL test cluster required",
)
class ConversationPostgreSQLRestoreTests(_NativeRestoreHarness, TransactionTestCase):
    def test_native_postgresql_restore_preserves_conversation_attachments(self):
        self._restore_fixture(
            synthetic_conversation_fixture, ("private_media",), 2,
            "from core.mc3_conversation_fixture import verify_conversation_manifest as verify_manifest",
            "Conversation owner attachments",
        )


@skipUnless(
    connection.vendor == "postgresql" and os.environ.get("MAKOLO_MC3_PG_LAB") == "1",
    "Explicit opt-in on a disposable local PostgreSQL test cluster required",
)
class JourneyArtifactPostgreSQLRestoreTests(_NativeRestoreHarness, TransactionTestCase):
    def test_native_postgresql_restore_preserves_journey_artifact_versions(self):
        self._restore_fixture(
            synthetic_journey_artifact_fixture, ("private_media",), 3,
            "from core.mc3_journey_artifact_fixture import verify_journey_artifact_manifest as verify_manifest",
            "Journey Artifact versions and export restrictions",
        )


@skipUnless(connection.vendor == "sqlite", "SQLite fixture check only")
class JourneyArtifactRestoreFixtureTests(TestCase):
    def test_journey_artifact_restore_manifest_source(self):
        self.assertTrue(settings.IS_TEST)
        self.assertTrue(str(connection.settings_dict["NAME"]).startswith("file:memorydb_"))
        with tempfile.TemporaryDirectory(prefix="makolo-mc3-artifact-fixture-") as directory:
            root = Path(directory)
            with synthetic_journey_artifact_fixture(self, root, root / "manifest.json") as manifest:
                self.assertEqual(len(manifest), 3)


@skipUnless(
    connection.vendor == "postgresql" and os.environ.get("MAKOLO_MC3_PG_LAB") == "1",
    "Explicit opt-in on a disposable local PostgreSQL test cluster required",
)
class DomainEventCheckpointPostgreSQLRestoreTests(_NativeRestoreHarness, TransactionTestCase):
    def test_native_postgresql_restore_resumes_partial_domain_event_consumption(self):
        self._restore_fixture(
            synthetic_event_checkpoint, (), 4,
            "from core.mc3_event_checkpoint_fixture import verify_event_checkpoint as verify_manifest",
            "Domain Events recovery", file_references=False,
        )


@skipUnless(connection.vendor == "sqlite", "SQLite fixture check only")
class DomainEventCheckpointFixtureTests(TestCase):
    def test_domain_event_checkpoint_reconciliation(self):
        from .mc3_event_checkpoint_fixture import verify_event_checkpoint
        self.assertTrue(settings.IS_TEST)
        self.assertTrue(str(connection.settings_dict["NAME"]).startswith("file:memorydb_"))
        with tempfile.TemporaryDirectory(prefix="makolo-mc3-event-checkpoint-") as directory:
            root = Path(directory)
            manifest = root / "manifest.json"
            with synthetic_event_checkpoint(self, root, manifest):
                self.assertEqual(verify_event_checkpoint(manifest, root), 4)
