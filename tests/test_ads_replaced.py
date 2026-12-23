"""Files that were replaced, changed accounts and no dead ends."""

import json
import os
import shutil
from unittest.mock import patch

import ads_folder as made
import fake_meta as fake
from test_load_ads_again import Again, video


class Dated(Again):
    def put(self, *ads, last=24):
        """The files a person or an app writes anew, at another moment."""
        rows = [{**ad, "Question": "", "Permission": ""} for ad in ads]
        made.write(self.ads, rows, made.days(1, last), pictures=False)
        self.clock = getattr(self, "clock", 1_700_000_000) + 60
        for name in ("ads.csv", "results.csv"):
            os.utime(self.ads / name, (self.clock, self.clock))

    def day(self, day, *words):
        with patch("src.creative_signal.ad_import._today", return_value=day):
            look = self.load(*words)
            self.assertEqual(look["step"], "check", look["say"])
            self.load("--confirm", look["confirmation"])
        return look


class Files(Dated):
    def setUp(self):
        super().setUp()
        self.load("--route", "files")
        self.picture = self.ads / "media/ad-1.png"
        made.picture(self.picture, 1)

    def test_a_new_picture_under_the_same_name_starts_when_it_was_seen(self):
        self.put(made.ad(1), last=4)
        self.day("2026-10-05")
        made.picture(self.picture, 50)
        self.put(made.ad(1))
        self.day("2026-10-25")
        self.assertEqual(
            self.owned(),
            {1: ("2026-10-01", "2026-10-04"), None: ("2026-10-05", "2026-10-24")},
        )

    def test_words_that_come_back_in_the_same_file_are_new_again(self):
        for day, words in ((5, "A"), (10, "B"), (15, "A"), (25, "A")):
            self.put(made.ad(1, Headline=words), last=day - 1)
            self.day(f"2026-10-{day:02d}")
        self.assertEqual(
            [v["headline"] for v in self.record()["versions"]], ["A", "B", "A"]
        )
        self.assertEqual(self.owned()[3][0], "2026-10-16")

    def test_a_picture_with_another_name_that_is_missing(self):
        self.put(made.ad(1), last=4)
        self.day("2026-10-05")
        self.put(made.ad(1, Files="b.png"))
        look = self.day("2026-10-25")
        self.assertEqual((look["edited"], look["ready"]), (["ad-001"], 0))
        self.assertEqual(self.owned()[1][1], "2026-10-04")

    def test_a_picture_that_is_gone_proves_nothing(self):
        self.put(made.ad(1), last=4)
        self.day("2026-10-05")
        self.picture.unlink()
        self.put(made.ad(1, Files=""), last=9)
        self.day("2026-10-10")
        self.assertEqual(self.record()["versions"][0]["last_seen"], "2026-10-05")

    def test_two_versions_with_a_missing_old_picture_stay_two(self):
        made.picture(self.ads / "media/new.png", 5)
        start = {"Version start date": "2026-10-04"}
        both = made.ad(1, Files="old.png"), made.ad(1, Files="new.png", **start)
        self.put(*both, last=9)
        self.day("2026-10-10")
        self.assertEqual(self.owned()[1], ("2026-10-01", "2026-10-03"))
        self.assertEqual(self.owned()[2], ("2026-10-05", "2026-10-09"))

    def test_an_old_version_added_later_does_not_take_the_new_picture(self):
        made.picture(self.ads / "media/new.png", 5)
        self.put(made.ad(1, Files="new.png"), last=9)
        self.day("2026-10-10")
        start = {"Version start date": "2026-10-04"}
        both = made.ad(1, Files="old.png"), made.ad(1, Files="new.png", **start)
        self.put(*both, last=9)
        self.day("2026-10-10")
        first, second = self.record()["versions"]
        self.assertEqual((first["parts"], bool(second["parts"][0])), ([None], True))

    def test_files_of_the_same_days_are_looked_at_again(self):
        self.put(made.ad(1), last=4)
        self.day("2026-10-05")
        self.put(made.ad(1), last=4)
        self.assertEqual(self.load()["step"], "nothing_new")

    def test_files_from_before_the_choice_are_read(self):
        self.put(made.ad(1))
        self.load("--route", "mcp")
        self.assertEqual(self.load("--route", "files")["step"], "check")

    def test_starting_over_reads_the_files_again(self):
        self.put(made.ad(1))
        self.day("2026-10-25")
        shutil.rmtree(self.work)
        (self.ads / "to-fix.csv").unlink(missing_ok=True)
        self.assertEqual(self.load()["step"], "check")

    def test_another_timezone_is_taken(self):
        self.put(made.ad(1))
        self.day("2026-10-25")
        look = self.load("--timezone", "America/Vancouver")
        self.assertEqual(look["step"], "check")

    def test_a_system_file_is_not_a_new_picture(self):
        self.put(made.ad(1))
        self.day("2026-10-25")
        (self.ads / "media/.DS_Store").write_bytes(b"x")
        self.assertEqual(self.load()["step"], "connect")

    def test_midnight_between_looking_and_saving(self):
        self.put(made.ad(1))
        today = "src.creative_signal.ad_import._today"
        with patch(today, return_value="2026-10-25"):
            look = self.load()
        with patch(today, return_value="2026-10-26"):
            step = self.load("--confirm", look["confirmation"])
        self.assertEqual(step["step"], "done")

    def test_the_folder_command_says_when_a_file_is_old(self):
        self.put(made.ad(1), last=4)
        self.day("2026-10-05")
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, 24))
        with patch("src.creative_signal.ad_import._today", return_value="2026-10-25"):
            notes = " ".join(self.kit("add-ads", self.ads)["check"])
        self.assertIn("same ads.csv as on 2026-10-05", notes)
        self.assertIn("--read-on 2026-10-25", notes)


