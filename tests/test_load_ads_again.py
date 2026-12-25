"""Loading again, odd replies and swapped ads. Results stay with the right ad."""

import json
from unittest.mock import patch

import ads_folder as made
import fake_meta as fake
from src.creative_signal.ad_store import owner
from src.creative_signal.contracts import read
from test_load_ads import Case


def video(ident):
    words = {"video_id": ident, "title": "Watch", "message": "A video"}
    words["call_to_action"] = {
        "type": "SIGN_UP",
        "value": {"link": "https://kilnleaf.example/a"},
    }
    return {"id": "7" + ident, "object_story_spec": {"video_data": words}}


class Again(Case):
    def setUp(self):
        super().setUp()
        self.signed_in()
        self.meta.ads = {fake.ad_id(1): fake.ad(1)}

    def on(self, day, *words, save=True):
        with patch("src.creative_signal.ad_import._today", return_value=day):
            look = self.load("--route", "api", *words)
            if save:
                code = look["confirmation"]
                self.load("--confirm", code, "--permission", "yes")
        return look

    def now(self, content, **changes):
        self.meta.ads = {fake.ad_id(1): fake.ad(1, content, **changes)}

    def record(self, n=1):
        return read(self.work / f"ads/records/ad-{n:03d}.json")

    def owned(self):
        record, found = self.record(), {}
        for day in record["days"]:
            who = owner(record["versions"], day)
            found.setdefault(who and who["n"], []).append(day)
        return {k: (min(v), max(v)) for k, v in found.items()}

    def words(self, look):
        return " ".join([look["say"], *look["ask"], *look["check"]])


class Swaps(Again):
    def test_a_swapped_video_is_a_new_version_before_its_file_is_there(self):
        self.now(video("55"))
        self.on("2026-10-09")
        made.clip(self.ads / "media/video-55.mp4")
        self.on("2026-10-10")
        self.now(video("56"))
        self.assertEqual(self.on("2026-10-15")["edited"], ["ad-001"])
        self.on("2026-10-25")
        self.assertEqual(self.owned()[1][1], "2026-10-09")
        self.assertEqual(self.owned()[2], ("2026-10-16", "2026-10-24"))
        made.clip(self.ads / "media/video-56.mp4")
        self.on("2026-10-26")
        self.assertEqual(len(self.record()["versions"]), 2)

    def test_a_swapped_picture_that_did_not_arrive_is_a_new_version(self):
        self.on("2026-10-10")
        self.now(fake.creative(1, image_hash=fake.image_hash(99)))
        self.assertEqual(self.on("2026-10-15")["edited"], ["ad-001"])

    def test_one_picture_that_becomes_a_mix_keeps_its_results(self):
        self.on("2026-10-10")
        mix = {"bodies": [{"text": "A"}, {"text": "B"}]}
        self.now({"asset_feed_spec": mix})
        self.on("2026-10-15")
        versions = self.record()["versions"]
        self.assertEqual([v["format"] for v in versions], ["static", "mixed"])
        self.now(fake.creative(1))
        self.on("2026-10-20")
        self.assertEqual(len(self.record()["versions"]), 3)
        self.assertEqual(self.owned()[1][1], "2026-10-09")


class Accounts(Again):
    def setUp(self):
        super().setUp()
        self.meta.accounts.append(self.meta.account(2, "Second Studio"))

    def test_it_says_which_account(self):
        self.assertIn(
            "Kilnleaf Studio",
            self.on("2026-10-10", "--account", "Kilnleaf Studio")["say"],
        )

    def test_it_never_moves_to_another_account_by_itself(self):
        self.on("2026-10-10", "--account", "Kilnleaf Studio")
        self.meta.accounts[0]["account_status"] = 9
        self.assertIn("Kilnleaf Studio", self.on("2026-10-11", save=False)["say"])
        del self.meta.accounts[0]
        self.assertEqual(self.on("2026-10-12", save=False)["step"], "pick_account")

    def test_an_account_that_is_not_open_can_be_picked(self):
        self.meta.accounts[1]["account_status"] = 9
        look = self.on("2026-10-10", "--account", "Second Studio", save=False)
        self.assertIn("Second Studio", look["say"])

    def test_each_account_has_its_own_workspace(self):
        self.on("2026-10-10", "--account", "Kilnleaf Studio")
        step = self.on("2026-10-11", "--account", "Second Studio", save=False)
        self.assertEqual(step["step"], "other_workspace")
        self.assertIn("second-studio", step["then"])
        self.assertIn("Kilnleaf Studio", self.on("2026-10-12", save=False)["say"])


