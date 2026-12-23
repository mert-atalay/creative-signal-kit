"""Offline imports, retention and source-date snapshots using fictional inputs."""

import csv
import json
import os
import sqlite3
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.creative_signal import ledger
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.ledger import ingest, snapshot


class LedgerTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "private" / "test #1.sqlite"
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.batch = read(ROOT / "examples/driftloom.json")
        self.event = read(ROOT / "examples/feedback.json")
        self.delivery = ROOT / "examples/delivery.csv"
        with self.delivery.open(newline="") as stream:
            self.rows = list(csv.DictReader(stream))

    def load(self, delivery=None, events=None):
        return ingest(self.db, self.brand, self.tax, self.batch, delivery, events)

    def export(self, day="2026-04-30"):
        return snapshot(self.db, "demo", day, brand=self.brand, tax=self.tax)

    def revision(self, rid="control", day="2026-04-30"):
        return next(r for r in self.export(day)["revisions"] if r["revision_id"] == rid)

    def csv(self, *rows):
        path = self.db.parent.parent / "data.csv"
        with path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_end_to_end_replay_and_source_dates(self):
        added = self.load(self.delivery, [self.event])["added"]
        self.assertEqual(
            added, dict(revisions=5, states=5, observations=5, delivery=28, feedback=1)
        )
        self.assertFalse(any(self.load(self.delivery, [self.event])["added"].values()))
        self.assertEqual(self.export("2026-04-02")["revisions"], [])
        self.assertIn("missing_delivery", self.export("2026-04-29")["flags"])
        self.assertEqual(self.revision("sequence")["feedback"], {"request_review": 1})
        (scope,) = self.revision()["scopes"]
        self.assertEqual(scope["totals"]["spend"], "175.00")
        self.assertEqual(scope["totals"]["outbound_ctr_pct"], 1.75)
        self.assertEqual(scope["currency"], "USD")
        self.assertEqual(scope["timezone"], "UTC")
        self.assertEqual(self.export(), snapshot(self.db, "demo", "2026-04-30"))
        if os.name == "posix":
            self.assertEqual(self.db.stat().st_mode & 0o077, 0)

    def test_late_correction_out_of_order_and_partial_replacement(self):
        first, second = self.rows[0], self.rows[2]
        new = dict(first, spend="31.95", data_through="2026-05-01")
        self.load(self.csv(new))
        added = self.load(self.csv(first, second, second))
        self.assertEqual(added["duplicate_rows"], 1)
        self.assertEqual(added["added"]["delivery"], 2)
        replay = self.load(self.csv(dict(first, spend="12.5000")))
        self.assertEqual(replay["added"]["delivery"], 0)
        (old,) = self.revision()["scopes"]
        self.assertEqual(old["totals"]["spend"], "25.00")
        report = self.export("2026-05-01")
        self.assertIn("mixed_cutoffs", report["flags"])
        a, b = self.revision(day="2026-05-01")["scopes"]
        self.assertEqual(a["totals"]["spend"], "12.50")
        self.assertEqual(b["totals"]["spend"], "31.95")
        self.assertEqual(b["data_through"], "2026-05-01")
        self.assertEqual(a["totals"]["rows"] + b["totals"]["rows"], 2)

    def test_conflicting_old_cutoff_rolls_back_entire_increment(self):
        first, second = self.rows[:2]
        self.load(self.csv(first))
        before = self.export("2026-05-01")
        self.batch["as_of"] = "2026-05-01T00:00:00Z"
        self.batch["units"][0]["status"] = "archived"
        for changes in [
            dict(currency="CAD"),
            dict(spend="1.25"),
            dict(revision_id="remote"),
        ]:
            with self.assertRaisesRegex(ValueError, "Conflicting delivery"):
                self.load(self.csv(second, dict(first, **changes)))
            self.assertEqual(before, self.export("2026-05-01"))

    def test_account_zone_and_flags_and_nulls(self):
        first, third = self.rows[0], self.rows[4]
        absent = dict(first, inquiries="", qualified_inquiries="")
        zero = dict(
            first,
            usage_id="new",
            currency="CAD",
            impressions="0",
            outbound_clicks="0",
            inquiries="0",
            qualified_inquiries="0",
        )
        self.load(self.csv(absent, third, zero))
        cad, usd = self.revision()["scopes"]
        self.assertEqual(cad["totals"]["qualified_inquiries"], 0)
        self.assertIn("no_impressions", cad["flags"])
        self.assertIsNone(usd["totals"]["qualified_inquiries"])
        self.assertIsNone(usd["totals"]["cost_per_inquiry"])
        self.assertIn("missing_qualified_inquiries", usd["flags"])
        self.assertIn("gaps_in_delivery", usd["flags"])
        with self.assertRaisesRegex(ValueError, "timezone"):
            self.load(self.csv(dict(self.rows[1], timezone="Etc/UTC")))

    def test_unmapped_draft_and_partial_delivery_stay_separate(self):
        self.batch["units"][2].update(completeness="partial", vision=None)
        rows = [
            dict(self.rows[0], usage_id="use-" + str(i), revision_id=rid)
            for i, rid in enumerate(["", "unknown", "headline-test", "remote"])
        ]
        self.load(self.csv(*rows))
        report = self.export()
        self.assertIn("unmatched_delivery", report["flags"])
        self.assertEqual(
            {u["reason"]: u["totals"]["rows"] for u in report["unmatched"]},
            {"draft_revision": 1, "unmatched": 2, "incomplete_revision": 1},
        )
        self.assertTrue(all(not u["scopes"] for u in report["revisions"]))
        self.assertIn("missing_observation", self.revision("remote")["flags"])
        self.assertIn("incomplete_revision", self.revision("remote")["flags"])
        self.assertNotIn('"unknown"', json.dumps(report["unmatched"]))

    def test_immutable_identity_across_independent_batches(self):
        self.batch["units"] = [self.batch["units"][0]]
        self.load()
        original = deepcopy(self.batch)
        for mutation in ["copy", "intent", "execution", "asset", "file"]:
            self.batch = deepcopy(original)
            unit = self.batch["units"][0]
            if mutation == "copy":
                unit["copy"]["headline"] = "Revised"
            elif mutation == "intent":
                unit["intent"]["hypothesis"] = "Revised"
            elif mutation == "execution":
                unit.update(revision_id="next", concept_id="other")
            elif mutation == "asset":
                unit.update(revision_id="next")
                unit["parts"][0]["sha256"] = "0" * 64
            else:
                unit.update(revision_id="next")
                unit["parts"][0].update(asset_id="new", width=112)
            with self.subTest(mutation):
                with self.assertRaisesRegex(ValueError, "Conflicting"):
                    self.load()

    def test_missing_parent_and_late_cycle(self):
        parent, child = self.batch["units"][:2]
        self.batch["units"] = [child]
        self.load()
        self.assertIn("missing_parent", self.revision("headline-test")["flags"])
        self.batch["units"] = [parent]
        parent["parent_revision_id"] = child["revision_id"]
        with self.assertRaisesRegex(ValueError, "Cycle"):
            self.load()
        self.assertIn("missing_parent", self.revision("headline-test")["flags"])
        parent["parent_revision_id"] = None
        self.load()
        self.assertNotIn("missing_parent", self.revision("headline-test")["flags"])

    def test_first_import_failure_leaves_no_settings_or_records(self):
        with self.assertRaisesRegex(ValueError, "known revision"):
            self.load(self.delivery, [dict(self.event, revision_id="unknown")])
        self.assertEqual(self.db.stat().st_size, 0)
        self.assertEqual(self.load()["added"]["revisions"], 5)
        self.assertIn("missing_delivery", self.export()["flags"])

    def test_status_and_observation_versions_and_evidence(self):
        self.load()
        control = self.batch["units"][0]
        control["status"] = "archived"
        with self.assertRaisesRegex(ValueError, "Conflicting state"):
            self.load()
        self.batch["as_of"] = "2026-04-08T11:00:00Z"
        vision = control["vision"]
        vision["axes"]["angle"]["confidence"] = 0.1
        with self.assertRaisesRegex(ValueError, "Conflicting observation"):
            self.load()
        vision.update(observed_at="2026-04-08T10:00:00Z", prompt_version="next")
        vision["segments"][0]["tags"]["subject"]["confidence"] = 0.1
        self.assertEqual(self.load()["added"]["observations"], 1)
        old = self.revision(day="2026-04-07")
        self.assertEqual(old["status"], "active")
        self.assertEqual(old["tags"]["angle"]["value"], "how_it_works")
        new = self.revision()
        self.assertEqual(new["status"], "archived")
        self.assertEqual(new["observation"]["prompt_version"], "next")
        self.assertEqual(new["segments"][0]["tags"]["subject"]["value"], "unclear")
        self.assertEqual(new["tags"]["angle"]["value"], "unclear")
        self.assertEqual(new["tags"]["angle"]["confidence"], 0.1)
        self.assertIn("low_confidence", new["flags"])
        self.assertIn(
            new["tags"]["angle"]["evidence_ids"][0], {e["id"] for e in new["evidence"]}
        )
        self.assertIn("inventory_unverified", new["flags"])

    def test_feedback_integrity_as_of_and_rollback(self):
        event = dict(self.event, recorded_at="2026-05-01T00:00:00Z")
        self.load(events=[event, event])
        self.assertEqual(self.revision("sequence")["feedback"], {})
        self.assertEqual(
            self.revision("sequence", "2026-05-01")["feedback"], {"request_review": 1}
        )
        for change in [
            dict(response="accept"),
            dict(actor_ref="new"),
            dict(workspace_id="wrong"),
            dict(revision_id="missing"),
            dict(recorded_at="2026-03-01T00:00:00Z"),
            dict(policy_version="another"),
            dict(taxonomy_version="outside"),
            dict(notes="private"),
        ]:
            with self.subTest(change), self.assertRaises(ValueError):
                self.load(self.delivery, [dict(event, **change)])
            self.assertIn("missing_delivery", self.export()["flags"])

    def test_wrong_ledger_or_settings_and_bad_dates(self):
        with self.assertRaises(ValueError):
            self.export()
        self.assertFalse(self.db.exists())
        self.load()
        for day in ["2026-02-30", "20260430", "2026-04-30T12:00:00Z", None]:
            with self.assertRaises(ValueError):
                self.export(day)
        with self.assertRaisesRegex(ValueError, "workspace"):
            snapshot(self.db, "another", "2026-05-01")
        self.brand["workspace_id"] = self.batch["workspace_id"] = "another"
        with self.assertRaisesRegex(ValueError, "workspace"):
            self.load()
        self.brand["workspace_id"] = self.batch["workspace_id"] = "demo"
        self.brand["forbidden_terms"] = ["Changed under the same version"]
        with self.assertRaisesRegex(ValueError, "settings"):
            self.load()
        with self.assertRaisesRegex(ValueError, "settings"):
            self.export()
        self.db = self.db.with_name("unrelated.db")
        conn = sqlite3.connect(self.db)
        conn.execute("CREATE TABLE other (title TEXT)")
        conn.close()
        before = self.db.read_bytes()
        with self.assertRaises(ValueError):
            self.load()
        self.assertEqual(before, self.db.read_bytes())

    def test_settings_stay_open_until_something_depends_on_them(self):
        """A rejected file says nothing about the brand. A recorded draft does."""
        for kind, fixed in (
            ("workspace", False),
            ("performance_import", False),
            ("generation", True),
        ):
            db = self.db.with_name(f"{kind}.sqlite")
            before = ledger._settings(self.brand, self.tax)
            with ledger._connect(db, "demo", create=True, settings=before) as (con, _):
                ledger._append(con, kind, "one", "2026-04-30", {})
            brand = {**self.brand, "forbidden_terms": ["A new term"]}
            after = ledger._settings(brand, self.tax)
            for create in (False, True):
                with self.subTest(kind=kind, create=create):
                    use = ledger._connect(db, "demo", create=create, settings=after)
                    if fixed:
                        with self.assertRaisesRegex(ValueError, "settings"), use:
                            pass
                    else:
                        with use as (_, saved):
                            self.assertEqual(
                                saved["policy_digest"], after["policy_digest"]
                            )

    def test_excludes_private_source_text_from_storage_and_export(self):
        unit = self.batch["units"][0]
        unit["copy"]["primary"] = "private-copy"
        unit["intent"]["hypothesis"] = "private-hypothesis"
        unit["vision"]["evidence"][0]["note"] = "private-note"
        self.event["actor_ref"] = "private-person"
        self.brand["voice"] = ["private-settings"]
        self.load(events=[self.event])
        for data in [self.db.read_bytes(), json.dumps(self.export()).encode()]:
            for text in ["copy", "hypothesis", "note", "person", "settings"]:
                self.assertNotIn(("private-" + text).encode(), data)
        self.assertFalse({"copy", "vectors"} & self.revision().keys())
        self.assertFalse(any("note" in item for item in self.revision()["evidence"]))

    def test_bad_row_or_unsafe_taxonomy_cannot_create_ledger(self):
        with self.assertRaises(ValueError):
            self.load(self.csv(dict(self.rows[0], workspace_id="outside")))
        self.tax["axes"]["angle"].append("arbitrary free text")
        with self.assertRaisesRegex(ValueError, "lowercase identifiers"):
            self.load()
        self.assertFalse(self.db.exists())
