"""Rehearse scoped recall against a real synthetic SQLite history, offline."""

import csv
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src.creative_signal import context, ledger
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.retrieval import retrieve


class RecallTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.db = self.root / "history.sqlite"
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.batch = read(ROOT / "examples/board/batch.json")
        self.csv = ROOT / "examples/board/delivery.csv"
        self.scope = {
            "as_of": "2026-05-02",
            "location": "northport",
            "objective": "consideration",
            "metric": "outbound_ctr_pct",
            "need": "repair",
            "placement": "portrait",
            "format": "static",
            "revision_id": "detail",
        }

    def recall(self, **changes):
        return retrieve(self.db, self.brand, self.tax, **(self.scope | changes))

    def load(self, matched=True, **kwargs):
        if matched:
            unit = self.batch["units"][0]
            unit["intent"]["need"] = "repair"
            unit["vision"]["axes"]["need"]["value"] = "repair"
        ledger.ingest(self.db, self.brand, self.tax, self.batch, self.csv, **kwargs)

    def snapshot(self):
        return context.build(
            self.db, self.brand, self.tax, "2026-05-02", "northport", "consideration"
        )

    def decide(self, outcome, recorded="2026-05-03"):
        s = self.snapshot()
        signal = next(x for x in s["suggestions"] if x["comparison"])
        context.decide(
            self.db,
            self.brand,
            self.tax,
            s,
            signal["signal_id"],
            outcome,
            recorded,
            "private-trial",
        )
        return signal

    def test_invocation_cache_scopes_history_but_not_ad_selection(self):
        self.load(matched=False)
        cache = {}
        with patch.object(context, "build", wraps=context.build) as build:
            first = self.recall(snapshot_cache=cache)
            second = self.recall(
                need="routine", revision_id="field", snapshot_cache=cache
            )
            self.assertEqual(build.call_count, 1)
            self.assertNotEqual(first["guidance"], second["guidance"])
            self.recall(location="lakeside", snapshot_cache=cache)
            self.recall(objective="awareness", snapshot_cache=cache)
            self.recall(as_of="2026-05-03", snapshot_cache=cache)
            self.recall(metric="cost_per_inquiry", snapshot_cache=cache)
            self.assertEqual(build.call_count, 5)
            self.recall()
            self.assertEqual(build.call_count, 6)
            self.brand["forbidden_terms"].append("Changed")
            with self.assertRaisesRegex(ValueError, "settings"):
                self.recall(snapshot_cache=cache)
            self.assertEqual(build.call_count, 7)

    def test_cold_start_never_writes_or_leaks_settings(self):
        r = self.recall()
        self.assertEqual(r["status"], "cold_start")
        self.assertEqual(r["guidance"], {"copy": [], "background": []})
        self.assertFalse(self.db.exists())
        self.assertEqual(r, retrieve(None, self.brand, self.tax, **self.scope))
        with self.assertRaisesRegex(ValueError, "market"):
            self.recall(location=None)
        self.db.write_text("wrong file", encoding="utf8")
        with self.assertRaises(ValueError):
            self.recall()

    def test_closed_scope_and_data_through(self):
        self.load()
        for options in [
            {"location": "lakeside"},
            {"placement": "vertical"},
            {"objective": "awareness"},
            {"need": "comparison"},
            {"as_of": "2026-05-01"},
            {"as_of": "2026-07-18"},
            {"need": None, "revision_id": None},
        ]:
            with self.subTest(options):
                r = self.recall(**options)
                self.assertEqual(r["status"], "abstain")
                self.assertFalse(r["items"] or any(r["guidance"].values()))
        self.assertEqual(
            self.recall(need=None, placement=None, format=None), self.recall()
        )
        self.brand["forbidden_terms"].append("A new version.")
        with self.assertRaisesRegex(ValueError, "settings"):
            self.recall()
        self.brand["workspace_id"] = "different"
        with self.assertRaisesRegex(ValueError, "workspace"):
            self.recall()

    def test_tested_pair_is_scoped_and_only_preset_language_can_leave(self):
        self.load()
        before = self.recall()
        self.assertEqual(before["items"][0]["classification"], "hypothesis")
        old = self.decide("test")
        self.assertEqual(self.recall(), before)
        self.assertEqual(self.recall(as_of="2026-05-03")["status"], "review")
        self.decide("supported", "2026-05-04")
        r = self.recall(as_of="2026-05-04", revision_id="not-run-yet")
        self.assertEqual(r["status"], "ready")
        self.assertEqual(r["items"][0]["classification"], "lesson")
        self.assertEqual(r["items"][0]["signal_id"], old["signal_id"])
        self.assertEqual(r["items"][0]["evidence"], old["evidence"])
        self.assertEqual(r, json.loads(json.dumps(r)))
        self.assertTrue(r["synthetic"])
        self.assertEqual(r, self.recall(as_of="2026-05-04", revision_id="not-run-yet"))
        guidance = json.dumps(r["guidance"])
        for private in (
            "demo",
            "northport",
            "private-trial",
            "repair",
            "USD",
            "field",
            "detail",
            "idea-",
            "fact-",
            "obs-",
            "not-run-yet",
        ):
            self.assertNotIn(private, guidance)
        self.assertNotRegex(guidance, r"\d")
        self.assertIn("directly", guidance)
        self.assertIn("wide", guidance)
        other = self.recall(metric="cost_per_qualified_inquiry", as_of="2026-05-04")
        self.assertEqual(other["items"][0]["classification"], "hypothesis")
        self.assertNotIn("supported", json.dumps(other["guidance"]))
        stale = self.recall(as_of="2026-12-01")
        self.assertEqual(stale["status"], "review")
        self.assertTrue(stale["items"][0]["historical"])
        self.assertEqual(stale["items"][0]["decision"], "supported")
        self.assertNotIn("wide", json.dumps(stale["guidance"]))

    def test_avoid_treating_a_different_need_as_a_winner(self):
        self.load(matched=False)
        r = self.recall()
        self.assertEqual(len(r["items"]), 1)
        self.assertEqual(r["items"][0]["classification"], "observation")
        self.assertEqual(r["items"][0]["revisions"], ["detail"])
        self.assertIn("close", json.dumps(r["guidance"]["background"]))
        self.assertNotIn("wide", json.dumps(r["guidance"]))
        self.decide("hold")
        r = self.recall(as_of="2026-05-04")
        self.assertEqual(r["status"], "review")
        self.assertIn("hold", json.dumps(r["guidance"]))
        self.assertNotIn("field", json.dumps(r["items"]))
        for item in r["items"]:
            self.assertTrue(
                all(
                    self.snapshot()["evidence"][key]["identity"]["revision"] == "detail"
                    for key in item["evidence"]
                )
            )

    def test_negative_decisions_are_cautions_before_and_after_expiry(self):
        self.load()
        for i, (outcome, word) in enumerate(
            [
                ("hold", "hold"),
                ("discard", "discarded"),
                ("inconclusive", "inconclusive"),
                ("contradicted", "contradicted"),
            ],
            3,
        ):
            when = f"2026-05-{i:02d}"
            self.decide(outcome, when)
            r = self.recall(as_of=when)
            self.assertEqual(r["status"], "review")
            self.assertEqual(r["items"][0]["decision"], outcome)
            for phrases in r["guidance"].values():
                self.assertIn(word, " ".join(phrases))
                self.assertNotIn(
                    "earlier execution as a possible control", " ".join(phrases)
                )
        stale = self.recall(as_of="2026-10-01")
        self.assertEqual(stale["status"], "review")
        self.assertIn("contradicted", json.dumps(stale["guidance"]))

    def test_disputed_observation_blocks_recommendations_without_authorizing_claims(
        self,
    ):
        event = read(ROOT / "examples/feedback.json")
        event.update(revision_id="detail", recorded_at="2026-05-04T11:00:00Z")
        self.load(feedback=[event])
        self.assertEqual(self.recall()["status"], "ready")
        r = self.recall(as_of="2026-05-04")
        self.assertEqual(r["status"], "review")
        self.assertIn("disputed", json.dumps(r["reasons"]))
        self.assertNotIn("demonstration", json.dumps(r["guidance"]))
        self.assertNotIn("actor_ref", json.dumps(r))

    def test_no_current_evidence_for_withdrawn_or_unverified_inputs(self):
        self.load()
        self.batch["as_of"] = "2026-05-03T10:00:00Z"
        for row in self.batch["units"]:
            row["checks"]["rights"] = "restricted"
        ledger.ingest(self.db, self.brand, self.tax, self.batch)
        self.assertEqual(self.recall(as_of="2026-05-03")["status"], "abstain")
        self.assertEqual(self.recall()["status"], "ready")

    def test_later_delivery_correction_keeps_the_decision_for_review(self):
        self.load()
        self.decide("supported")
        with self.csv.open(encoding="utf8", newline="") as f:
            rows = list(csv.DictReader(f))
        corrected = self.root / "later.csv"
        with corrected.open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            rows[0]["outbound_clicks"] = str(int(rows[0]["outbound_clicks"]) + 1)
            for row in rows:
                writer.writerow(dict(row, data_through="2026-05-04"))
        ledger.ingest(self.db, self.brand, self.tax, self.batch, corrected)
        r = self.recall(as_of="2026-05-04")
        self.assertEqual(r["status"], "review")
        self.assertTrue(r["items"][0]["historical_evidence"])
        self.assertEqual(r["items"][0]["decision"], "supported")
        self.assertNotIn("directly", json.dumps(r["guidance"]))
        self.assertEqual(self.recall(as_of="2026-05-03")["status"], "ready")

    def test_new_version_prefers_template_and_never_ranks_on_volume(self):
        self.load()
        for template in ("field", "detail"):
            r = self.recall(
                revision_id="fresh", concept_id=template, metric="inquiries"
            )
            self.assertEqual(r["items"][0]["reference_revision"], template)
            self.assertEqual(r["items"][0]["match"], "concept")
            self.assertTrue(
                all(i["classification"] == "observation" for i in r["items"])
            )

    def test_prioritize_cautions_even_when_more_records_exist(self):
        base = self.batch["units"][4]
        template = read(ROOT / "examples/feedback.json")
        events = []
        for i in range(7):
            u = deepcopy(base)
            u["revision_id"] = f"local-{i}"
            self.batch["units"].append(u)
            events.append(
                dict(
                    template,
                    revision_id=u["revision_id"],
                    event_id=f"watch-{i}",
                    recorded_at="2026-05-02T17:00:00Z",
                )
            )
        self.load(feedback=events)
        r = self.recall()
        self.assertEqual(r["status"], "review")
        self.assertTrue(r["more_available"])
        self.assertEqual(len(r["items"]), 5)
        self.assertTrue(all(i["classification"] == "review" for i in r["items"]))
        self.assertNotIn("wide", json.dumps(r["guidance"]))

    def test_bad_scope_is_not_a_cold_start(self):
        for args in [
            {"as_of": None},
            {"metric": "unsupported"},
            {"need": "wrong"},
            {"placement": "bad"},
            {"format": "bad"},
            {"objective": "other"},
        ]:
            with self.subTest(args), self.assertRaises(ValueError):
                self.recall(**args)

    def test_all_builtin_treatments_have_reviewed_static_descriptions(self):
        from src.creative_signal.retrieval import _OPENINGS, _ANGLES, _FRAMING

        for name in ("focus", "taxonomy", "strategy"):
            t = read(ROOT / f"config/{name}.json")
            self.assertFalse(set(t["axes"]["hook_tactic"]) - {"none"} - set(_OPENINGS))
            self.assertFalse(set(t["axes"]["angle"]) - set(_ANGLES))
            self.assertFalse(set(t["frames"].get("framing", [])) - set(_FRAMING))
        self.assertNotIn("none", _OPENINGS)
        self.assertNotIn("unclear", _OPENINGS)

    def test_unknown_custom_taxonomy_strings_never_become_directions(self):
        private = "business_private"
        self.tax["axes"]["hook_tactic"].append(private)
        self.tax["frames"]["framing"].append(private)
        for u in self.batch["units"]:
            u["vision"]["axes"]["hook_tactic"]["value"] = private
            for seg in u["vision"]["segments"]:
                seg["tags"]["framing"]["value"] = private
        self.load()
        self.assertNotIn(private, json.dumps(self.recall()))

    def test_ambiguous_or_weak_observations_do_not_transfer(self):
        for u in self.batch["units"]:
            u["vision"]["axes"]["need"]["confidence"] = 0.1
        self.load()
        self.assertEqual(self.recall()["status"], "abstain")
