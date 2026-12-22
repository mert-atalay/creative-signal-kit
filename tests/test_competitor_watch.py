import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import kit
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.watch import watch, assignment, write_report


class WatchTests(TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.b = read(ROOT / "config/brand.example.json")
        self.t = read(ROOT / "config/strategy.json")
        self.own = read(ROOT / "examples/watch/portfolio.json")
        self.doc = read(ROOT / "examples/watch/captures.json")
        self.captures = self.doc["captures"]
        self.post = self.enterContext(patch("http.client.HTTPSConnection"))
        self.addCleanup(self.post.assert_not_called)

    def run_watch(self, own=True):
        path = self.tmp / "captures.json"
        path.write_text(json.dumps(self.doc), encoding="utf8")
        return watch(
            self.b,
            self.t,
            [path],
            batch=self.own if own else None,
            country="US" if own else None,
            objective="consideration" if own else None,
            market="northport" if own else None,
        )

    def test_example_changes_and_platform_separation(self):
        r = self.run_watch()
        a, p, t = r["streams"]
        self.assertEqual(len(r["streams"]), 3)
        self.assertEqual(
            a["changes"], {"reobserved": 2, "first_seen": 1, "returned": 1}
        )
        self.assertIn("hook_tactic", a["families"][0]["differing_fields"])
        self.assertFalse(p["complete"])
        self.assertIsNone(p["not_observed"])
        self.assertFalse(p["shifts"])
        self.assertEqual(t["not_observed"], ["walk"])
        self.assertEqual(t["changes"]["changed_record"], 1)
        self.assertEqual(t["active_count"], 1)
        self.assertEqual(
            t["rows"][0]["changed_fields"]["state"], ["active", "inactive"]
        )
        self.assertTrue(a["shifts"])
        self.assertEqual(r["own"]["ads"], 3)
        c = r["comparisons"][0]
        self.assertFalse(c["complete"])
        use = next(x for x in c["patterns"] if x["value"] == "observable_test")
        self.assertEqual((use["observed_advertisers"], len(use["advertisers"])), (3, 3))
        self.assertEqual((use["own_observed"], use["own_labelled"]), (0, 3))
        self.assertNotIn("commute", assignment(r))
        self.assertNotIn("headline", assignment(r))
        self.assertEqual(
            json.loads(assignment(r))["changes"][1]["not_observed_count"], None
        )

    def test_baseline_and_changed_filters_never_show_absences(self):
        self.captures[2]["scope_key"] = "different"
        streams = self.run_watch()["streams"]
        new = next(s for s in streams if s["scope_key"] == "different")
        self.assertFalse(new["previous"])
        self.assertIsNone(new["not_observed"])
        self.assertEqual(new["changes"], {"baseline": 4})

    def test_partial_gaps_are_not_a_return(self):
        self.captures[1].update(complete=False)
        stream = self.run_watch()["streams"][0]
        self.assertFalse(stream["comparable"])
        self.assertNotIn("returned", stream["changes"])
        self.assertIsNone(stream["not_observed"])

    def test_same_day_deduplication_and_conflicts(self):
        self.captures.append(deepcopy(self.captures[-1]))
        self.captures[-1]["ads"].append(deepcopy(self.captures[-1]["ads"][0]))
        self.assertEqual(self.run_watch()["streams"][1]["active_count"], 1)
        self.captures[-1]["ads"][-1]["state"] = "inactive"
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.run_watch()

    def test_no_fake_zero_for_missing_local_inventory_or_mismatched_date(self):
        self.assertIsNone(
            self.run_watch(False)["comparisons"][0]["patterns"][0]["own_observed"]
        )
        for c in self.captures:
            if c["observed_on"] == "2026-05-02":
                c["observed_on"] = "2026-05-03"
        self.assertTrue(
            all(
                row["own_observed"] is None
                for row in self.run_watch()["comparisons"][0]["patterns"]
            )
        )
        self.own["inventory"]["complete"] = False
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.run_watch()

    def test_absence_has_a_denominator_unknown_does_not(self):
        for i, v in [(2, "absent"), (5, "button"), (8, "unclear")]:
            self.captures[i]["ads"][-1]["tags"]["visible_cta"] = v
        result = self.run_watch()
        pattern = next(
            k for k in result["comparisons"][0]["patterns"] if k["value"] == "button"
        )
        self.assertEqual(pattern["observed_advertisers"], 2)
        self.assertEqual(len(pattern["advertisers"]), 1)
        self.assertEqual(pattern["own_observed"], 0)
        self.assertEqual(pattern["own_labelled"], 3)

    def test_reject_new_fields_bad_labels_private_content_and_wrong_workspaces(self):
        valid = deepcopy(self.captures[-1]["ads"][0])
        for changes in (
            dict(spend=1),
            dict(tags={"need": "fabricated"}),
            dict(note="www.example.com"),
            dict(evidence_ref="page-1234567890123"),
            dict(note="Reach us at +1 555 291 1911"),
            dict(note="account@example.com"),
            dict(note="https://example.com"),
        ):
            self.captures[-1]["ads"][0] = {**valid, **changes}
            with self.subTest(fields=list(changes)), self.assertRaises(ValueError):
                self.run_watch()
        self.captures[-1]["ads"][0] = valid
        self.doc["workspace_id"] = "another"
        with self.assertRaises(ValueError):
            self.run_watch()

    def test_no_raw_html_or_private_inputs_in_assignment(self):
        self.captures[2]["ads"][0]["note"] = "</script><script>redacted()</script>"
        report = self.run_watch()
        self.assertNotIn("redacted", assignment(report))
        out = self.tmp / "output"
        write_report(report, out)
        page = (out / "index.html").read_text(encoding="utf8")
        self.assertIn(r"\u003c/script\u003e", page)
        self.assertNotIn("<script>redacted()", page)
        self.assertNotIn("innerHTML", page)
        self.assertNotIn("https://", page)
        self.assertNotIn("unsafe-inline", page)
        with self.assertRaises(ValueError):
            write_report(report, out)

    def test_archive_coverage_alias_and_scope_checks(self):
        self.b["workspace_id"] = "private-brand"
        source = {
            "schema": "creative-signal/archive-v1",
            "competitor": "example",
            "source": "meta_ad_library",
            "observed_on": "2026-06-15",
            "scope": "active",
            "scope_key": "scope-" + "c" * 24,
            "country": "FR",
            "reason": "end",
            "checked": 1,
            "pages": 1,
            "complete": True,
            "ads": [{"ad_alias": "ad-" + "d" * 24, "state": "active"}],
        }
        a, b = self.tmp / "a.json", self.tmp / "b.json"
        a.write_text(json.dumps(source))
        self.assertEqual(watch(self.b, self.t, [a])["streams"][0]["annotated_count"], 0)
        for bad in [
            dict(country="CA"),
            dict(pages=0),
            dict(competitor="double"),
            dict(competitor="double", scope_key="scope-" + "a" * 24),
            dict(reason="empty_sample", complete=False),
        ]:
            b.write_text(json.dumps({**source, **bad}))
            with self.assertRaises(ValueError):
                watch(self.b, self.t, [a, b])

    def test_cli_example_and_packets(self):
        folder = self.tmp / "result"
        r = kit.execute(kit.parser().parse_args(["watch", "--output", str(folder)]))
        self.assertFalse(r["network"])
        for name in ["competitor-watch", "competitor-analysis", "market-patterns"]:
            output = self.tmp / (name + ".md")
            kit.execute(
                kit.parser().parse_args(
                    [
                        "packet",
                        name,
                        str(folder / "assignment.txt"),
                        "--output",
                        str(output),
                    ]
                )
            )
            self.assertIn("observable_test", output.read_text(encoding="utf8"))

    def test_missing_custom_inputs_never_use_demo(self):
        with self.assertRaisesRegex(ValueError, "captures"):
            kit.execute(
                kit.parser().parse_args(
                    [
                        "watch",
                        "--inbox",
                        str(self.tmp),
                        "--output",
                        str(self.tmp / "no"),
                    ]
                )
            )