class Days(Again):
    def test_the_day_of_a_load_is_the_accounts_day(self):
        import datetime as real

        class Clock(real.datetime):
            @classmethod
            def now(cls, zone=None):
                late = real.datetime(2026, 10, 11, 1, tzinfo=real.timezone.utc)
                return late.astimezone(zone)

        with patch("src.creative_signal.ad_import.datetime", Clock):
            look = self.load("--route", "api")
            self.load("--confirm", look["confirmation"])
        self.assertEqual(self.record()["versions"][0]["last_seen"], "2026-10-10")

    def test_a_proven_zero_stays_when_the_click_leaves_the_period(self):
        days = {(fake.ad_id(1), d) for d in range(1, 32) if d != 12}
        self.meta.quiet = days
        self.on("2026-10-10")
        self.assertEqual(self.record()["days"]["2026-09-20"]["clicks"], 0)
        self.on("2026-10-12", "--days", "20")
        self.assertEqual(self.record()["days"]["2026-09-25"]["clicks"], 0)

    def test_a_long_break_is_filled_or_said(self):
        self.on("2026-06-10")
        look = self.on("2026-07-30")
        self.assertEqual(look["results"]["first_day"], "2026-06-09")
        look = self.on("2026-12-10", save=False)
        self.assertIn("no results from 2026-07-30 to", self.words(look))

    def test_spend_of_ads_meta_does_not_list_is_said(self):
        self.meta.extra = 40
        self.assertIn("USD 40.00", self.words(self.on("2026-10-10", save=False)))

    def test_no_gap_is_claimed_when_an_ad_has_no_spend(self):
        """Its missing amount is part of the gap, and nobody knows how much."""
        self.meta.extra, self.meta.unpriced = 40, set(self.meta.ads)
        said = self.words(self.on("2026-10-10", save=False))
        self.assertIn("spend unknown", said)
        self.assertNotIn("higher", said)


class OddReplies(Again):
    def test_one_unusual_ad_does_not_stop_the_others(self):
        self.meta.ads = {
            row["id"]: row
            for row in (
                fake.ad(1),
                fake.ad(2, fake.creative(2, message="Long words. " * 400)),
                fake.ad(3, fake.creative(3, link="tel:+15550100")),
                fake.ad(4, fake.creative(4, link="https://münchen-töpfer.example/a")),
            )
        }
        look = self.on("2026-10-10")
        self.assertEqual((look["ads"], look["ready"]), (4, 4))
        self.assertIn("Made-up ad 2", self.words(look))

    def test_any_account_name_works(self):
        for name in ("hello@kilnleaf.example", "Secret: Garden", "👩\u200d🎨 Studio"):
            with self.subTest(name):
                self.meta.accounts[0]["name"] = name
                self.assertEqual(self.on("2026-10-10", save=False)["ready"], 1)

    def test_too_much_to_ask_about_ads_is_split(self):
        self.meta.ads = {fake.ad_id(n): fake.ad(n) for n in range(1, 13)}
        self.meta.most = 5
        self.assertEqual(self.on("2026-10-10", save=False)["ready"], 12)

    def test_a_picture_that_stopped_halfway_is_loaded_again(self):
        part = self.ads / f"media/{fake.image_hash(1)}.part"
        part.parent.mkdir(parents=True)
        part.write_bytes(b"half")
        self.assertEqual(self.on("2026-10-10", save=False)["ready"], 1)

    def test_empty_values_are_no_crash(self):
        self.meta.accounts[0]["timezone_name"] = None
        self.assertEqual(self.on("2026-10-10", save=False)["step"], "check")
        self.meta.ads[fake.ad_id(2)] = None
        self.assertEqual(self.on("2026-10-10", save=False)["step"], "check")
        self.meta.ads = {fake.ad_id(1): {"id": fake.ad_id(1), "creative": None}}
        self.assertEqual(self.on("2026-10-10", save=False)["ready"], 0)
        self.meta.accounts[0]["currency"] = None
        self.assertEqual(self.on("2026-10-10", save=False)["step"], "again")
        self.meta.graph = lambda *_: {"data": None}
        self.assertIn("step", self.on("2026-10-10", save=False))
        self.meta.graph = lambda *_: {"data": [None, 3, {"id": 1}]}
        self.assertIn("step", self.on("2026-10-10", save=False))

    def test_a_carousel_with_one_text_keeps_its_cards(self):
        cards = [
            {"name": f"Card {n}", "image_hash": fake.image_hash(20 + n)} for n in (1, 2)
        ]
        content = fake.creative(1, child_attachments=cards)
        content["asset_feed_spec"] = {"bodies": [{"text": "One text"}]}
        self.now(content)
        self.on("2026-10-10")
        self.assertEqual(self.rows("ads.csv")[0]["Format"], "carousel")

    def test_no_button_is_not_a_button_name(self):
        self.now(fake.creative(1, call_to_action={"type": "NO_BUTTON"}))
        self.on("2026-10-10")
        brand = read(self.work / "brand.json")
        self.assertEqual(brand["allowed_ctas"], ["Learn more"])


