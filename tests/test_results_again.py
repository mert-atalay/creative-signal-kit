"""Counting again: other days, other files, another choice. No zero without a reason."""

import re
from unittest.mock import patch

import ads_folder as made
import fake_meta as fake
from src.creative_signal.contracts import ROOT
from src.creative_signal.meta_ads import describe
from test_results import WEBSITE, Results

NEAR = "Website leads"


class Counting(Results):
    def leads(self, n=1):
        return [day["leads"] for day in self.record(n)["days"].values()]

    def unproven(self):
        """Every ad's own total is higher than its days add up to."""
        self.meta.unlisted = {WEBSITE: 4}
        whole = self.meta.count

        def odd(row, query, idents, days, more=()):
            whole(row, query, idents, days, more)
            for entry in row.get("actions", []) if len(days) > 1 else ():
                if "7d_click" in entry:
                    entry["7d_click"] = str(int(entry["7d_click"]) + 5)

        self.meta.count = odd

    def confirm(self, look):
        """Run what the answer says, with the flags it names."""
        words = re.search(r"--confirm ([a-f0-9]+)(( --[a-z-]+)*)", look["then"])
        with patch("src.creative_signal.ad_import._today", return_value="2026-10-31"):
            return self.load("--confirm", words[1], *words[2].split())

    def test_the_question_is_about_the_days_in_this_load(self):
        self.unproven()
        self.save("--result", NEAR, day="2026-10-01")
        look = self.ask(day="2026-10-31")
        asked = next(q for q in look["ask"] if "left days empty" in q)
        self.assertIn("from 2026-09-30 to 2026-10-30", asked)
        self.assertIn("Made-up ad 1: 32;", asked + ";")
        earlier = " ".join(look["check"])
        self.assertIn("days before 2026-09-30 without a number", earlier)
        self.assertRegex(earlier, r"--days (5\d|6\d)\b")

    def test_it_asks_about_three_ads_at_most(self):
        self.meta.ads = {fake.ad_id(n): fake.ad(n) for n in range(1, 26)}
        self.meta.actions = {WEBSITE: lambda n, d: int(d.day == n)}
        self.unproven()
        look = self.ask("--result", NEAR)
        asked = next(q for q in look["ask"] if "left days empty" in q)
        self.assertEqual(asked.count("Made-up ad"), 3)
        self.assertIn("spent the most of the 25 ads", asked)

    def test_checked_zeros_are_kept_through_the_confirmation(self):
        self.meta.unlisted = {WEBSITE: 4}
        self.save("--result", NEAR)
        again = self.ask()
        self.assertEqual(again["step"], "nothing_new")
        self.assertIn("Made-up ad 3: 0", again["then"])
        self.confirm(self.ask("--zeros-checked"))
        self.assertEqual({*self.leads(3)}, {0})
        self.assertIn("None, so no cost", self.page())

    def test_two_kinds_of_empty_numbers_need_one_yes_for_both(self):
        self.meta.unlisted = {WEBSITE: 4}
        self.meta.silent = {fake.ad_id(2)}
        self.save("--result", NEAR)
        then = self.ask()["then"]
        self.assertEqual(then.count("--zeros-checked"), 1)
        self.assertIn("clicks", then)
        self.assertIn("same totals", then)

    def test_a_zero_that_meta_no_longer_proves_is_asked_again(self):
        self.save("--result", NEAR, day="2026-10-20")
        self.assertNotIn(None, self.leads())
        self.unproven()
        look = self.save(day="2026-10-21")
        self.assertIn(None, self.leads())
        self.assertIn("Made-up ad 1", " ".join(look["ask"]))

    def test_a_zero_someone_checked_stays(self):
        self.meta.unlisted = {WEBSITE: 4}
        self.save("--result", NEAR)
        self.confirm(self.ask("--zeros-checked"))
        self.save(day="2026-11-01")
        self.assertEqual(self.leads(3).count(None), 1)

    def test_an_older_file_cannot_swap_the_result(self):
        self.save("--result", NEAR)
        path = self.ads / "results.csv"
        path.write_text(path.read_text().replace(NEAR, "Booked calls"))
        with self.assertRaisesRegex(ValueError, "older than"):
            self.add("--read-on", "2026-10-30")
        self.assertEqual(sum(self.leads()), 30)

    def add(self, *words):
        from src.creative_signal.ad_import import add_ads

        return add_ads(
            self.work, self.ads, timezone="America/Vancouver", read_on=words[1]
        )

    def test_none_takes_the_numbers_away_and_a_new_choice_brings_all_back(self):
        self.save("--result", NEAR, day="2026-10-20")
        look = self.save("--result", "none", day="2026-11-10")
        self.assertIn("no longer counts", " ".join(look["check"]))
        self.assertEqual({*self.leads()}, {None})
        self.assertNotIn(NEAR, self.page())
        self.save("--result", NEAR, day="2026-11-12")
        self.assertNotIn(None, self.leads())

    def test_the_number_of_days_survives_the_question(self):
        self.assertIn("--days 60", self.ask("--days", "60")["then"])
        self.assertNotIn("--days", self.ask()["then"])

    def test_the_connector_prompt_takes_the_choice(self):
        ask = lambda *words: self.load("--route", "mcp", *words)["prompt"]
        prompt = ask("--result", "Purchases")
        self.assertIn("Results (Purchases, 7-day click)", prompt)
        self.assertNotIn("ask me once", prompt)
        self.assertIn("Results (Purchases, 7-day click)", ask())
        prompt = ask("--result", "none")
        self.assertNotIn("Results (", prompt)
        self.assertNotIn("ask me once", prompt)
        self.assertNotIn("the result I chose", prompt)
        self.assertIn("ask me once", ask("--result", "list"))

    def test_the_connector_prompt_keeps_another_rule(self):
        self.folder("Results (Purchases, 1-day click)")
        prompt = self.load("--route", "mcp")["prompt"]
        self.assertIn("Results (Purchases, 1-day click)", prompt)
        self.assertNotIn("7 days after a click", prompt)
        self.assertNotIn("7-day click", prompt)

    def folder(self, title):
        made.write(self.ads, [made.ad(1, Question="")], [])
        rows = [[*row, 2] for row in made.days(1)]
        made.table(self.ads / "results.csv", [*made.RESULTS, title], rows)
        look = self.load("--route", "files")
        self.load("--confirm", look["confirmation"])

    def test_files_name_the_result_in_the_column(self):
        with self.assertRaisesRegex(Exception, "column|1"):
            self.load("--route", "files", "--result", "Purchases")

    def test_a_long_number_in_a_result_name_stays_out_of_the_pages(self):
        self.folder("Results (Custom conversion 123456789012345, 7-day click)")
        for name in ("index.html", "board.html"):
            page = (self.work / "ads" / name).read_text(encoding="utf8")
            self.assertNotIn("123456789012345", page)
            self.assertIn("Custom conversion", page)


