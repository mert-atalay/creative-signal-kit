"""Fictional coverage checks for delivery months and the read-only workspace."""

import json
import shutil
import subprocess
import unittest
from datetime import date

import ads_folder as made
from test_ad_store import Case
from src.creative_signal import run_calendar as calendar
from src.creative_signal.ad_import import load
from src.creative_signal.ads_data import figures
from src.creative_signal.contracts import ROOT


def daily(views, dollars="1.25"):
    return dict(impressions=views, spend=dollars, read_on="2026-12-02")


def entry(days, name="ad-001"):
    return dict(
        ad=name,
        daily=days,
        versions=[dict(n=1, on=list(days), maybe=[], ready=True, mixed=None)],
    )


SET = dict(currency="CAD", timezone="UTC")


class Calendar(unittest.TestCase):
    def test_no_report_is_not_zero(self):
        out = calendar.report([entry({})], {})
        self.assertEqual(out["months"], [])
        self.assertIsNone(out["data_through"])
        self.assertFalse(out["network"])
        self.assertFalse(out["saved"])

    def test_zero_missing_and_partial_dates(self):
        days = {
            "2025-12-31": daily(7, "2.32"),
            "2026-01-01": daily(0, "0"),
            "2026-01-03": daily(None),
            "2026-01-04": daily(2, None),
        }
        a, b = calendar.report([entry(days)], SET)["months"]
        self.assertEqual((a["month"], a["impressions"]), ("2025-12", 7))
        self.assertEqual((b["first"], b["last"]), ("2026-01-01", "2026-01-04"))
        self.assertEqual((b["reported_days"], b["days_in_month"]), (3, 31))
        self.assertEqual((b["delivery_days"], b["missing_impressions"]), (1, 1))
        self.assertEqual(b["known_impressions"], 2)
        self.assertIsNone(b["impressions"])
        self.assertIsNone(b["spend"])
        self.assertIsNone(b["prior_year_impressions"])

    def test_overlap_and_ambiguous_ownership(self):
        d = "2026-03-22"
        a, b = entry({d: daily(4)}), entry({d: daily(6)}, "ad-002")
        a["versions"][0].update(on=[], maybe=[d])
        a["versions"].append(dict(n=2, on=[], maybe=[d], ready=True, mixed=None))
        m = calendar.report([a, b], SET)["months"][0]
        self.assertEqual(
            (m["reported_days"], m["delivery_days"], m["delivered_ads"]), (1, 1, 2)
        )
        self.assertEqual((m["impressions"], m["spend"]), (10, "2.500000"))
        for key in ("ad-001-v1", "ad-001-v2"):
            view = calendar.report([a, b], SET, ad=key)
            self.assertEqual(view["excluded_ad_days"], 1)
            self.assertFalse(view["months"])

    def test_same_month_prior_year_only_for_complete_same_revision(self):
        days = {
            f"{y}-04-{d:02d}": daily(10) for y in (2025, 2026) for d in range(1, 31)
        }
        ad = entry(days)
        self.assertIsNone(
            calendar.report([ad], SET)["months"][-1]["prior_year_impressions"]
        )
        m = calendar.report([ad], SET, ad="ad-001-v1")["months"][-1]
        self.assertEqual(m["prior_year_impressions"], 300)
        del days["2025-04-15"]
        m = calendar.report([entry(days)], SET, ad="ad-001-v1")["months"][-1]
        self.assertIsNone(m["prior_year_impressions"])

    def test_missing_data_cannot_mean_an_empty_month(self):
        a = entry({"2026-01-11": daily(None), "2026-03-02": daily(0)})
        missing, zero = calendar.report([a], SET)["months"]
        self.assertEqual((missing["month"], zero["month"]), ("2026-01", "2026-03"))
        self.assertIsNone(missing["known_impressions"])
        self.assertIsNone(missing["impressions"])
        self.assertEqual(zero["impressions"], 0)
        a["versions"][0]["permission"] = "restricted"
        with self.assertRaises(ValueError):
            calendar.report([a], SET, ad="ad-001-v1")

    def test_reject_mixed_or_malformed_data(self):
        for v in (
            daily(True),
            daily(-1),
            daily(1, "NaN"),
            daily(1, "-1"),
            dict(daily(1), currency="USD"),
            dict(daily(1), timezone="America/Vancouver"),
        ):
            with self.subTest(v=v), self.assertRaises(ValueError):
                calendar.report([entry({"2026-03-07": v})], SET)
        for date_ in ("2026-02-29", "20261010", "2026-12-04"):
            with self.subTest(date_=date_), self.assertRaises(ValueError):
                calendar.report([entry({date_: daily(3)})], SET)
        ad = entry({"2026-02-28": daily(3)})
        with self.assertRaises(ValueError):
            calendar.report([ad, ad], SET)
        with self.assertRaises(ValueError):
            calendar.report([ad], dict(SET, timezone="Nowhere/NoCity"))
        with self.assertRaises(ValueError):
            calendar.report([ad], SET, ad="ad-002")
        ad["versions"].append(dict(ad["versions"][0], n=2))
        with self.assertRaises(ValueError):
            calendar.report([ad], SET)


