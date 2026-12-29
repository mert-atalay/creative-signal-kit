"""Load my ads: one choice, one connection, then My ads. Meta is made up here."""

import csv
import io
import json
import os
import re
import stat
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipIf
from unittest.mock import patch

import ads_folder as made
import fake_meta as fake
import kit
from src.creative_signal.contracts import ROOT, read


class Case(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.work = self.home / "my-brand"
        self.ads = self.home / "my-brand-ads"
        self.keys = self.home / "keys"
        self.token = self.keys / "meta-token.txt"
        env = {"CREATIVE_SIGNAL_HOME": str(self.keys)}
        self.enterContext(patch.dict(os.environ, env))
        for name in ("META_ACCESS_TOKEN", "META_API_VERSION"):
            os.environ.pop(name, None)
        self.meta = fake.FakeMeta()
        self.enterContext(
            patch("http.client.HTTPSConnection", side_effect=self.connect)
        )

    def connect(self, *args, **options):
        return self.meta.connection(*args, **options)

    def kit(self, *words):
        args = ["--workspace", str(self.work), *map(str, words)]
        with redirect_stderr(io.StringIO()):
            return kit.execute(kit.parser().parse_args(args))

    def load(self, *words):
        result = self.kit("load-ads", *words)
        self.assertNotIn(fake.TOKEN, json.dumps(result))
        self.assertTrue(result["say"])
        return result

    def signed_in(self):
        self.keys.mkdir(exist_ok=True)
        self.token.write_text("# A note\n\n" + fake.TOKEN + "\n", encoding="utf8")

    def rows(self, name):
        with (self.ads / name).open(encoding="utf8", newline="") as file:
            return list(csv.DictReader(file))


class Choose(Case):
    def test_it_first_asks_one_question_with_what_each_way_needs(self):
        first = self.load()
        self.assertEqual(first["step"], "choose")
        self.assertEqual([o["route"] for o in first["options"]], ["mcp", "api"])
        self.assertEqual(
            [o["name"] for o in first["options"]],
            ["Connect through your AI app (MCP)", "Use your own Meta API access"],
        )
        for option in first["options"]:
            self.assertTrue(option["needs"] and option["limits"])
        self.assertIn("Ads Manager", first["fallback"])
        self.assertEqual(self.meta.requests, [])
        self.assertFalse(self.work.exists())

    def test_the_choice_is_kept_and_can_be_changed(self):
        self.load("--route", "api")
        self.assertEqual(self.load()["step"], "connect")
        self.assertEqual(self.load("--route", "mcp")["route"], "mcp")
        self.assertEqual(self.load()["route"], "mcp")

    def test_mcp_gives_the_address_the_tools_and_the_prompt(self):
        step = self.load("--route", "mcp")
        self.assertEqual(step["step"], "connect")
        self.assertEqual(step["address"], "https://mcp.facebook.com/ads")
        self.assertTrue(all(t.startswith("ads_get_") for t in step["allow_only"]))
        self.assertIn("ads.csv: Ad ID", step["prompt"])
        self.assertIn(str(self.ads.resolve()), step["prompt"])
        self.assertNotRegex(step["prompt"], r"START|END\b")
        self.assertIn("load-ads", step["then"])
        self.assertEqual(self.meta.requests, [])

    def test_files_from_ads_manager_stay_possible(self):
        step = self.load("--route", "files")
        self.assertIn("ads.csv", step["do"])
        self.assertIn(str(self.ads.resolve()), step["do"])


class Token(Case):
    def test_it_makes_a_private_place_for_the_token(self):
        step = self.load("--route", "api")
        self.assertEqual(step["step"], "connect")
        self.assertIn(str(self.token), step["say"])
        self.assertIn("Never", step["do"])
        self.assertTrue(self.token.is_file())
        self.assertEqual(self.meta.requests, [])
        # A sibling such as kit-tests can start with the checkout name.
        self.assertFalse(self.token.resolve().is_relative_to(ROOT.resolve()))

    @skipIf(os.name == "nt", "Windows keeps permissions in another way")
    def test_only_the_user_can_read_it(self):
        self.load("--route", "api")
        self.assertEqual(stat.S_IMODE(self.token.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.keys.stat().st_mode), 0o700)
        self.token.write_text(fake.TOKEN, encoding="utf8")
        self.token.chmod(0o644)
        self.load()
        self.assertEqual(stat.S_IMODE(self.token.stat().st_mode), 0o600)

    def test_it_reads_the_ways_an_editor_saves(self):
        self.load("--route", "api")
        for data in (
            ("\ufeff" + fake.TOKEN).encode("utf8"),
            fake.TOKEN.encode("utf-16"),
            f"# Paste below\r\n{fake.TOKEN}\r\n".encode(),
        ):
            self.token.write_bytes(data)
            self.assertEqual(self.load()["step"], "check")

    def test_a_file_that_is_no_token_gets_one_sentence(self):
        self.load("--route", "api")
        for text in ("{\\rtf1 hello}", "two words", "short"):
            self.token.write_text(text, encoding="utf8")
            step = self.load()
            self.assertEqual(step["step"], "connect")
            self.assertNotIn(text, json.dumps(step))
        self.assertEqual(self.meta.requests, [])

    def test_it_can_open_the_file_for_the_person(self):
        with patch("src.creative_signal.meta_token.subprocess.Popen") as run:
            run.return_value.wait.return_value = 0
            step = self.load("--route", "api", "--open-token-file")
            self.assertIn("I opened", step["say"])
            run.return_value.wait.return_value = 1
            step = self.load("--open-token-file")
            self.assertIn("couldn’t open", step["say"])
        self.assertIn(str(self.token), run.call_args.args[0])

    def test_a_folder_made_through_the_connector_goes_straight_on(self):
        self.load("--route", "mcp")
        made.write(
            self.ads,
            [made.ad(1, Question=""), made.ad(2, Question="")],
            made.days(1) + made.days(2),
        )
        look = self.load("--timezone", "America/Vancouver")
        self.assertEqual((look["step"], look["ready"]), ("check", 2))
        self.assertEqual(look["results"]["timezone"], "America/Vancouver")
        self.assertEqual(self.load("--confirm", look["confirmation"])["step"], "done")
        self.assertEqual(self.meta.requests, [])

    def test_the_environment_wins(self):
        self.enterContext(patch.dict(os.environ, META_ACCESS_TOKEN=fake.TOKEN))
        self.assertEqual(self.load("--route", "api")["step"], "check")
        self.assertFalse(self.token.exists())

    def test_what_meta_refuses_becomes_one_plain_sentence(self):
        self.signed_in()
        self.load("--route", "api")
        for path, status, code, words in (
            ("adaccounts", 400, 190, "token no longer works"),
            ("adaccounts", 403, 200, "ads_read"),
            ("adaccounts", 400, 10, "ads_read"),
            ("insights", 400, 80000, "wait"),
            ("insights", 400, 17, "wait"),
            ("adaccounts", 500, 2, "try again"),
        ):
            with self.subTest(code):
                self.meta.fail = {path: (status, code)}
                step = self.load()
                self.assertIn(words, step["say"])
                self.assertNotIn("Private words", json.dumps(step))
                self.assertLess(len(step["say"]), 330)

    def test_it_says_how_long_to_wait_when_meta_says_so(self):
        self.signed_in()
        self.meta.fail = {"insights": (400, 80000)}
        usage = {"1": [{"estimated_time_to_regain_access": 12}]}
        self.meta.headers = {"X-Business-Use-Case-Usage": json.dumps(usage)}
        self.assertIn("12 minutes", self.load("--route", "api")["say"])

    def test_no_connection_gets_a_sentence_too(self):
        self.signed_in()
        self.meta.connection = lambda *a, **k: (_ for _ in ()).throw(OSError("dns"))
        self.assertIn("internet", self.load("--route", "api")["say"])

    def test_a_token_that_sees_no_account(self):
        self.signed_in()
        self.meta.accounts = []
        self.assertIn("ad account", self.load("--route", "api")["say"])


class Load(Case):
    def setUp(self):
        super().setUp()
        self.signed_in()

    def test_from_the_token_to_my_ads(self):
        look = self.load("--route", "api")
        self.assertEqual((look["step"], look["ads"], look["ready"]), ("check", 12, 12))
        self.assertEqual(look["results"]["currency"], "USD")
        self.assertEqual(look["results"]["timezone"], "America/Vancouver")
        self.assertEqual(look["results"]["rows"], 360)
        self.assertFalse(self.work.exists())
        asked = len(self.meta.requests)
        done = self.load("--confirm", look["confirmation"], "--permission", "yes")
        self.assertEqual((done["step"], done["ready"]), ("done", 12))
        self.assertEqual(len(self.meta.requests), asked)  # Saving asks Meta nothing.
        page = (self.work / "ads/index.html").read_text(encoding="utf8")
        self.assertEqual(page.count("data:image/jpeg"), 12)
        self.assertIn("Headline 12", page)
        self.assertTrue((self.work / "ads/board.html").is_file())

    def test_it_only_reads_and_the_token_goes_nowhere_else(self):
        look = self.load("--route", "api")
        self.load("--confirm", look["confirmation"], "--permission", "yes")
        for method, host, target, headers in self.meta.requests:
            self.assertEqual(method, "GET")
            self.assertNotIn(fake.TOKEN, target)
            self.assertEqual("Authorization" in headers, host == "graph.facebook.com")
        for path in self.home.rglob("*"):
            if path.is_file() and path != self.token:
                self.assertNotIn(fake.TOKEN.encode(), path.read_bytes(), path)

    def test_no_meta_id_reaches_a_page_or_the_batch(self):
        look = self.load("--route", "api")
        self.load("--confirm", look["confirmation"])
        for path in self.work.rglob("*"):
            if path.is_file() and path.name != "ids.json":
                self.assertNotRegex(path.read_bytes(), rb"88000000000|act_66")

    def test_it_asks_which_account_only_when_there_are_several(self):
        self.meta.accounts.append(self.meta.account(2, "Second Studio"))
        self.meta.accounts.append(
            self.meta.account(3, "Closed Studio", account_status=101)
        )
        step = self.load("--route", "api")
        self.assertEqual(step["step"], "pick_account")
        self.assertEqual(step["accounts"], ["Kilnleaf Studio", "Second Studio"])
        self.assertEqual(self.load("--account", "second studio")["step"], "check")
        used = [t for _, _, t, _ in self.meta.requests if "insights" in t]
        self.assertTrue(all("act_660000000002/" in t for t in used), used)
        self.assertEqual(self.load()["step"], "check")
        self.assertEqual(self.load("--account", "Nobody")["step"], "pick_account")

    def test_two_accounts_with_one_name_can_be_told_apart(self):
        self.meta.accounts.append(self.meta.account(2, "Kilnleaf Studio"))
        step = self.load("--route", "api")
        self.assertEqual(len(set(step["accounts"])), 2)
        self.assertEqual(self.load("--account", step["accounts"][1])["step"], "check")
        used = [t for _, _, t, _ in self.meta.requests if "insights" in t]
        self.assertIn("act_660000000002/", used[-1])

    def test_a_day_without_clicks_is_zero_only_when_the_total_proves_it(self):
        """Meta leaves a zero out. The ad's own total shows if nothing is missing."""
        self.meta.quiet = {(fake.ad_id(1), d) for d in range(1, 11)}
        self.meta.silent = {fake.ad_id(2)}
        look = self.load("--route", "api")
        clicks = {}
        for row in self.rows("results.csv"):
            clicks.setdefault(row["Ad ID"], set()).add(row["Outbound clicks"])
        self.assertEqual(clicks[fake.ad_id(1)], {"0", "11"})
        self.assertEqual(clicks[fake.ad_id(2)], {""})
        self.assertIn("Made-up ad 2", " ".join(look["ask"]))

    def test_every_kind_of_ad(self):
        cards = [
            {"name": f"Card {n}", "image_hash": fake.image_hash(20 + n)}
            for n in (1, 2, 3)
        ]
        cards[2]["image_hash"] = fake.image_hash(99)  # Meta has no picture for it.
        video = {"video_id": "55", "title": "Watch", "message": "A video"}
        video["call_to_action"] = {
            "type": "SIGN_UP",
            "value": {"link": "https://kilnleaf.example/a"},
        }
        mixed = {"bodies": [{"text": "A"}, {"text": "B"}], "titles": [{"text": "T"}]}
        shared = {
            "body": "An old post",
            "title": "From the page",
            "call_to_action_type": "NO_BUTTON",
            "link_url": "https://kilnleaf.example/b",
            "image_hash": fake.image_hash(5),
        }
        self.meta.ads = {
            row["id"]: row
            for row in (
                fake.ad(1, fake.creative(1, child_attachments=cards)),
                fake.ad(2, {"object_story_spec": {"video_data": video}}),
                fake.ad(3, {"asset_feed_spec": mixed}),
                fake.ad(4, {"object_story_spec": {"template_data": {"name": "x"}}}),
                fake.ad(5, shared, effective_status="PAUSED"),
            )
        }
        look = self.load("--route", "api")
        rows = {row["Ad ID"][-1]: row for row in self.rows("ads.csv")}
        self.assertEqual(rows["1"]["Format"], "carousel")
        self.assertEqual(rows["1"]["Card headlines"], "Card 1 | Card 2 | Card 3")
        self.assertEqual(rows["1"]["Files"].count("|"), 2)
        self.assertEqual(
            (rows["2"]["Format"], rows["2"]["Button"]), ("video", "Sign up")
        )
        self.assertEqual(rows["2"]["Link"], "https://kilnleaf.example/a")
        self.assertEqual((rows["3"]["Format"], rows["4"]["Format"]), ("mixed",) * 2)
        self.assertEqual((rows["5"]["Button"], rows["5"]["Status"]), ("none", "PAUSED"))
        self.assertEqual(look["ready"], 1)
        said = " ".join(look["check"])
        self.assertIn("Made-up ad 2", said)  # Its video has to be added by hand.
        self.assertIn(rows["2"]["Files"], said)
        self.load("--confirm", look["confirmation"])
        page = (self.work / "ads/index.html").read_text(encoding="utf8")
        self.assertIn("Add the picture for card 3.", page)
        self.assertIn("Add the video.", page)

    def test_words_that_could_break_the_file_arrive_whole(self):
        words = 'Line one\nLine "two", three | four; é 陶'
        self.meta.ads = {fake.ad_id(1): fake.ad(1, fake.creative(1, message=words))}
        look = self.load("--route", "api")
        self.load("--confirm", look["confirmation"])
        unit = read(self.work / "ads/batch.json")["units"][0]
        self.assertEqual(unit["copy"]["primary"], words)

    def test_stopping_halfway_continues_without_getting_pictures_twice(self):
        self.meta.fail = {fake.image_hash(7): (500, 1)}
        first = self.load("--route", "api")
        self.assertEqual(first["step"], "check")
        self.assertEqual(first["ready"], 11)
        self.meta.requests.clear()
        self.assertEqual(self.load()["ready"], 12)
        got = [t for _, host, t, _ in self.meta.requests if host == fake.PIXELS]
        self.assertEqual(len(got), 1)

    def test_a_limit_halfway_keeps_the_last_good_files(self):
        self.load("--route", "api")
        before = (self.ads / "results.csv").read_bytes()
        self.meta.fail = {"/insights": (400, 17)}
        self.assertEqual(self.load()["step"], "wait")
        self.assertEqual((self.ads / "results.csv").read_bytes(), before)

    def test_too_much_at_once_is_asked_in_smaller_parts(self):
        self.meta.fail = {"/insights": (500, 1)}
        self.assertEqual(self.load("--route", "api")["results"]["rows"], 360)

    def test_pictures_only_come_from_meta(self):
        shared = {"title": "T", "body": "B", "image_url": "https://evil.example/x.png"}
        self.meta.ads = {fake.ad_id(1): fake.ad(1, shared)}
        self.assertEqual(self.load("--route", "api")["ready"], 0)
        hosts = {host for _, host, _, _ in self.meta.requests}
        self.assertEqual(hosts, {"graph.facebook.com"})

    def test_a_fix_made_by_hand_survives_the_next_load(self):
        self.meta.ads = {fake.ad_id(1): fake.ad(1, fake.creative(1, name=None))}
        look = self.load("--route", "api")
        self.load("--confirm", look["confirmation"])
        text = (self.ads / "to-fix.csv").read_text(encoding="utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(text)))
        rows[0]["Headline"] = "Written by hand"
        with (self.ads / "to-fix.csv").open("w", encoding="utf8", newline="") as file:
            out = csv.DictWriter(file, rows[0])
            out.writeheader()
            out.writerows(rows)
        look = self.load()
        self.assertEqual(look["ready"], 1)
        self.load("--confirm", look["confirmation"])
        self.assertEqual(self.load()["ready"], 1)

    def test_rows_someone_added_by_hand_are_not_lost(self):
        self.load("--route", "api")
        path = self.ads / "ads.csv"
        path.write_text(path.read_text(encoding="utf8") + "mine\n", encoding="utf8")
        self.load()
        kept = list(self.ads.glob("ads-before-*.csv"))
        self.assertEqual(len(kept), 1)
        self.assertIn("mine", kept[0].read_text(encoding="utf8"))

    def test_no_ads_in_those_days(self):
        self.meta.ads = {}
        step = self.load("--route", "api")
        self.assertIn("No ads ran", step["say"])

    def test_other_dates(self):
        look = self.load("--route", "api", "--days", "7")
        self.assertEqual(look["results"]["rows"], 84)
        with self.assertRaisesRegex(ValueError, "days"):
            self.load("--days", "0")


class QuickStart(Case):
    """No brand interview first. Labels come when someone wants them."""

    def setUp(self):
        super().setUp()
        self.signed_in()
        look = self.load("--route", "api")
        self.load("--confirm", look["confirmation"], "--permission", "yes")

    def topics(self, **changes):
        path = self.home / "topics.json"
        topics = {
            "needs": {"first_visit": "What happens in my first class?"},
            "audiences": ["first_timers"],
            "themes": ["orientation", "materials"],
            **changes,
        }
        path.write_text(json.dumps(topics), encoding="utf8")
        return path

    def test_the_simple_workspace_says_what_is_still_open(self):
        brand = read(self.work / "brand.json")
        self.assertEqual(brand["brand_name"], "Kilnleaf Studio")
        self.assertEqual(brand["locations"]["main"]["host"], "harbour.kilnleaf.example")
        self.assertFalse((self.work / "learning/history.sqlite").exists())
        self.assertNotIn("Not sorted yet", (self.work / "index.html").read_text("utf8"))
        with self.assertRaisesRegex(ValueError, "save-topics"):
            self.kit("save-labels")

    def test_topics_open_the_way_to_labels(self):
        done = self.kit("save-topics", self.topics())
        self.assertEqual(done["questions"], 1)
        self.assertIn("save-labels --with assistant", done["next"])
        job = self.kit("save-labels", "--with", "assistant")
        self.assertEqual(len(job["to_label"]), 12)
        self.assertNotIn("not_sorted", json.dumps(job))
        look = self.load()
        self.assertEqual(look["ready"], 12)

    def test_topics_that_do_not_fit_change_nothing(self):
        before = (self.work / "brand.json").read_bytes()
        for wrong in ({"needs": {}}, {"themes": ["Has spaces"]}, {"extra": 1}):
            with self.assertRaises(ValueError):
                self.kit("save-topics", self.topics(**wrong))
        self.assertEqual((self.work / "brand.json").read_bytes(), before)

    def test_topics_in_use_stay(self):
        self.kit("save-topics", self.topics())
        with self.assertRaisesRegex(ValueError, "already"):
            self.kit("save-topics", self.topics(needs={"other": "Another question?"}))
        more = {"first_visit": "What happens in my first class?", "clay": "Which clay?"}
        self.assertEqual(
            self.kit("save-topics", self.topics(needs=more))["questions"], 2
        )


class Guides(TestCase):
    def test_agents_find_the_way_where_they_look_first(self):
        for name in ("AGENTS.md", "README.md", "skills/start/SKILL.md"):
            text = (ROOT / name).read_text(encoding="utf8")
            self.assertIn("load my ads", text.lower(), name)
        for name in ("AGENTS.md", "skills/start/SKILL.md"):
            self.assertIn("load-ads", (ROOT / name).read_text(encoding="utf8"), name)

    def test_no_guide_promises_one_lifetime_for_every_token(self):
        text = (ROOT / "docs/meta.md").read_text(encoding="utf8")
        self.assertRegex(text, r"doesn’t expire|don’t expire")
        self.assertIsNone(re.search(r"lasts about 60 days\]", text))
