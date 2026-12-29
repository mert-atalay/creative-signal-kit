"""Dates and evidence used by the creative comparison and brief. All inputs are fictional."""

import json

import test_changed_evidence as briefs
import test_import_order as imports
import test_read_days as dates
from pottery import BOOKINGS, SPEND, of


class CurrentControl(imports.Alone):
    def exercise(self, managed, statuses):
        ad, day = self.first
        for i, status in enumerate(statuses):
            self.write("ads.csv", [ad | {"Status": status}])
            self.write("results.csv", [day | {SPEND: f"{i + 8}.00"}])
            on = f"2026-11-{i + 8:02d}"
            if managed:
                preview = self.run_kit("load-ads", "--route", "files", "--read-on", on)
                self.run_kit("load-ads", "--confirm", preview["confirmation"])
            else:
                self.load(on)

            args = (
                (
                    self.ads / "media/mug.png",
                    "--headline",
                    "Which clay will you take home?",
                    "--text",
                    ad["Post text"],
                    "--button",
                    ad["Button"],
                    "--permission",
                    "yes",
                )
                if i == 0
                else ("new-001",)
            )
            response = self.run_kit("check-ad", *args, "--testing", "headline")
            running = status == "ACTIVE"
            self.assertIs(self.record(1)["running"], running)
            self.assertEqual(self.spend(), f"{i + 8}.00")
            self.assertEqual(
                "run both" in response["decision"]["next"].lower(), running
            )

    def test_direct_import_paused_again(self):
        self.exercise(False, ["PAUSED", "ACTIVE", "PAUSED"])

    def test_managed_import_paused_again(self):
        self.exercise(True, ["PAUSED", "ACTIVE", "PAUSED"])

    def test_direct_import_active_again(self):
        self.exercise(False, ["ACTIVE", "PAUSED", "ACTIVE"])

    def test_managed_import_active_again(self):
        self.exercise(True, ["ACTIVE", "PAUSED", "ACTIVE"])


class RepeatedHistory(dates.Exports):
    """An old workspace recorded the latest day of A but still has both observations."""

    def setUp(self):
        super().setUp()
        for day in (10, 15):
            self.export("A", f"{day}.00")
            self.look(f"2026-11-{day}")
        self.write("ads.csv", [self.first[0] | {"Headline": "B"}])
        (self.ads / "results.csv").unlink()
        self.look("2026-11-12")
        path = self.workspace / "ads/settings.json"
        settings = self.settings()
        settings.pop("read_history", None)
        path.write_text(json.dumps(settings), encoding="utf8")

    def test_refuse_a_move_past_the_first_a_without_mutation(self):
        self.refused("2026-11-08")

    def test_move_between_the_known_a_observations_preserves_both(self):
        self.correct("2026-11-11")
        versions = self.record(1)["versions"]
        self.assertEqual([v["headline"] for v in versions], ["A", "B", "A"])
        self.assertEqual(
            [v["looks"] for v in versions],
            [["2026-11-10"], ["2026-11-11"], ["2026-11-15"]],
        )


class CreativeSource(briefs.Built):
    def prices(self, winner):
        for n in (3, 7):
            spend, bookings = ("25.00", "5") if n == winner else ("20.00", "1")
            self.results(
                lambda r: r.update({SPEND: spend, BOOKINGS: bookings}),
                where=lambda r: of(r, n),
            )

    def prepare(self):
        self.prices(3)

    def write_briefs(self, path, brief):
        super().write_briefs(path, brief | {"based_on": ["ad-003", "ad-007"]})

    def test_equal_cost_different_supporting_ad_is_visible(self):
        self.assertIn("First hour", self.first["works"])
        self.prices(7)
        self.load("2026-11-05")
        self.assertEqual(self.first["good"], self.finish()["good"])
        self.assertEqual(
            self.ask("ad", "--ad", "ad-003")["ad"]["cost_per_result"], "USD 20.00"
        )
        self.assertTrue(self.since())
        self.assertTrue(self.finish().get("renew"))
        self.run_kit("next-briefs", "--renew", "brief-001")
        self.assertIn("Mug", self.finish()["works"])
        self.assertIn("First hour", self.brief()["earlier"][0]["works"])
        self.quiet()

    def test_rename_preserves_the_supporting_identity(self):
        self.edit(
            "ads.csv",
            lambda rows: [r | {"Ad name": "Wheel"} if of(r, 3) else r for r in rows],
        )
        self.load("2026-11-05")
        self.quiet()
