"""Fictional export polls through the real CSV reader, ledger, and snapshot builder."""

import csv
import json
import os
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src.creative_signal import context, ledger
from src.creative_signal import performance_import as job
from src.creative_signal.contracts import ROOT, read


class DeliveryPoll(TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.inbox = self.home / "inbox"
        self.inbox.mkdir()
        self.inventory = self.home / "inventory.json"
        self.db = self.home / "history.sqlite"
        self.csv = self.inbox / "one.csv"
        self.pair = self.csv.with_suffix(".batch.json")
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        batch = ROOT / "examples/board/batch.json"
        self.inventory.write_bytes(batch.read_bytes())
        self.batch = read(batch)
        with batch.with_name("delivery.csv").open(encoding="utf8", newline="") as f:
            self.rows = list(csv.DictReader(f))
        self.network = self.enterContext(
            patch("socket.create_connection", side_effect=AssertionError("Network"))
        )
        self.addCleanup(self.network.assert_not_called)

    def poll(self):
        return job.import_inbox(
            self.brand, self.tax, self.db, self.inventory, self.inbox
        )

    def log(self, limit=20):
        return job.recent_imports(self.brand, self.tax, self.db, limit=limit)

    def write(self, rows, path=None):
        with (path or self.csv).open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)

    def snap(self, day="2026-05-02"):
        return ledger.snapshot(
            self.db, self.brand["workspace_id"], day, brand=self.brand, tax=self.tax
        )

    def test_empty_ignores_unpublished_and_nested_files(self):
        for name in (".tmp.csv", "x.csv.part", "one.batch.json", "old.txt"):
            (self.inbox / name).write_text("ignored")
        nested = self.inbox / "subfolder"
        nested.mkdir()
        self.write(self.rows, nested / "rows.csv")
        self.assertEqual(self.poll()["status"], "empty")
        self.assertFalse(self.log())
        self.assertFalse(self.db.exists())

    def test_replay_is_quiet_and_material_changes_reach_context(self):
        self.write(self.rows + [self.rows[0]])
        first = self.poll()
        self.assertEqual(first["status"], "updated")
        self.assertEqual(first["duplicate_rows"], 1)
        self.assertEqual(first["added"]["delivery"], len(self.rows))
        self.assertEqual(first["added"]["observations"], 6)
        self.assertFalse(first["network"])
        log = self.log()
        self.assertEqual(log[0]["data_through"], "2026-05-02")
        self.assertEqual(log[0]["source"], job.source_id(self.csv))
        self.assertEqual(log[0]["added"], first["added"])
        self.assertEqual(self.poll()["skipped_files"], 1)
        self.assertEqual(self.log(), log)
        self.assertEqual(self.poll()["status"], "unchanged")
        before = context.build(self.db, self.brand, self.tax, "2026-05-02")
        self.assertEqual(before, read(ROOT / "examples/context/context.json"))
        # An identical file with another name still cannot duplicate delivery.
        self.write(self.rows, self.inbox / "other.csv")
        self.assertEqual(self.poll()["added"]["delivery"], 0)
        self.assertEqual(
            context.build(self.db, self.brand, self.tax, "2026-05-02"), before
        )

    def test_later_cutoff_replaces_effective_data_preserving_old_history(self):
        r = self.rows[0]
        self.write([r])
        self.poll()
        before = self.snap()
        self.write([dict(r, spend="105.55", data_through="2026-05-03")])
        self.assertEqual(self.poll()["added"]["delivery"], 1)
        self.assertEqual(self.snap(), before)
        groups = [g for u in self.snap("2026-05-03")["revisions"] for g in u["scopes"]]
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["totals"]["spend"], "105.55")
        self.assertEqual(groups[0]["totals"]["rows"], 1)
        self.assertEqual(self.log(1)[0]["data_through"], "2026-05-03")

    def test_partial_scan_valid_files_commit_invalid_file_entirely_rejected(self):
        a, b, c = self.rows[:3]
        self.write([a])
        second = self.inbox / "two.csv"
        self.write([b, dict(a, spend="99.99")], second)
        report = self.poll()
        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["added"]["delivery"], 1)
        self.assertEqual(report["rejected_files"], 1)
        self.assertEqual(self.log()[0]["status"], "rejected")
        self.assertEqual(sum(self.log()[0]["added"].values()), 0)
        self.assertEqual(self.log()[0]["data_through"], None)
        self.assertEqual(
            sum(
                g["totals"]["rows"]
                for u in self.snap()["revisions"]
                for g in u["scopes"]
            ),
            1,
        )
        # An unchanged malformed file must not fill the history with repeated errors.
        self.assertEqual(self.poll()["status"], "partial")
        self.assertEqual(len(self.log()), 2)
        self.write([b, c], second)
        fixed = self.poll()
        self.assertEqual((fixed["imported_files"], fixed["skipped_files"]), (1, 1))
        self.assertEqual(fixed["added"]["delivery"], 2)
        self.assertEqual(
            [r["status"] for r in self.log()], ["imported", "rejected", "imported"]
        )

    def test_paired_inventory_and_retry_after_missing_or_broken_sidecar(self):
        self.inventory = None
        self.write([self.rows[0]])
        self.assertEqual(self.poll()["status"], "rejected")
        self.pair.write_text("{", encoding="utf8")
        self.assertEqual(self.poll()["status"], "rejected")
        self.pair.write_text(json.dumps(self.batch), encoding="utf8")
        self.assertEqual(self.poll()["added"]["delivery"], 1)
        self.assertEqual(self.poll()["status"], "unchanged")
        self.pair.write_text('{"x":1,"x":2}', encoding="utf8")
        self.assertEqual(self.poll()["status"], "rejected")

    def test_invalid_override_never_uses_shared_batch_and_can_be_repaired(self):
        self.pair.write_text("{}", encoding="utf8")
        self.write([self.rows[0]])
        self.assertEqual(self.poll()["status"], "rejected")
        self.assertFalse(self.snap()["revisions"])
        self.pair.unlink()
        self.assertEqual(self.poll()["added"]["delivery"], 1)

    def test_inventory_only_changes_get_new_timestamped_state(self):
        self.write([self.rows[0]])
        self.poll()
        self.batch.update(as_of="2026-05-03T10:30:00Z")
        self.batch["units"][0]["status"] = "archived"
        self.inventory.write_text(json.dumps(self.batch))
        report = self.poll()
        self.assertEqual(report["added"]["delivery"], 0)
        self.assertEqual(report["added"]["states"], 6)
        self.assertEqual(
            next(
                r["status"]
                for r in self.snap("2026-05-03")["revisions"]
                if r["revision_id"] == "field"
            ),
            "archived",
        )

    def test_unverified_and_unassigned_revisions_reject_all_rows(self):
        for fields in [
            {"revision_id": "unknown"},
            {"revision_id": ""},
            {"objective": "awareness"},
            {"workspace_id": "other"},
            {"data_through": "9999-01-01"},
            {"qualified_inquiries": "99999"},
            {"currency": "øøø"},
        ]:
            with self.subTest(fields=fields):
                self.write([self.rows[0], dict(self.rows[1], **fields)])
                self.assertEqual(self.poll()["status"], "rejected")
        self.write([self.rows[0]])
        for changed in ("incomplete", "missing_hash", "draft", "placeholder"):
            trial = deepcopy(self.batch)
            one = trial["units"][0]
            if changed == "incomplete":
                one.update(completeness="partial", vision=None)
            elif changed == "missing_hash":
                one["parts"][0]["sha256"] = None
            elif changed == "draft":
                one["status"] = "draft"
            else:
                one["copy"]["headline"] = "[Replace with headline]"
            self.inventory.write_text(json.dumps(trial))
            with self.subTest(changed=changed):
                self.assertEqual(self.poll()["status"], "rejected")
        self.assertEqual(self.snap()["revisions"], [])

    def test_new_files_cannot_silently_reassign_the_same_ad_use(self):
        self.write([self.rows[0]])
        self.poll()
        self.write([dict(self.rows[1], revision_id="detail")])
        self.assertEqual(self.poll()["status"], "rejected")
        self.write([dict(self.rows[1], revision_id="detail", usage_id="new-use")])
        self.assertEqual(self.poll()["added"]["delivery"], 1)

    def test_no_raw_source_data_in_the_log(self):
        private = "local-internal-file"
        self.csv = self.inbox / (private + ".csv")
        self.csv.write_text(private + ",credential\nname,sensitive", encoding="utf8")
        r = self.poll()
        log = self.log()
        self.assertEqual(log[0]["status"], "rejected")
        for doc in (json.dumps(r), json.dumps(log), str(self.db.read_bytes())):
            for term in (private, "credential", "sensitive", str(self.home)):
                self.assertNotIn(term, doc)
        self.assertEqual(len(self.log(1)), 1)
        with self.assertRaises(ValueError):
            self.log(1000000)

    def test_stale_csv_and_inventory_changes_during_read_roll_back(self):
        self.write(self.rows)
        real = job.ledger._delivery

        def mutate(*args):
            result = real(*args)
            self.csv.write_bytes(b"replacement")
            return result

        with patch.object(job.ledger, "_delivery", side_effect=mutate):
            self.assertEqual(self.poll()["status"], "rejected")
        self.assertFalse(self.snap()["revisions"])
        self.write(self.rows)
        self.assertEqual(self.poll()["added"]["delivery"], len(self.rows))

    def test_path_isolation_and_workspace_checks(self):
        self.write([self.rows[0]])
        for field in ("inventory", "db"):
            prior = getattr(self, field)
            setattr(self, field, self.inbox / "not-allowed")
            with self.assertRaises(ValueError):
                self.poll()
            setattr(self, field, prior)
        self.poll()
        self.brand["forbidden_terms"] = ["Changed rule"]
        with self.assertRaisesRegex(ValueError, "settings"):
            self.poll()
        with self.assertRaisesRegex(ValueError, "settings"):
            self.log()
        self.assertGreater(self.csv.stat().st_size, 0)

    def test_reject_symlinked_export_and_inventory(self):
        real = self.home / "real.csv"
        self.write(self.rows, real)
        try:
            self.csv.symlink_to(real)
        except OSError:
            self.skipTest("This environment does not support symbolic links")
        self.assertEqual(self.poll()["status"], "rejected")
        self.csv.unlink()
        self.write(self.rows)
        self.pair.symlink_to(self.inventory)
        self.assertEqual(self.poll()["status"], "rejected")
        self.pair.unlink()
        self.assertEqual(self.poll()["added"]["delivery"], len(self.rows))
        if os.name == "posix":
            self.assertEqual(self.db.stat().st_mode & 0o077, 0)
