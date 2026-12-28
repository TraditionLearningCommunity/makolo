#!/bin/bash
set -euo pipefail
ROOT="/workspace/shared/makolo-qual/repo"
WEB="/workspace/shared/makolo-qual/web"
export DJANGO_ENV=e2e DJANGO_DEBUG=False DJANGO_SECRET_KEY=makolo-qualification-local-synthetic-2026 DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
export DJANGO_DATABASE_ENGINE=sqlite DJANGO_DB_PATH="$WEB/db.sqlite3" DJANGO_EMAIL_FILE_PATH="$WEB/email" DJANGO_STATIC_ROOT="$WEB/staticfiles" DJANGO_MEDIA_ROOT="$WEB/media"
export MAKOLO_PUBLIC_BASE_URL=http://127.0.0.1:8765 PAYMENTS_SANDBOX_ENABLED=True PAYMENTS_WEBHOOK_SECRET=makolo-qualification-test-only
export PLAYWRIGHT_BASE_URL=http://127.0.0.1:8765 PYTHONDONTWRITEBYTECODE=1
cd "$ROOT"
PY=/workspace/shared/makolo-qual/venv/bin/python
if [ "${1:-prep}" = "client" ]; then shift; export PYTHONPATH="$ROOT"; exec "$PY" "$WEB/qualify_client.py" "$@"; fi
if [ "${1:-prep}" = "serve" ]; then exec "$PY" manage.py runserver 127.0.0.1:8765 --noreload; fi
"$PY" manage.py migrate --noinput
"$PY" manage.py prepare_e2e
"$PY" manage.py shell -c 'from accounts.models import User; from authorization.constants import SystemRoleCode; from authorization.services import grant_activity_role; from events.models import Event; scanner = User.objects.get(email="scanner@e2e.makolo.test"); event = Event.objects.select_related("activity","organizer").get(slug="festival-makolo-e2e"); grant_activity_role(profile=scanner, activity=event.activity, role_code=SystemRoleCode.ACTIVITY_SCANNER, granted_by=event.organizer, source="e2e-fixture")'
"$PY" manage.py shell -c 'import importlib; from django.apps import apps; importlib.import_module("authorization.migrations.0015_dossier_scope").seed_dossier_authority(apps,None)'
for i in transport discovery services subscriptions m2 m4 m8c; do "$PY" manage.py "prepare_${i}_e2e"; done
"$PY" manage.py collectstatic --noinput
"$PY" scripts/validate_static_manifest.py
