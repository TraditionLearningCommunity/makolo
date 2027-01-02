import json

from django.core.management.base import BaseCommand, CommandError

from accounts.merge_inventory import account_merge_inventory


class Command(BaseCommand):
    help = "Inventaire en lecture seule des références au Profile canonique."

    def add_arguments(self, parser):
        parser.add_argument("--format", dest="output_format", choices=["text", "json"], default="text")
        parser.add_argument(
            "--require-classified", action="store_true",
            help="Échoue si une relation directe n'a pas de classification candidate ou si une entrée est obsolète.",
        )

        parser.add_argument(
            "--require-indirect-classified", action="store_true",
            help="Échoue si un champ JSON/générique n'a pas d'orientation candidate ou si le registre est obsolète. Ne certifie pas sa fermeture.",
        )

    def handle(self, *args, **options):
        inventory = account_merge_inventory()
        if options["output_format"] == "json":
            self.stdout.write(json.dumps(inventory, ensure_ascii=False, indent=2))
        else:
            self.stdout.write(
                f'{inventory["user_model"]}.{inventory["user_pk"]} '
                f'({inventory["user_pk_kind"]}) — {inventory["registered_models"]} modèles'
            )
            for row in inventory["relations"]:
                self.stdout.write(
                    f'{row["key"]} -> {row["target"]} | '
                    f'{row["kind"]} | {row["on_delete"] or "-"} | {row["candidate"]}'
                )
            self.stdout.write(f'Relations: {len(inventory["relations"])}')
            self.stdout.write(f'Non classifiées: {len(inventory["unclassified"])}')
            self.stdout.write(f'Champs indirects à examiner: {len(inventory["indirect_review"])}')
            for candidate, count in inventory["indirect_candidates_by_category"].items():
                self.stdout.write(f"Indirects {candidate}: {count}")
            for row in inventory["unclassified_indirect"]:
                self.stdout.write(f'Indirect non classifié: {row["key"]} ({row["kind"]})')
            for row in inventory["stale_indirect_candidates"]:
                self.stdout.write(f'Indirect obsolète: {row["key"]} ({row["kind"]})')
            for key in inventory["stale_candidates"]:
                self.stdout.write(f'Classification obsolète: {key}')
            self.stdout.write("Aucune donnée métier modifiée. Une classification candidate ne permet pas une fusion.")
        if options["require_classified"] and (
            inventory["unclassified"] or inventory["stale_candidates"]
        ):
            raise CommandError("L'inventaire des relations directes n'est pas entièrement classifié.")
        if options["require_indirect_classified"] and (
            inventory["unclassified_indirect"] or inventory["stale_indirect_candidates"]
        ):
            raise CommandError("L'inventaire indirect n'est pas entièrement orienté.")