class Stored(Case):
    def test_editor_change_date_never_moves_to_the_newest_version(self):
        made.write(self.ads, [made.ad(1)], made.days(1, 10))
        self.run_import("2026-10-11")
        (self.ads / "results.csv").unlink()
        made.write(
            self.ads,
            [
                made.ad(
                    1,
                    Headline="A second version",
                    **{"Version start date": "2026-10-05"},
                )
            ],
            pictures=False,
        )
        self.run_import("2026-10-20")
        for alias, count in (("ad-001", 10), ("ad-001-v1", 4), ("ad-001-v2", 5)):
            record = calendar.read(self.workspace, ad=alias)
            self.assertEqual(record["months"][0]["impressions"], count * 1000)
            self.assertEqual(record["unassigned_ad_days"], 1)
            self.assertEqual(record["excluded_ad_days"], 10 - count)

    def test_current_import_only(self):
        rows = made.days(1, 2, start=date(2026, 9, 30))
        made.write(self.ads, [made.ad(1)], rows)
        self.run_import()
        rows[1][3] = 7
        made.write(self.ads, [made.ad(1)], rows)
        self.run_import()
        saved = calendar.read(self.workspace, ad="ad-001")
        self.assertEqual([v["impressions"] for v in saved["months"]], [1000, 7])
        self.assertNotIn(made.ad_id(1), repr(saved))

    @unittest.skipUnless(shutil.which("node"), "Node needed for the live view")
    def test_browser_months_respect_filters(self):
        rows = made.days(1, 3, start=date(2026, 9, 30)) + made.days(2, 2)
        made.write(self.ads, [made.ad(1), made.ad(2)], rows)
        self.run_import()
        brand, _, ads, guide, settings = load(self.workspace)
        packet = figures(ads, brand, guide, None, settings)
        script = (ROOT / "src/creative_signal/ads_numbers.js").read_text()
        js = (
            script
            + """
const data = """
            + json.dumps(packet)
            + """;
const months = choice => numbers.delivery(numbers.look(data,choice).ads, data.span[0]);
console.log(JSON.stringify([months({}),months({first:'2026-10-02',last:'2026-10-02'}),months({campaign:data.ads[0].campaign})]));
"""
        )
        result = subprocess.run(
            ["node", "-"], input=js, check=True, capture_output=True, text=True
        )
        all_rows, partial, campaign = json.loads(result.stdout)
        for rows, scope in [(all_rows, None), (campaign, "ad-001")]:
            expected = calendar.read(self.workspace, ad=scope)["months"]
            self.assertEqual(rows, [{k: r[k] for k in rows[0]} for r in expected])
        self.assertEqual(
            [(d["month"], d["reported_days"], d["impressions"]) for d in partial],
            [("2026-10", 1, 2000)],
        )