class Placements(Results):
    def setUp(self):
        super().setUp()
        self.meta.actions = {}
        self.other = (ROOT / "examples/board/art/frame-3.webp").read_bytes()
        self.meta.pictures[fake.image_hash(30)] = self.other

    def swap(self, n, ident="55"):
        """Give one of the two placements a video of its own."""
        content = fake.placed(1, 2)
        feed = content["asset_feed_spec"]
        rule = feed["asset_customization_rules"][n]
        label = rule["video_label"] = rule.pop("image_label")
        feed["videos"] = [{"video_id": ident, "adlabels": [label]}]
        feed["images"] = [i for i in feed["images"] if i["adlabels"] != [label]]
        return content

    def test_a_video_in_one_place_and_a_picture_in_the_other(self):
        story = describe(self.swap(0))
        self.assertEqual(story["format"], "image")
        self.assertEqual(story["others"][0]["name"], "video-55")
        feed = describe(self.swap(1))
        self.assertEqual(feed["format"], "video")
        self.assertEqual(feed["others"][0]["hash"], fake.image_hash(2))

    def test_a_story_video_is_not_the_same_picture(self):
        self.now(self.swap(0))
        self.assertEqual(self.on("2026-10-31")["ready"], 0)
        self.assertIn("Not compared", self.page())

    def test_a_setting_that_is_the_same_in_every_rule_says_nothing(self):
        content = fake.placed(1, 2)
        feed = content["asset_feed_spec"]
        for rule in feed["asset_customization_rules"]:
            rule["customization_spec"].update(age_min=13, age_max=65)
        self.assertEqual(describe(content)["format"], "image")
        feed["asset_customization_rules"][0]["customization_spec"]["age_min"] = 25
        self.assertEqual(describe(content)["format"], "mixed")

    def test_an_empty_headline_with_a_label_is_no_mix(self):
        content = fake.placed(1, 2)
        feed = content["asset_feed_spec"]
        feed["titles"] = [{"text": "", "adlabels": [{"name": "none"}]}]
        for rule in feed["asset_customization_rules"]:
            rule["title_label"] = {"name": "none"}
        self.assertEqual(describe(content)["format"], "image")

    def test_a_story_that_comes_and_goes_keeps_the_other_days_apart(self):
        plain = fake.placed(1, 1)
        self.now(plain)
        self.assertEqual(self.on("2026-10-10")["ready"], 1)
        self.now(fake.placed(1, 30))
        look = self.on("2026-10-15")
        self.assertEqual((look["ready"], look["edited"]), (0, ["ad-001"]))
        self.now(plain)
        self.assertEqual(self.on("2026-10-20")["ready"], 1)
        self.assertEqual(len(self.record()["versions"]), 3)


del Results
