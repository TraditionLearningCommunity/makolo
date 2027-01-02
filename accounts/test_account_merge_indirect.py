from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from accounts.merge_indirect_inventory import INDIRECT_RULES, classify_indirect
from accounts.merge_inventory import account_merge_inventory


class AccountMergeIndirectTests(SimpleTestCase):
    # SimpleTestCase disallows database queries. This inventory must not scan
    # sensitive values even to determine whether a payload contains a UUID.
    def test_all_current_indirect_fields_are_routed_but_not_closed(self):
        inventory = account_merge_inventory()
        current = inventory["indirect_review"]
        self.assertEqual(inventory["unclassified_indirect"], [])
        self.assertEqual(inventory["stale_indirect_candidates"], [])
        self.assertEqual(len(current), len(INDIRECT_RULES))
        self.assertEqual(sum(inventory["indirect_candidates_by_category"].values()), len(current))
        self.assertEqual({row["closure"] for row in current}, {"OWNER_REVIEW_REQUIRED"})
        rows = {row["key"]: row["candidate"] for row in current}
        self.assertEqual(rows["sharing.passportsnapshot.payload"], "sealed_snapshot_preserve")
        self.assertEqual(rows["commerce.commerceorder.financial_snapshot"], "sealed_snapshot_preserve")
        self.assertEqual(rows["payments.ledgerentry.metadata"], "history_preserve")
        self.assertEqual(rows["accounts.usersession.metadata"], "security_no_copy")
        self.assertEqual(rows["crm.audiencesegment.custom_filters"], "authorization_config_review")
        self.assertEqual(rows["sharing.inboundcapturebundle.links"], "private_content_review")
        self.assertEqual(rows["core.domaineventoutbox.payload"], "event_queue_review")
        self.assertEqual(rows["observer_storage.observedreference.attributes"], "intelligence_preserved_out_of_scope")

    def test_schema_type_change_cannot_inherit_a_json_disposition(self):
        key = "accounts.user.metadata"
        inventory = classify_indirect([{"key": key, "kind": "GenericForeignKey"}])
        self.assertEqual(inventory["indirect_review"][0]["candidate"], "unclassified")
        self.assertIn({"key": key, "kind": "GenericForeignKey"}, inventory["unclassified_indirect"])
        self.assertIn({"key": key, "kind": "JSONField"}, inventory["stale_indirect_candidates"])

    def test_strict_indirect_command_fails_on_missing_or_stale_candidates(self):
        strict = {"stdout": StringIO(), "require_indirect_classified": True}
        call_command("audit_account_merge", **strict)
        for remove in (True, False):
            updated = dict(INDIRECT_RULES)
            if remove:
                updated.pop(("accounts.user.metadata", "JSONField"))
            else:
                updated[("accounts.user.nonexistent", "JSONField")] = "private_content_review"
            with patch.dict(INDIRECT_RULES, updated, clear=True):
                with self.assertRaises(CommandError):
                    call_command("audit_account_merge", **strict)
                # Existing direct-only gate retains its documented semantics.
                call_command("audit_account_merge", "--require-classified", stdout=StringIO())