class Accounts(Dated):
    def test_the_connector_keeps_accounts_apart_too(self):
        self.on("2026-10-10")
        step = self.load("--route", "mcp", "--account", "Second Studio")
        self.assertEqual(step["step"], "other_workspace")
        self.assertIn("--route mcp", step["then"])

    def test_ads_nobody_has_seen_here_get_a_question(self):
        self.load("--route", "mcp")
        self.put(made.ad(1))
        self.load("--confirm", self.load()["confirmation"])
        self.meta.ads = {fake.ad_id(7): fake.ad(7)}
        look = self.load("--route", "api")
        self.assertIn("same ad account", look["ask"][0])
        self.assertTrue(look["say"].startswith("I found 1 ad in"))

    def test_an_account_with_a_workspace_keeps_it(self):
        self.meta.accounts.append(self.meta.account(2, "Second Studio"))
        self.on("2026-10-10", "--account", "Kilnleaf Studio")
        first, self.work = self.work, self.home / "second-studio"
        self.on("2026-10-10", "--account", "Second Studio")
        self.work = first
        step = self.load("--account", "Second Studio")
        self.assertIn("/second-studio ", step["then"])


class Meta(Again):
    def test_the_same_video_saved_again_is_no_edit(self):
        self.now(video("55"))
        self.on("2026-10-09")
        path = self.ads / "media/video-55.mp4"
        made.clip(path)
        self.on("2026-10-10")
        path.write_bytes(path.read_bytes() + b"\0" * 8)
        self.assertEqual(self.on("2026-10-15")["edited"], [])

    def test_an_edited_ad_on_the_first_load(self):
        look = self.load("--route", "api")
        self.assertIn("--use-folder", look["if_an_ad_was_edited"])
        row = self.rows("ads.csv")[0]
        old = {**row, "Headline": "Before", "Files": ""}
        start = self.rows("results.csv")[9]["Day"]
        new = {**row, "Version start date": start}
        head = list(new)
        made.table(
            self.ads / "ads.csv",
            head,
            [[r.get(k, "") for k in head] for r in (old, new)],
        )
        look = self.load("--use-folder")
        self.load("--confirm", look["confirmation"])
        self.assertEqual(self.owned()[None], (start, start))
        self.assertEqual(self.rows("ads.csv")[0]["Headline"], "Before")

    def test_nothing_new_asks_nothing(self):
        self.on("2026-10-10")
        look = self.on("2026-10-10", save=False)
        self.assertEqual((look["step"], look.get("ask")), ("nothing_new", None))
        self.meta.silent = {fake.ad_id(1)}
        self.assertEqual(self.on("2026-10-11", save=False)["step"], "check")

    def test_a_token_from_the_environment_that_does_not_work(self):
        for token in ("not a token", fake.TOKEN):
            self.meta.fail = {"adaccounts": (400, 190)}
            with patch.dict(os.environ, META_ACCESS_TOKEN=token):
                step = self.load("--route", "api")
            self.assertIn("META_ACCESS_TOKEN", step["say"])
            self.assertNotIn("--open-token-file", json.dumps(step))

    def test_the_choice_opens_the_file_only_when_there_is_none(self):
        self.assertNotIn("--open-token-file", self.load()["then"])
        self.token.unlink()
        self.assertIn("--open-token-file", self.load()["then"])

    def test_a_short_load_gives_the_way_to_fill_the_gap(self):
        self.on("2026-08-10")
        look = self.on("2026-10-10", "--days", "7", save=False)
        self.assertIn("--days 61", self.words(look))

    def test_an_account_without_ads_is_no_circle(self):
        self.meta.ads = {}
        step = self.load("--route", "api", "--days", "90")
        self.assertNotIn("--days 90", step["then"])


class Pages(Again):
    def test_the_start_page_stays_simple_after_topics(self):
        self.on("2026-10-10")
        path = self.home / "topics.json"
        topics = {
            "needs": {"first": "What first?"},
            "audiences": ["a"],
            "themes": ["t"],
        }
        path.write_text(json.dumps(topics), encoding="utf8")
        self.kit("save-topics", path)
        page = (self.work / "index.html").read_text("utf8")
        self.assertIn("1 ad, 1 ready", page)
        self.assertNotIn("Message to test", page)
        self.assertNotIn("add-ads private/my-ads", page)

    def test_a_missing_video_points_to_the_media_folder(self):
        self.now(video("55"))
        self.on("2026-10-10")
        page = (self.work / "ads/index.html").read_text("utf8")
        self.assertIn("goes in media in your ads folder", page)


del Again, Dated
