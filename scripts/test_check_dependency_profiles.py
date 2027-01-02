import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.check_dependency_profiles import (
    ACQUISITION_PACKAGES,
    WORKER_MODULES,
    check_runtime_boundary,
    isolated_environment,
)


class RuntimeDependencyBoundaryTests(unittest.TestCase):
    def test_clean_web_profile_accepts_storage_imports(self):
        check_runtime_boundary(lambda name: None, ["observer.django_app.models", "resolver.contracts"])

    def test_each_acquisition_package_is_rejected_even_if_not_imported(self):
        for package in ACQUISITION_PACKAGES:
            with self.subTest(package=package):
                with self.assertRaisesRegex(SystemExit, package):
                    check_runtime_boundary(lambda name: object() if name == package else None, [])

    def test_each_worker_runtime_and_submodule_are_rejected(self):
        for worker in WORKER_MODULES:
            for module in (worker, worker + ".submodule"):
                with self.subTest(module=module):
                    with self.assertRaisesRegex(SystemExit, worker):
                        check_runtime_boundary(lambda name: None, [module])

    def test_probe_environment_cannot_inherit_remote_db_or_provider(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict("os.environ", {
                "DATABASE_URL": "postgres://invalid.example.test/real",
                "DJANGO_ENV": "production",
                "DJANGO_DB_PATH": "/persistent/db.sqlite3",
                "MAKOLO_MARK_AUDIO_TRANSCRIBER": "external.provider",
                "OPENAI_API_KEY": "not-a-real-key",
            }):
                sandbox = Path(directory)
                env = isolated_environment(sandbox)
                self.assertEqual(env["DJANGO_ENV"], "test")
                self.assertEqual(env["DJANGO_DATABASE_ENGINE"], "sqlite")
                self.assertEqual(Path(env["DJANGO_DB_PATH"]).parent, sandbox)
                for key in ("DATABASE_URL", "MAKOLO_MARK_AUDIO_TRANSCRIBER", "OPENAI_API_KEY"):
                    self.assertNotIn(key, env)
