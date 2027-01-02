from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import CommandError
from django.test import SimpleTestCase

from core.management.commands.prepare_e2e import Command
from core.platform_recipe_seed import require_fresh_platform_recipe_database


class PlatformRecipeGuardTests(SimpleTestCase):
    def test_unsafe_settings_and_existing_accounts_are_rejected_before_flush(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "recipe.sqlite3"
            good = dict(IS_E2E=True, DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": path}},
                BASE_DIR=Path(tmp), MAKOLO_FIREBASE_PUSH_ENABLED=False, PAYMENTS_SANDBOX_ENABLED=True,
                EMAIL_BACKEND="django.core.mail.backends.filebased.EmailBackend",
                STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"}},
                MEDIA_ROOT=path.parent / "media", EMAIL_FILE_PATH=path.parent / "emails")
            with patch.dict("os.environ", {"DJANGO_DB_PATH": str(path),
                    "DJANGO_MEDIA_ROOT": str(path.parent / "media"),
                    "DJANGO_EMAIL_FILE_PATH": str(path.parent / "emails")}, clear=True):
                for changed in (
                    {"IS_E2E": False}, {"MAKOLO_FIREBASE_PUSH_ENABLED": True}, {"PAYMENTS_SANDBOX_ENABLED": False},
                    {"EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend"},
                    {"STORAGES": {"default": {"BACKEND": "remote.Storage"}}},
                    {"MEDIA_ROOT": path.parent.parent / "outside"},
                    {"DATABASES": {"default": {"ENGINE": "django.db.backends.postgresql", "NAME": path}}},
                    {"DATABASES": {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": path.with_name("other.sqlite3")}}},
                ):
                    with self.subTest(changed=changed), patch("core.platform_recipe_seed.settings", SimpleNamespace(**(good | changed))):
                        with self.assertRaises(CommandError):
                            require_fresh_platform_recipe_database()
                with patch("core.platform_recipe_seed.settings", SimpleNamespace(**good)),                         patch("core.platform_recipe_seed.User.objects.exists", return_value=True):
                    with self.assertRaises(CommandError):
                        require_fresh_platform_recipe_database()
                with patch("core.platform_recipe_seed.settings", SimpleNamespace(**good)),                         patch("core.platform_recipe_seed.User.objects.exists", return_value=False):
                    require_fresh_platform_recipe_database()
        with patch("core.management.commands.prepare_e2e.settings", SimpleNamespace(IS_E2E=True)),                 patch("core.platform_recipe_seed.require_fresh_platform_recipe_database", side_effect=CommandError("unsafe")),                 patch("core.management.commands.prepare_e2e.call_command") as flush:
            with self.assertRaises(CommandError):
                Command().handle(platform_recipe=True)
            flush.assert_not_called()
