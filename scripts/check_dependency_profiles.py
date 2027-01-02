"""Static manifest and optional isolated Web/startup boundary checks.

The web-only probe deliberately fails if auxiliary acquisition packages are
installed or a worker runtime is imported by the HTTP/ASGI entry points.
It is not a dependency security audit or a database recipe.
"""

import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
ACQUISITION_PACKAGES = ("crawlee", "playwright", "browserforge", "tldextract")
WORKER_MODULES = (
    "observer.django_runtime",
    "prospector.django_runtime",
    "interpreter.django_runtime",
    "resolver.django_runtime",
    "mayele",
)
# These models and app labels still belong to the shared Django migration
# graph. Runtime autonomy does not license removing their registrations.
STORAGE_MODELS = {
    "prospector_storage": "ProspectorFrontierEntry",
    "observer_storage": "Observation",
    "interpreter_storage": "InterpretationRun",
    "resolver_storage": "ResolutionRun",
    "intelligence": "ProviderConnection",
}


def lines(name: str) -> list[str]:
    return [
        line.strip()
        for line in (ROOT / name).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def check_manifests() -> None:
    base = lines("requirements.txt")
    agents = lines("requirements-agents.txt")

    for forbidden in ACQUISITION_PACKAGES:
        if any(forbidden in line.lower() for line in base):
            raise SystemExit(
                f"{forbidden} must not be installed by the Web/server requirements.txt profile"
            )

    if "-r requirements.txt" not in agents:
        raise SystemExit("requirements-agents.txt must extend requirements.txt")
    if "tldextract==5.3.2" not in agents:
        raise SystemExit("requirements-agents.txt must pin tldextract for Prospecteur domain scope")
    if "crawlee[playwright]==1.10.1" not in agents:
        raise SystemExit("requirements-agents.txt must pin the tested Crawlee Playwright extra")

    print("runtime dependency profiles: ok")


def check_runtime_boundary(find_spec, loaded_modules) -> None:
    for name in ACQUISITION_PACKAGES:
        if find_spec(name) is not None:
            raise SystemExit(f"web-only profile unexpectedly contains {name}")
    for name in WORKER_MODULES:
        if any(
            module == name or module.startswith(name + ".")
            for module in loaded_modules
        ):
            raise SystemExit(f"HTTP entry point unexpectedly loaded auxiliary runtime {name}")


def isolated_environment(root: Path) -> dict[str, str]:
    # Do not reuse a developer's provider, database, production or storage
    # configuration. Retain only OS/interpreter resources needed for spawn.
    keep = ("PATH", "SystemRoot", "WINDIR", "COMSPEC", "PATHEXT", "SYSTEMDRIVE", "LANG", "LC_ALL", "LC_CTYPE")
    env = {key: os.environ[key] for key in keep if key in os.environ}
    for directory in ("media", "logs", "static", "observer", "home", "temp"):
        (root / directory).mkdir()
    env.update(
        DJANGO_SETTINGS_MODULE="config.settings",
        DJANGO_ENV="test",
        DJANGO_DATABASE_ENGINE="sqlite",
        DJANGO_DB_PATH=str(root / "db.sqlite3"),
        DJANGO_MEDIA_ROOT=str(root / "media"),
        DJANGO_LOG_DIR=str(root / "logs"),
        DJANGO_STATIC_ROOT=str(root / "static"),
        MAKOLO_OBSERVER_ARTIFACT_ROOT=str(root / "observer"),
        CONVERSATIONS_REALTIME_ENABLED="False",
        HOME=str(root / "home"),
        USERPROFILE=str(root / "home"),
        TMPDIR=str(root / "temp"),
        TEMP=str(root / "temp"),
        TMP=str(root / "temp"),
        PYTHONDONTWRITEBYTECODE="1",
    )
    return env


def verify_web_runtime() -> None:
    # Use a clean subprocess because Django settings/apps initialize once per
    # process. The probe never starts a server, worker or external service.
    with tempfile.TemporaryDirectory(prefix="makolo-web-profile-") as temp:
        env = isolated_environment(Path(temp))
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--_web-probe"],
            cwd=ROOT,
            env=env,
            check=False,
        )
        if result.returncode:
            raise SystemExit(result.returncode)


def _web_probe() -> None:
    # Internal subprocess only. Reject direct use with non-isolated settings.
    if os.environ.get("DJANGO_ENV") != "test" or os.environ.get("DJANGO_DATABASE_ENGINE") != "sqlite":
        raise SystemExit("web probe requires isolated Django test settings")
    if os.environ.get("DATABASE_URL"):
        raise SystemExit("web probe refuses a remote database")
    check_runtime_boundary(importlib.util.find_spec, sys.modules)
    sys.path.insert(0, str(ROOT))

    # Import entry points without network calls or external-process startup.
    def block_external_activity(event, args):
        if event in ("socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system"):
            raise RuntimeError(f"HTTP startup attempted external activity: {event}")

    sys.addaudithook(block_external_activity)
    import config.wsgi
    import config.asgi
    from django.apps import apps
    from django.urls import get_resolver

    if not callable(config.wsgi.application) or not callable(config.asgi.application):
        raise SystemExit("web entry points did not initialize")
    if not get_resolver().url_patterns:
        raise SystemExit("web routes did not initialize")
    check_runtime_boundary(importlib.util.find_spec, sys.modules)
    for app, model in STORAGE_MODELS.items():
        apps.get_model(app, model)
    print("web startup: WSGI/ASGI and URL registry initialized without acquisition packages or worker runtimes")
    print("web startup: actor storage models preserved")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-web-runtime", action="store_true")
    parser.add_argument("--_web-probe", action="store_true", help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options._web_probe:
        _web_probe()
        return
    check_manifests()
    if options.verify_web_runtime:
        verify_web_runtime()


if __name__ == "__main__":
    main()
