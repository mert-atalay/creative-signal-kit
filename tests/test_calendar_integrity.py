"""Fictional import and calendar boundaries. No network or real workspace."""

from datetime import date
from copy import deepcopy
import json
import shutil
import subprocess
from unittest import TestCase, skipUnless

import ads_folder as made
import fake_meta as fake
from test_load_ads import Case as ImportCase
from test_ad_store import Case
from src.creative_signal import ads_data, run_calendar
from src.creative_signal.ad_import import add_ads
from src.creative_signal.contracts import ROOT


class Timezone(Case):
    def test_existing_zone_is_preserved_or_conflict_is_rejected(self):
        made.write(self.ads, [made.ad(1)], made.days(1))
        self.run_import(timezone="America/Montreal")
        self.assertEqual(self.plan().settings["timezone"], "America/Montreal")
        self.assertEqual(
            self.plan(timezone="America/Montreal").settings["timezone"],
            "America/Montreal",
        )
        with self.assertRaisesRegex(ValueError, "timezone"):
            self.plan(timezone="America/Vancouver")
        self.assertEqual(self.store.load().settings["timezone"], "America/Montreal")

    def test_bad_zone_on_first_import(self):
        made.write(self.ads, [made.ad(1)], made.days(1))
        for zone in ["Nowhere/Example", "", "../UTC", 123]:
            with (
                self.subTest(zone=zone),
                self.assertRaisesRegex(ValueError, "timezone"),
            ):
                self.plan(timezone=zone)

    def test_explicit_utc_is_not_a_default(self):
        made.write(self.ads, [made.ad(1)], made.days(1))
        self.run_import(timezone="UTC")
        with self.assertRaisesRegex(ValueError, "timezone"):
            self.plan(timezone="Europe/Paris")

    def test_correct_inferred_utc_only_on_unchanged_full_input(self):
        days = made.days(1)
        made.write(self.ads, [made.ad(1)], days)
        self.run_import()
        proposed = add_ads(self.workspace, self.ads, timezone="Europe/Paris")
        self.assertTrue(
            any("UTC" in line and "Europe/Paris" in line for line in proposed["check"])
        )
        self.assertEqual(self.store.load().settings["timezone"], "UTC")
        made.write(self.ads, [made.ad(1)], days[1:])
        with self.assertRaisesRegex(ValueError, "timezone"):
            self.plan(timezone="Europe/Paris")
        made.write(self.ads, [made.ad(1)], days)
        self.run_import(timezone="Europe/Paris")
        self.assertEqual(self.store.load().settings["timezone"], "Europe/Paris")
        with self.assertRaisesRegex(ValueError, "timezone"):
            self.plan(timezone="Europe/London")


class CalendarRows(TestCase):
    def test_no_double_ownership_or_conflicting_unknown(self):
        key = "2026-11-02"
        row = dict(spend="0", impressions=0, clicks=0, leads=0, read_on=key)
        a = dict(
            ad="ad-001", daily={key: row}, versions=[dict(n=1, on=[key], maybe=[])]
        )
        settings = dict(currency="USD", timezone="UTC")
        for conflict in [dict(n=2, on=[key]), dict(n=2, on=[], maybe=[key])]:
            b = deepcopy(a)
            b["versions"].append(conflict)
            for tool in [
                lambda: run_calendar.report([b], settings),
                lambda: ads_data._days(b, date.fromisoformat(key)),
            ]:
                with (
                    self.subTest(conflict=conflict),
                    self.assertRaisesRegex(ValueError, "conflict"),
                ):
                    tool()
        a["versions"] = [dict(n=i, on=[], maybe=[key]) for i in (1, 2)]
        self.assertEqual(run_calendar.report([a], settings)["unassigned_ad_days"], 1)
        self.assertEqual(ads_data._days(a, date.fromisoformat(key))[0][6], -1)

    @skipUnless(shutil.which("node"), "Needs Node for browser math")
    def test_sub_millionth_precision_is_rejected(self):
        code = (ROOT / "src/creative_signal/ads_numbers.js").read_text()
        probe = """
const results = ['1.0000001','1.2.3','1e-2','1.000001','0','1234.50'].map(spend => {
  try {
    const ad = {ad:'ad-001', runs:[['ad-001',null,'Image','',[],'']], open:[], days:[[0,spend,1,0,0,0,0]]};
    const view = numbers.look({...packet,ads:[{...packet.ads[0],days:ad.days}]},{});
    return view.total.exact;
  } catch (e) {return 'rejected';}
});
console.log(JSON.stringify(results));
"""
        text = (ROOT / "examples/my-ads.html").read_text(encoding="utf-8")
        sample = json.loads(text.split('id="data">', 1)[1].split("</script>", 1)[0])
        result = subprocess.run(
            ["node", "-"],
            input=code + "\nconst packet = " + json.dumps(sample) + ";\n" + probe,
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertEqual(
            json.loads(result.stdout),
            ["rejected"] * 3 + ["1.000001", "0.000000", "1234.500000"],
        )


class AccountGuard(ImportCase):
    def test_different_account_days_cannot_be_merged_into_inferred_utc(self):
        self.load("--route", "mcp")
        self.signed_in()
        made.write(self.ads, [made.ad(1, Question="", Permission="")], made.days(1, 24))
        self.load("--confirm", self.load()["confirmation"])
        settings = self.work / "ads/settings.json"
        before = settings.read_bytes()
        self.meta.ads = {fake.ad_id(7): fake.ad(7)}
        other = self.load("--route", "api")
        self.assertEqual(other["step"], "other_workspace")
        self.assertNotIn("confirmation", other)
        self.assertNotIn(fake.ad_id(7), json.dumps(other))
        self.assertEqual(before, settings.read_bytes())
