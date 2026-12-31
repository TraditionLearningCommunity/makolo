from __future__ import annotations

import os
import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import connection
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from demo_seed.common import SeedContext
from demo_seed.mobile_mature_universe import (
    MOBILE_MATURE_PERSONAS,
    seed_mobile_mature_universe,
)
from demo_seed.mobile_mature_validation import assert_mobile_mature_demo_coverage


TZ = ZoneInfo("Africa/Lubumbashi")


class Command(BaseCommand):
    help = "Seed only the self-contained Mobile Mature demo universe for Web/Flutter testing."

    def add_arguments(self, parser):
        parser.add_argument(
            "--as-of",
            required=True,
            help="Reference date in Africa/Lubumbashi (YYYY-MM-DD).",
        )
        parser.add_argument("--demo-password", default=None)
        now_mode = parser.add_mutually_exclusive_group()
        now_mode.add_argument("--enrich-now", action="store_true",
                              help="Add the dedicated non-destructive Now qualification corpus once.")
        now_mode.add_argument("--report-now", action="store_true",
                              help="Read actual admitted situations and coverage; does not reseed.")
        parser.add_argument("--expected-database", default=None,
                            help="Exact local SQLite pathname for explicit Now qualification.")

    def handle(self, *args, **options):
        if options["enrich_now"] or options["report_now"]:
            return self._now_mode(options)

        password = options["demo_password"] or os.environ.get("MAKOLO_DEMO_PASSWORD")
        if not password:
            raise CommandError("Set MAKOLO_DEMO_PASSWORD or pass --demo-password.")

        try:
            as_of = datetime.strptime(options["as_of"], "%Y-%m-%d").replace(
                hour=0,
                minute=0,
                second=0,
                microsecond=0,
                tzinfo=TZ,
            )
        except ValueError as exc:
            raise CommandError("--as-of doit utiliser le format YYYY-MM-DD.") from exc

        ctx = SeedContext(
            as_of=as_of,
            scale="beta",
            demo_password=password,
        )

        with transaction.atomic():
            seed_mobile_mature_universe(ctx)
            validation = assert_mobile_mature_demo_coverage()

        self.stdout.write(self.style.SUCCESS("Mobile mature demo seed complete"))
        self.stdout.write(f"As of: {as_of.date().isoformat()}")
        for label, amount in sorted(validation.items()):
            self.stdout.write(f"{label}: {amount}")
        self.stdout.write("Login:")
        self.stdout.write(f"  {MOBILE_MATURE_PERSONAS['primary']}")
        self.stdout.write("Password source accepted; value intentionally not printed.")

    def _now_mode(self, options):
        # Never let this opt-in corpus write to a remote or production database.
        # The old seed's public command remains unchanged.
        if not (settings.IS_DEVELOPMENT or settings.IS_TEST or settings.IS_E2E):
            raise CommandError("Recette Now : environnement local uniquement.")
        if connection.vendor != "sqlite" or not options["expected_database"]:
            raise CommandError("Recette Now : SQLite local et --expected-database obligatoires.")
        actual = Path(connection.settings_dict["NAME"]).resolve()
        expected = Path(options["expected_database"]).resolve()
        if actual != expected or not actual.is_file():
            raise CommandError("Recette Now : base SQLite existante différente de la référence.")
        if getattr(settings, "MAKOLO_FIREBASE_PUSH_ENABLED", False):
            raise CommandError("Recette Now : désactiver Firebase Push pour les données fictives.")
        if settings.EMAIL_BACKEND not in {
            "django.core.mail.backends.locmem.EmailBackend",
            "django.core.mail.backends.filebased.EmailBackend",
            "django.core.mail.backends.console.EmailBackend",
            "django.core.mail.backends.dummy.EmailBackend",
        }:
            raise CommandError("Recette Now : utiliser une messagerie locale sans livraison externe.")

        from demo_seed.mobile_mature_now import (
            NOW_SPACE_SLUG, NOW_PREFIX, enrich_mobile_mature_now,
            collect_mobile_mature_now_report, _persona,
        )
        from demo_seed.common import stable_uuid
        from organizations.models import Organization

        try:
            if options["enrich_now"]:
                primary, space, created = enrich_mobile_mature_now()
                self.stdout.write("Corpus ajouté." if created else "Corpus déjà présent : aucune modification.")
            else:
                with transaction.atomic():
                    primary = _persona("primary")
                    space = Organization.objects.filter(
                        pk=stable_uuid(f"{NOW_PREFIX}-space"), slug=NOW_SPACE_SLUG,
                        created_by=primary,
                    ).first()
                    if space is None:
                        raise ValidationError("Corpus Now non initialisé.")
            report = collect_mobile_mature_now_report(primary, space)
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc
        self.stdout.write(json.dumps(report, ensure_ascii=False, sort_keys=True))
        if any(report[key]["admitted"] < 50 for key in ("profile", "space")):
            self.stdout.write(self.style.WARNING(
                "Objectif de 50 situations non démontré par la projection actuelle. "
                "Consulter les familles, la couverture et la continuation ci-dessus."
            ))
