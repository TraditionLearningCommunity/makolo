import json
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from accounts.merge_inventory import account_merge_inventory


class AccountMergeInventoryTests(SimpleTestCase):
    def test_runtime_inventory_contains_owner_and_historical_references(self):
        inventory = account_merge_inventory()
        rows = {row["key"]: row for row in inventory["relations"]}
        self.assertEqual(inventory["user_model"], "accounts.user")
        self.assertEqual(inventory["user_pk_kind"], "UUIDField")
        self.assertEqual(rows["authorization.mandate.profile"]["candidate"], "authority_review")
        self.assertEqual(rows["authorization.mandate.granted_by"]["candidate"], "historical")
        self.assertEqual(rows["personal_assets.personalasset.controller"]["on_delete"], "PROTECT")
        self.assertIn("accounts.user.groups", rows)
        self.assertTrue(any(row["auto_created"] for row in rows.values()))
        self.assertTrue(any(row["key"] == "accounts.user.metadata" for row in inventory["indirect_review"]))

    def test_command_json_is_schema_only_and_stable(self):
        output = StringIO()
        call_command("audit_account_merge", "--format=json", stdout=output)
        report = json.loads(output.getvalue())
        self.assertEqual(report, account_merge_inventory())
        self.assertTrue(report["unclassified"])

    def test_strict_command_reports_incomplete_classification(self):
        with self.assertRaises(CommandError):
            call_command("audit_account_merge", "--require-classified", stdout=StringIO())
