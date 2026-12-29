"""Regression checks for dated export facts and the source behind a brief."""

import os
from unittest import TestCase

from pottery import SPEND
from test_changed_evidence import Built
from test_read_days import Exports


class FileOptions(Exports):
    def test_rejected_correction_never_replaces_the_import_defaults(self):
        for name, day in (("A", 10), ("B", 12), ("A", 15)):
            self.export(name, "10.00" if name == "A" else "12.00")
            self.look(f"2026-11-{day}")
        self.export("B", "12.00")
        before = self.everything()
        with self.assertRaisesRegex(ValueError, "read on|loaded"):
            self.run_kit(
                "load-ads",
                "--read-on",
                "2026-11-08",
                "--currency",
                "CAD",
                "--timezone",
                "America/Vancouver",
            )
        self.assertEqual(self.everything(), before)
        self.correct("2026-11-11")
        self.assertEqual(self.settings()["currency"], "USD")
        self.assertEqual(self.settings()["timezone"], "UTC")

    def test_copied_file_with_preserved_timestamp_can_restore_a_status(self):
        for i, status in enumerate(("Paused", "Active", "Paused")):
            self.export("Class", f"{10 + i}.00")
            self.edit("ads.csv", lambda rows: [r | {"Status": status} for r in rows])
            os.utime(self.ads / "ads.csv", (1711111111, 1711111111))
            self.look(f"2026-11-{10 + i}")
            self.assertIs(self.record(1)["running"], status == "Active")

        self.edit("results.csv", lambda rows: [r | {SPEND: "13.00"} for r in rows])
        self.look("2026-11-13")
        self.assertEqual(self.record(1)["status_on"], "2026-11-12")


class Source(Built):
    def test_the_numbers_and_the_version_move_together_on_renewal(self):
        original = self.first["evidence_v1"]
        self.assertEqual(
            original["selected"], dict(kind="revision", ad="ad-003", version=1)
        )
        self.move(ad1=5, ad3=-5)
        self.load("2026-11-04")
        self.assertEqual(self.finish()["evidence_v1"], original)
        self.run_kit("next-briefs", "--renew", "brief-001")
        self.assertEqual(self.brief()["earlier"][0]["evidence_v1"], original)
        current = self.finish()["evidence_v1"]
        self.assertEqual(current["selected"], original["selected"])
        self.assertNotEqual(current["basis"]["paid"], original["basis"]["paid"])
        self.assertEqual(current["basis"]["results"], original["basis"]["results"])
        self.quiet()


class BriefVariation(TestCase):
    def test_same_need_and_audience_new_angle_is_a_variation(self):
        from src.creative_signal.ad_briefs import _kind
        from test_next_briefs import BRIEF

        look = ("walkthrough", "step_sequence", "carousel")
        old = [(("first_visit", "first_timers", "reassurance"), look, "ad-001")]
        self.assertEqual(_kind(BRIEF, old), ("angle_variation", []))
        other = BRIEF | {"question": "choose_clay"}
        self.assertEqual(_kind(other, old), ("new_reason", []))
        # The same labels are named, and they block nothing.
        same = _kind(BRIEF | {"angle": "reassurance"}, old)
        self.assertEqual(same, ("variation", ["ad-001"]))
