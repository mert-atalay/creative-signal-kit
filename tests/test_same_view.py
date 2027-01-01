"""The page and the command about the same ads, days and campaigns."""

import json
import shlex
import shutil
import subprocess
import unittest
from decimal import ROUND_HALF_UP, Decimal

import kit
from ads_folder import table
from pottery import APRON, DOOR, MUG, SEAT, WHEEL, Studio, of
from src.creative_signal.ad_groups import percent


KIND = {
    "Image": "image",
    "Carousel": "carousel",
    "Video": "video",
    "Mixed": "mixed",
    "Differs by placement": "by-placement",
}





class SameView(Studio):
    def alike(self, **choice):
        """The page and the command, for one choice of ads."""
        words, seen = [], self.view(**choice)
        if "campaign" in choice:
            words += ["--campaign", choice["campaign"]]
        if "kind" in choice:
            words += ["--kind", KIND[choice["kind"]]]
        if "running" in choice:
            words += ["--running", "yes" if choice["running"] else "no"]
        if not seen["each"]:
            with self.assertRaisesRegex(ValueError, "No ad fits this choice"):
                self.ask("works", *words)
            return seen, None
        told = self.ask("works", *words)
        with self.subTest(**choice):
            self.assertEqual(told["looked_at"]["ads"], len(seen["each"]))
            spent = Decimal(str(seen["total"]["spend"]))
            self.assertIn(f"{spent:,.2f}", told["all"]["spend"])
            if each := seen["total"]["each"]:
                cost = Decimal(str(each))
                self.assertIn(f"{cost:,.2f}", told["all"]["cost_per_result"])
        return seen, told

    def two_run(self):
        def two(rows):
            for row in rows:
                on = of(row, APRON) or of(row, WHEEL)
                row["Status"] = "Active" if on else "Paused"

        self.edit("ads.csv", two)
        self.load()

    def test_only_the_ads_that_run_now(self):
        """The two ads that run cost about the same. Next to all ads, both cost more."""
        self.two_run()
        _, told = self.alike(running=True)
        self.assertEqual(told["all"]["cost_per_result"], "USD 30.35")
        self.assertEqual(told["looked_at"]["running"], "yes")
        stop = self.ask("stop", "--running", "yes")
        self.assertEqual(stop["ads"], [])
        self.assertIn("No running ad clearly costs more", stop["say"])
        self.assertEqual(stop["not_clear_yet"], 2)
        self.assertEqual(self.ask("more", "--running", "yes")["ads"], [])
        self.assertEqual(len(self.ask("stop")["ads"]), 2)
        self.assertEqual(self.view(running=True)["rule"]["average"], "30.35")

    def test_ads_that_stopped_keep_their_numbers(self):
        self.two_run()
        _, told = self.alike(running=False)
        self.assertEqual(told["looked_at"]["ads"], 10)
        stop = self.ask("stop", "--running", "no")
        self.assertEqual(stop["all"], told["all"])
        self.assertIn("None of these ads runs now", stop["say"])

    def test_every_mix_of_choices(self):
        def some(rows):
            for row in rows:
                if of(row, DOOR):
                    row["Status"] = ""
                elif of(row, MUG) or of(row, APRON):
                    row["Status"] = "Paused"

        self.edit("ads.csv", some)
        self.load()
        ads = self.data()["ads"]
        self.assertIn(None, {ad["running"] for ad in ads})
        for campaign in {ad["campaign"] for ad in ads}:
            self.alike(campaign=campaign)
            for running in (True, False):
                self.alike(running=running)
                self.alike(running=running, campaign=campaign)
        for kind in {ad["kind"] for ad in ads}:
            self.alike(kind=kind)

    @unittest.skipUnless(shutil.which("node"), "Node.js checks the page")
    def test_the_command_on_the_page_has_every_choice(self):
        self.load()
        source = (kit.ROOT / "src/creative_signal/ads.js").read_text("utf8")
        start = source.index("const typed = ")
        part = source[start : source.index("const askBox = ")]
        run = f"""
        const data = {{commands: {{ask: 'ask-ads'}}, windows: false}};
        const view = {{span: ['2026-10-05', '2026-10-11']}};
        let pick;
        {part}
        const picks = JSON.parse(process.argv[1]);
        console.log(JSON.stringify(picks.map((one) => {{ pick = one; return askWith(); }})));
        """
        none = dict(days="all", campaign=None, kind=None, running=None)
        picks = [
            none,
            none | dict(days=7, running=True),
            none | dict(kind="Mixed", running=False),
            none | dict(kind="Differs by placement", campaign="-20% on Mum's mug"),
            none | dict(campaign=""),
        ]
        out = subprocess.run(
            ["node", "-e", run, json.dumps(picks)], capture_output=True, text=True
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        lines = [shlex.split(line) for line in json.loads(out.stdout)]
        found = [vars(kit.parser().parse_args([*line, "works"])) for line in lines]
        keys = ("first", "campaign", "kind", "running")
        self.assertEqual(
            [tuple(one[key] for key in keys) for one in found],
            [
                (None, None, None, None),
                ("2026-10-05", None, None, "yes"),
                (None, None, "mixed", "no"),
                (None, "-20% on Mum's mug", "by-placement", None),
                (None, "", None, None),
            ],
        )


class OneShare(Studio):
    """A share is a part of all the spend in the choice, wherever it stands."""

    def setUp(self):
        """Six ads get six times the results, so some labels show a pattern."""
        super().setUp()
        self.multiply(DOOR, APRON, SEAT, MUG, 8, 9, results=6)

    def edited(self):
        """Three ads get new words, and nobody knows on which day. Door did before."""
        every = self.rows("results.csv")
        self.write("results.csv", [r for r in every if r["Day"] <= "2026-10-08"])
        self.load("2026-10-09")
        self.write("results.csv", every)

        def words(rows):
            for row in rows:
                if row["Ad ID"][-2:] in ("03", "06", "12"):
                    row["Headline"] = f"New words {row['Ad ID'][-2:]}"

        self.edit("ads.csv", words)
        self.load()

    def compare(self, *words, **choice):
        """The page, the answers and the briefs, next to the spend that they show."""
        view = self.view(**choice)
        whole = Decimal(view["total"]["spend"])
        part = lambda *spend: float(sum(map(Decimal, spend)) / whole)
        for key, rows in view["pages"].items():
            for row in rows:
                self.assertAlmostEqual(row["share"], part(row["spend"]), msg=key)
        titles = {page["title"]: page["key"] for page in self.data()["pages"]}
        said = []
        works = self.ask("works", *words)
        for found in works["lists"]:
            rows = {row["name"]: row for row in view["pages"][titles[found["title"]]]}
            for row in found["worth_a_test"] + found["often_costs_more"]:
                said.append((row["share_of_spend"], rows[row["name"]]["spend"]))
        self.assertGreater(len(said), 1)
        for row in works["ads"]:  # The ads that work well stand next to the labels.
            said.append((row["share_of_spend"], view["each"][row["ad"]]["spend"]))
        self.assertGreater(len(said), 3)
        if not choice:
            for rows in self.run_kit("next-briefs")["groups"].values():
                said += [(row["share_of_spend"], row["spend"]) for row in rows]
        for share, spend in said:
            self.assertEqual(share, percent(part(spend)))
        # This one is about the newest version of each ad.
        look = view["variety"]
        for row in [*look["alike"], *look["same_message"]]:
            found = [self.ask("ad", "--ad", name, *words)["ad"] for name in row["ads"]]
            spend = [ad["spend"].removeprefix("USD ").replace(",", "") for ad in found]
            self.assertAlmostEqual(row["share"], part(*spend))
        return look

    def test_with_the_edited_ad_of_the_example(self):
        self.load()
        self.label()
        self.assertTrue(self.compare()["same_message"])
        days = ("2026-10-15", "2026-10-28")
        words = ("--from", days[0], "--to", days[1])
        self.compare(*words, first=days[0], last=days[1])

    def test_with_many_days_that_belong_to_no_version(self):
        self.edited()
        self.label()
        self.compare()

    def test_a_half_rounds_up_like_on_the_page(self):
        halves = {0.625: "63%", 0.125: "13%", 0.375: "38%", 0.545: "55%"}
        for value, said in halves.items():
            self.assertEqual(percent(value), said)
        # The page takes toFixed, which goes by the exact number too.
        for value in (0.01125, 0.00125, 0.010625, 0.0101):
            exact = Decimal(value * 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
            self.assertEqual(percent(value, 2), f"{exact}%")


class Names(Studio):
    def campaigns(self, first, second):
        def change(rows):
            names = dict(zip(dict.fromkeys(row["Campaign"] for row in rows), "AB"))
            for row in rows:
                row["Campaign"] = {"A": first, "B": second}[names[row["Campaign"]]]

        self.edit("ads.csv", change)
        self.load()
        return self.data()

    def test_two_campaigns_that_look_the_same(self):
        """The page takes long numbers out. Then two names can be equal."""
        for first, second in (
            ("Pottery 1234567890", "Pottery 1234567891"),
            ("Pottery", "pottery"),
        ):
            with self.subTest(first=first):
                data = self.campaigns(first, second)
                self.assertNotIn("1234567890", self.page())
                shown = sorted({ad["campaign"] for ad in data["ads"]})
                self.assertEqual(len(shown), 2)
                self.assertEqual(len(self.view()["campaigns"]), 2)
                spent = []
                for name in shown:
                    told = self.ask("stop", "--campaign", name)
                    spent.append(told["all"]["spend"])
                    self.assertEqual(told["looked_at"]["campaign"], name)
                    page = self.view(campaign=name)["total"]["spend"]
                    self.assertIn(f"{Decimal(str(page)):,.2f}", spent[-1])
                self.assertNotEqual(*spent)

    def test_a_name_that_fits_two_campaigns_is_asked_about(self):
        self.campaigns("Pottery 1234567890", "Pottery 1234567891")
        with self.assertRaisesRegex(ValueError, r"Two campaigns|Several campaigns"):
            self.ask("stop", "--campaign", "Pottery …")

    def test_two_ads_with_one_name(self):
        def door(rows):
            for row in rows:
                if of(row, WHEEL):
                    row["Ad name"] = "Door"

        self.edit("ads.csv", door)
        self.load()
        for question in ("stop", "more", "works"):
            told = json.dumps(self.ask(question), ensure_ascii=False)
            self.assertNotRegex(told, r"\bDoor\b(?! \(ad-00[14]\))")
        stop = self.ask("stop")
        self.assertIn("Door (ad-004)", stop["say"])
        with self.assertRaisesRegex(ValueError, "ad-001, ad-004"):
            self.ask("ad", "--ad", "door")
        for name in ("Door (ad-004)", "ad-004"):
            self.assertEqual(self.ask("ad", "--ad", name)["ad"]["ad"], "ad-004")
        titles = {ad["ad"]: ad["title"] for ad in self.data()["ads"]}
        self.assertEqual(titles["ad-001"], "Door (ad-001)")
        self.assertEqual(titles["ad-007"], "Mug")


class Folders(Studio):
    def test_the_folder_with_the_files_is_no_workspace(self):
        self.load()
        with self.assertRaisesRegex(ValueError, "--workspace .*pottery\\.") as said:
            self.run_kit_in(self.ads, "ask-ads", "stop")
        self.assertIn("ads.csv", str(said.exception))
        for words in ("load-ads", "status", "save-labels"):
            with self.assertRaisesRegex(ValueError, "holds the files"):
                self.run_kit_in(self.ads, words)

    def test_a_workspace_may_have_any_name(self):
        home = self.home / "summer-ads"
        shutil.copytree(self.workspace, home)
        self.workspace = home
        self.load()
        self.assertTrue(self.ask("stop")["say"])

    def test_a_folder_with_files_and_no_workspace_yet(self):
        """A first load needs a name of its own."""
        lone = self.home / "shop-ads"
        lone.mkdir()
        table(lone / "ads.csv", ["Ad ID"], [["1"]])
        with self.assertRaisesRegex(ValueError, "--workspace .*shop\\."):
            self.run_kit_in(lone, "load-ads")

    def test_a_workspace_next_to_its_own_files(self):
        """The kit puts the files of pottery in pottery-ads. So that name is taken."""
        self.load()
        shutil.move(self.ads, self.home / "elsewhere")
        with self.assertRaisesRegex(ValueError, "is a workspace already"):
            self.run_kit_in(self.ads, "load-ads")

    def run_kit_in(self, folder, *words):
        kept, self.workspace = self.workspace, folder
        try:
            return self.run_kit(*words)
        finally:
            self.workspace = kept


if __name__ == "__main__":
    unittest.main()