class Files(Again):
    def fill(self, *numbers, days=30):
        rows = [made.ad(n, Question="", Permission="") for n in numbers]
        results = [r for n in numbers for r in made.days(n, days)]
        made.write(self.ads, rows, results)

    def test_a_second_load_through_the_connector_asks_for_new_files(self):
        self.load("--route", "mcp")
        self.fill(1)
        look = self.load("--timezone", "America/Vancouver")
        self.load("--confirm", look["confirmation"])
        again = self.load()
        self.assertEqual(again["step"], "connect")
        self.assertIn("Replace", again["prompt"])
        self.fill(1, 2)
        self.assertEqual(self.load()["step"], "check")

    def test_changing_the_way_does_not_use_the_old_files(self):
        self.on("2026-10-10")
        self.assertEqual(self.load("--route", "mcp")["step"], "connect")
        self.assertEqual(self.load("--route", "files")["step"], "connect")

    def test_zeros_need_no_new_files(self):
        self.load("--route", "files")
        rows = made.days(1, 3)
        rows[1][-1] = ""
        made.write(self.ads, [made.ad(1, Question="")], rows)
        look = self.load()
        self.load("--confirm", look["confirmation"])
        self.assertEqual(self.load("--zeros-checked")["step"], "check")

    def test_a_second_load_goes_back_to_the_last_one(self):
        with patch("src.creative_signal.ad_import._today", return_value="2026-10-31"):
            self.load("--route", "mcp")
            self.fill(1)
            look = self.load()
            self.load("--confirm", look["confirmation"])
        with patch("src.creative_signal.ad_import._today", return_value="2026-12-31"):
            step = self.load()
        self.assertIn("2026-10-30 to 2026-12-30", step["prompt"])
        self.assertNotIn("Add Meta’s connector", step["say"])

    def test_starting_over_beside_an_old_folder_works(self):
        import shutil

        self.meta.ads[fake.ad_id(2)] = fake.ad(2, video("55"))
        self.on("2026-10-10")
        self.assertTrue((self.ads / "to-fix.csv").exists())
        shutil.rmtree(self.work)
        look = self.on("2026-10-11")
        self.assertIn("to-fix-before-", self.words(look))

    def test_a_filled_in_sheet_goes_on_without_new_files(self):
        self.load("--route", "files")
        self.fill(1, 2)
        (self.ads / "media/ad-2.png").unlink()
        look = self.load()
        self.load("--confirm", look["confirmation"])
        made.picture(self.ads / "media/ad-2.png", 2)
        self.assertEqual((look := self.load())["step"], "check")
        self.assertEqual(look["ready"], 2)

    def test_other_dates_than_asked_are_said(self):
        self.load("--route", "mcp")
        self.fill(1)
        self.assertIn("I asked for", " ".join(self.load()["ask"]))

    def test_the_answer_names_the_ads_that_need_something(self):
        self.load("--route", "files")
        self.fill(1, 2)
        (self.ads / "media/ad-2.png").unlink()
        look = self.load()
        self.assertEqual(
            [ad["ad"] for ad in look["needs"] if "Add the picture." in ad["needs"]],
            ["Made-up ad 2"],
        )

    def test_a_changed_ads_file_is_kept_and_said(self):
        self.on("2026-10-10")
        path = self.ads / "ads.csv"
        path.write_text(path.read_text("utf8") + "\n", encoding="utf8")
        self.assertIn("ads-before-", self.words(self.on("2026-10-11", save=False)))

    def test_it_names_only_options_it_has(self):
        look = self.on("2026-10-10", save=False)
        self.assertNotIn("--read-on", json.dumps(look))


class OneCount(Again):
    def test_every_place_gives_the_same_numbers(self):
        self.meta.ads = {fake.ad_id(n): fake.ad(n) for n in range(1, 13)}
        self.meta.ads[fake.ad_id(5)] = fake.ad(5, video("55"))
        self.meta.silent = {fake.ad_id(9)}
        look = self.on("2026-10-10")
        self.assertEqual((look["ready"], look["waiting_spend"]), (10, "630.00"))
        self.assertIn("Made-up ad 9", " ".join(look["ask"]))
        self.assertIn("all 30 days", " ".join(look["ask"]))
        page = (self.work / "ads/index.html").read_text("utf8")
        self.assertIn("10 ready", page)
        self.assertIn("USD 630.00 isn’t compared yet", page)
        start = (self.work / "index.html").read_text("utf8")
        self.assertIn("12 ads, 10 ready", start)
        self.assertNotIn("Not sorted", start)
        self.assertNotIn("add-ads private/my-ads", start)
        self.assertIn("Load my ads", page)

    def test_zeros_can_be_confirmed_after_saving(self):
        self.meta.silent = {fake.ad_id(1)}
        self.assertEqual(self.on("2026-10-10")["ready"], 0)
        self.assertIn("--zeros-checked", self.on("2026-10-10", save=False)["then"])
        look = self.on("2026-10-10", "--zeros-checked", save=False)
        done = self.load("--confirm", look["confirmation"], "--zeros-checked")
        self.assertEqual(done["ready"], 1)


class Topics(Again):
    def save(self, **topics):
        path = self.home / "topics.json"
        path.write_text(json.dumps(topics), encoding="utf8")
        return self.kit("save-topics", path)

    def test_display_names_stay(self):
        self.on("2026-10-10")
        needs = {"first": "What happens first?"}
        self.save(
            needs=needs, audiences=["a"], themes=["t"], theme_labels={"t": "The first"}
        )
        self.save(
            needs=needs,
            audiences=["a"],
            themes=["t", "u"],
            theme_labels={"u": "The other"},
        )
        labels = read(self.work / "brand.json")["theme_labels"]
        self.assertEqual(labels, {"t": "The first", "u": "The other"})

    def test_topics_follow_the_rules_of_the_setup(self):
        self.on("2026-10-10")
        for text in ("Two\nlines?", " Space?", "Ask me@kilnleaf.example?"):
            with self.assertRaises(ValueError):
                self.save(needs={"first": text}, audiences=["a"], themes=["t"])

    def test_a_learning_history_waits_for_topics(self):
        self.on("2026-10-10")
        with self.assertRaisesRegex(ValueError, "save-topics"):
            self.kit("learn", "sync")
        self.assertFalse((self.work / "learning/history.sqlite").exists())


class Older(Case):
    def test_an_older_export_goes_before_the_newer_words(self):
        from src.creative_signal.onboard import onboard
        from src.creative_signal.contracts import ROOT

        onboard(self.work, read(ROOT / "examples/onboarding.json"))

        def add(headline, day, *more):
            made.write(self.ads, [made.ad(1, Headline=headline)], made.days(1, 3))
            with patch("src.creative_signal.ad_import._today", return_value=day):
                look = self.kit("add-ads", self.ads, *more)
                self.kit("add-ads", self.ads, *more, "--confirm", look["confirmation"])

        add("Now", "2026-10-20")
        add("Old", "2026-10-21", "--read-on", "2026-10-05")
        add("Now", "2026-10-25")
        versions = read(self.work / "ads/records/ad-001.json")["versions"]
        self.assertEqual([v["headline"] for v in versions], ["Old", "Now"])


# The base class has no tests of its own, so nothing here runs twice.
del Case
