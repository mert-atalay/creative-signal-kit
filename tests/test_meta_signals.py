"""Meta's own signals about variety and fatigue. Every answer of Meta is made up here."""

import json
import re
from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch

import fake_meta as fake
import fake_signals as made
from fake_signals import DATA, EAST, FATIGUE, FATIGUED, LABEL, SCORE, WEST
from page_numbers import data_of
from src.creative_signal import meta_signals, signals_view
from src.creative_signal.ad_store import Store
from src.creative_signal.meta_ads import Reader, Refused
from test_load_ads import Case

ACCOUNT = "660000000001"
PRIVATE = (fake.TOKEN, "Private words", "x.example", "access_token")


class Signals(Case):
    def setUp(self):
        super().setUp()
        self.meta = made.SignalMeta()
        self.signed_in()

    def first_load(self, *words):
        look = self.load("--route", "api", *words)
        self.assertEqual(look["step"], "check", look)
        return look, self.load("--confirm", look["confirmation"], "--permission", "yes")

    def ask(self, *words):
        found = self.kit("meta-signals", *words)
        self.clean(json.dumps(found))
        return found

    def saved(self):
        return self.work / "ads" / meta_signals.FILE

    def readings(self):
        return meta_signals.load(self.saved())

    def page(self):
        return (self.work / "ads/index.html").read_text(encoding="utf8")

    def view(self):
        """What the page shows. It has to be what an answer says, too."""
        shown = data_of(self.page())["meta"]
        told = self.kit("ask-ads", "meta")
        self.assertEqual(told["say"], shown["say"])
        if shown["state"] == "asked":
            self.assertEqual(told["asked"], shown["asked"])
            names = [s["name"] for s in told["ad_sets"]]
            self.assertEqual(names, [s["name"] for s in shown["sets"]])
            for one, other in zip(told["ad_sets"], shown["sets"]):
                for key in ("signals", "none", "kit", "together"):
                    self.assertEqual(one[key], other[key])
                self.assertEqual([ad["ad"] for ad in one["ads"]], other["ads"])
            for one, other in zip(told["fatigue"], shown["tired"], strict=True):
                self.assertEqual({k: one[k] for k in other}, other)
        return shown

    def state(self, field, level="Ad set", source="adsinsights"):
        rows = [
            row
            for row in self.view()["asked"]
            if (row["source"], row["level"]) == (f"{source}.{field}", level)
        ]
        self.assertEqual(len(rows), 1)
        return rows[0]["state"]

    def set_named(self, name):
        return next(s for s in self.view()["sets"] if s["name"] == name)

    def clean(self, text):
        for private in PRIVATE:
            self.assertNotIn(private, text)

    def nothing_private_is_saved(self):
        for path in [*self.work.rglob("*"), *self.ads.rglob("*")]:
            if path.suffix in (".json", ".html", ".csv"):
                self.clean(path.read_text(encoding="utf8"))


class OnlyOnRequest(Signals):
    def files(self):
        """Everything a load writes, except for what holds the time of day."""
        found = {}
        for root in (self.ads, self.work):
            for path in root.rglob("*"):
                if path.is_file():
                    found[path.relative_to(self.home).as_posix()] = path.read_bytes()
        found = {n: b for n, b in found.items() if meta_signals.FILE not in n}
        source = json.loads(found.pop("my-brand-ads/source.json"))
        for key in ("used", "read"):  # These hold the time a file was written.
            source.pop(key, None)
        batch = json.loads(found.pop("my-brand/ads/batch.json"))
        batch.pop("as_of")
        pages = ("my-brand/ads/index.html", "my-brand/ads/board.html")
        page = data_of(found.pop(pages[0]).decode())
        page.pop("meta")
        found.pop(pages[1])
        # When a file was last changed, in nanoseconds. Each run writes its own.
        when = rb"\b1[0-9]{18}\b"
        found = {name: re.sub(when, b"0", body) for name, body in found.items()}
        return found, source, batch, page

    def run_once(self, *words):
        look, _ = self.first_load(*words)
        base = [
            (method, host, target)
            for method, host, target, _ in self.meta.requests
            if "creative_" not in target and "adset_name" not in target
        ]
        for key in ("confirmation", "then", "check"):
            look.pop(key)
        return look, base, self.files()

    def again(self):
        """The same account and an empty computer."""
        import shutil

        for folder in (self.work, self.ads):
            shutil.rmtree(folder)
        self.meta.requests.clear()

    def test_a_load_without_the_option_asks_and_keeps_nothing_about_them(self):
        self.meta.say("adset", LABEL, WEST, "LOW")
        self.first_load()
        self.assertEqual(made.signal_requests(self.meta), [])
        self.assertFalse(self.saved().exists())
        self.assertFalse((self.ads / meta_signals.FILE).exists())
        self.assertEqual(self.view()["state"], "not_asked")
        self.assertIn("Nobody asked Meta", self.view()["say"])

    def test_the_load_is_the_same_with_it_and_when_every_signal_fails(self):
        plain = self.run_once()
        self.assertEqual(len(plain[1]), len(self.meta.requests))
        for refuse in (
            {},
            {field: (400, 100) for field in meta_signals.FIELDS},
            {field: (403, 200) for field in meta_signals.FIELDS},
            {field: (500, 2) for field in meta_signals.FIELDS},
            {"place": (400, 613)},
            {"place": (401, 190)},
        ):
            with self.subTest(refuse=refuse):
                self.again()
                self.meta.refuse = refuse
                found = self.run_once("--meta-signals")
                self.assertEqual(found, plain)
                self.assertTrue(made.signal_requests(self.meta))
                self.assertEqual(self.view()["state"], "asked")
                self.nothing_private_is_saved()

    def test_every_request_only_reads(self):
        self.first_load("--meta-signals")
        self.ask()
        self.assertEqual({method for method, *_ in self.meta.requests}, {"GET"})
        self.assertFalse([t for _, _, t, _ in self.meta.requests if fake.TOKEN in t])

    def test_the_other_ways_to_connect_say_where_it_works(self):
        for route in ("mcp", "files"):
            with self.assertRaisesRegex(ValueError, "Only your own Meta API access"):
                self.load("--route", route, "--meta-signals")
        self.assertEqual(self.meta.requests, [])

    def test_it_belongs_to_the_run_that_reads(self):
        look = self.load("--route", "api")
        with self.assertRaisesRegex(ValueError, "in the run that reads"):
            self.load("--confirm", look["confirmation"], "--meta-signals")

    def test_a_load_with_nothing_new_still_brings_them(self):
        self.first_load()
        self.meta.say("adset", LABEL, WEST, "LOW")
        found = self.load("--meta-signals")
        self.assertEqual(found["step"], "nothing_new")
        self.assertIn("1 of 2 ad sets", found["meta_signals"])
        self.assertEqual(self.view()["state"], "asked")
        self.assertFalse((self.ads / meta_signals.FILE).exists())


class States(Signals):
    def setUp(self):
        super().setUp()
        self.first_load()
        self.meta.requests.clear()

    def test_each_reason_is_kept_apart(self):
        for status, code, state in (
            (400, 100, "unsupported"),
            (403, 200, "not_permitted"),
            (400, 10, "not_permitted"),
            (400, 99999, "malformed"),
            (500, 2, "failed"),
        ):
            with self.subTest(code=code):
                self.meta.refuse = {SCORE: (status, code)}
                self.meta.say("adset", LABEL, WEST, "LOW")
                self.ask()
                self.assertEqual(self.state(SCORE), state)
                # One refused field hides none of the others.
                self.assertEqual(self.state(LABEL), "given")
                self.assertEqual(self.state(FATIGUE), "empty")
                self.assertIn("LOW", json.dumps(self.set_named("West")["signals"]))
                self.nothing_private_is_saved()

    def test_a_limit_stops_the_questions_at_once(self):
        self.meta.refuse = {FATIGUE: (400, 80004)}
        self.meta.say("adset", LABEL, WEST, "LOW")
        self.ask()
        asked = made.signal_requests(self.meta)
        self.assertEqual(len(asked), 2)  # Who is in which set, and the first question.
        self.assertEqual(self.state(FATIGUE), "limited")
        self.assertEqual(self.state(LABEL, "Ad"), "limited")

    def test_a_refusal_is_never_asked_again_and_again(self):
        self.meta.refuse = {field: (400, 100) for field in meta_signals.FIELDS}
        self.ask()
        self.assertLessEqual(len(made.signal_requests(self.meta)), 19)
        self.meta.requests.clear()
        self.meta.refuse = {field: (500, 2) for field in meta_signals.FIELDS}
        self.ask()
        self.assertLessEqual(len(made.signal_requests(self.meta)), 4)

    def test_zero_is_a_number_and_empty_is_none(self):
        for value in ("0", 0, 0.0, "0.00", ["0"]):
            with self.subTest(value=value):
                self.meta.say("adset", SCORE, WEST, value)
                self.ask()
                (signal,) = self.set_named("West")["signals"]
                self.assertEqual(signal["state"], "zero")
                self.assertIn("0", signal["text"])
                self.assertIn("doesn’t publish", signal["note"])
                # The other set has no number, and that isn't zero.
                self.assertEqual(self.set_named("East")["signals"], [])
                self.assertIn(
                    "Diversity score: No data", self.set_named("East")["none"]
                )
        for value in ("", None, [], {}, " ", [{}]):
            with self.subTest(value=value):
                for field in (SCORE, FATIGUED):
                    self.meta.say("adset", field, WEST, value)
                self.ask()
                self.assertEqual(self.state(SCORE), "empty")
                self.assertEqual(self.state(FATIGUED), "empty")

    def test_what_meta_may_not_say_is_not_shown(self):
        deep = "x"
        for _ in range(9):
            deep = [deep]
        for field, value, state in (
            (LABEL, 7, "malformed"),
            (LABEL, {"a": 1}, "malformed"),
            (LABEL, True, "malformed"),
            (SCORE, float("nan"), "malformed"),
            (SCORE, [{"a": 1}], "malformed"),
            (FATIGUE, "a word", "malformed"),
            (LABEL, "x y " * 60, "too_large"),
            (DATA, [{"a": "x y " * 9000}], "too_large"),
            (DATA, deep, "too_large"),
        ):
            with self.subTest(field=field, state=state):
                self.meta.said = {}
                self.saved().unlink(missing_ok=True)
                self.meta.say("adset", field, WEST, value)
                self.ask()
                self.assertEqual(self.state(field), state)
                self.assertEqual(self.set_named("West")["signals"], [])
                self.assertLess(self.saved().stat().st_size, 100_000)

    def test_answers_that_are_no_answers(self):
        for body in (b"[]", b"{", b'{"data": 5}', b'{"data": [[1], "x"]}', b"null"):
            with self.subTest(body=body):
                self.meta.whole = {("adsinsights", "adset"): body}
                self.meta.say("ad", LABEL, fake.ad_id(1), "LOW")
                self.assertEqual(self.ask()["step"], "done")
                self.assertIn(self.state(LABEL), ("malformed", "empty"))
                self.assertEqual(self.state(LABEL, "Ad"), "given")

    def test_an_answer_about_another_account_is_not_used(self):
        row = json.dumps({"data": [{"account_id": "661234", LABEL: "LOW"}]}).encode()
        self.meta.whole = {("adsinsights", "account"): row}
        self.ask()
        self.assertEqual(self.state(LABEL, "Ad account"), "malformed")
        self.assertEqual(self.view()["whole"]["signals"], [])
        self.assertNotIn("661234", self.saved().read_text("utf8"))

    def test_every_page_of_an_answer_counts(self):
        """Meta gives 100 rows at once here."""
        self.meta.ads = {r["id"]: r for r in (fake.ad(n) for n in range(1, 231))}
        for ident in self.meta.ads:
            self.meta.say("ad", LABEL, ident, "MADE_UP")
        self.ask()
        row = next(a for a in self.readings()[-1]["asks"] if a["level"] == "ad")
        self.assertEqual(row["listed"], 230)
        after = [q["after"] for _, q in made.signal_requests(self.meta) if "after" in q]
        self.assertEqual(after.count("200"), 2)
        west = self.set_named("West")
        self.assertEqual((len(west["ads"]), west["others"]), (6, 0))
        self.assertEqual(self.set_named("East")["others"], 218)

    def test_a_token_that_stopped_asks_for_a_new_one(self):
        self.meta.fail["me/adaccounts"] = (401, 190)
        found = self.ask()
        self.assertEqual((found["step"], found["saved"]), ("connect", False))
        self.assertIn("meta-signals --open-token-file", found["then"])
        self.assertFalse(self.saved().exists())

    def test_no_token_yet(self):
        self.token.unlink()
        found = self.ask()
        self.assertEqual(found["step"], "connect")
        self.assertTrue(found["then"].endswith("meta-signals"))
        self.assertEqual(self.meta.requests, [])


class Scope(Signals):
    def setUp(self):
        super().setUp()
        self.first_load()

    def test_what_a_set_got_never_moves_to_its_ads(self):
        self.meta.say("adset", LABEL, WEST, "MADE_UP_WORD")
        self.meta.say("adset", SCORE, WEST, "0.31", source="adset")
        self.ask()
        shown = self.view()
        self.assertNotIn("MADE_UP_WORD", json.dumps(shown["ads"]))
        self.assertTrue(all(ad["signals"] == [] for ad in shown["ads"].values()))
        for row in self.readings()[-1]["observations"]:
            self.assertEqual((row["level"], row["id"]), ("adset", WEST))
            self.assertEqual(row["name"], "West")
            self.assertEqual(row["ads"], [fake.ad_id(n) for n in range(1, 7)])
        found = self.kit("ask-ads", "ad", "--ad", "ad-001")["from_meta"]
        self.assertEqual(found["signals"], [])
        self.assertIn("MADE_UP_WORD", json.dumps(found["ad_set"]))
        self.assertIn("no signal about", found["say"])

    def test_an_observation_says_where_when_and_for_what_it_is(self):
        self.meta.say("ad", LABEL, fake.ad_id(3), "MADE_UP")
        self.meta.say("adset", SCORE, WEST, ["0.4"], source="adset")
        self.ask("--days", "14")
        ad, one = self.readings()[-1]["observations"]
        self.assertEqual(ad["source"], "adsinsights.creative_diversity_label")
        self.assertEqual((ad["level"], ad["id"]), ("ad", fake.ad_id(3)))
        self.assertEqual((ad["version"], ad["value"]), ("v27.0", "MADE_UP"))
        self.assertEqual(ad["state"], "given")
        days = date.fromisoformat(ad["last"]) - date.fromisoformat(ad["first"])
        self.assertEqual(days.days, 13)
        self.assertRegex(ad["read_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        # A field of the ad set itself has no days of its own.
        self.assertEqual((one["source"], one["first"]), (f"adset.{SCORE}", None))
        self.assertEqual(self.view()["ads"]["ad-003"]["signals"][0]["text"], "MADE_UP")
        self.assertEqual(self.view()["ads"]["ad-004"]["signals"], [])

    def test_nothing_of_it_is_in_the_results_or_the_ads(self):
        records = lambda: [
            path.read_bytes() for path in sorted((self.work / "ads/records").iterdir())
        ]
        before = records(), (self.work / "ads/settings.json").read_bytes()
        answers = {q: self.kit("ask-ads", q) for q in ("stop", "more", "make", "works")}
        self.meta.say("adset", LABEL, WEST, "LOW")
        self.meta.say("account", FATIGUED, ACCOUNT, [{"ad_id": fake.ad_id(2)}])
        self.ask()
        after = records(), (self.work / "ads/settings.json").read_bytes()
        self.assertEqual(before, after)
        for question, answer in answers.items():
            self.assertEqual(self.kit("ask-ads", question), answer, question)

    def test_alike_has_both_views_side_by_side(self):
        plain = self.kit("ask-ads", "alike")
        self.assertNotIn("from_meta", plain)
        self.meta.say("adset", LABEL, WEST, "LOW")
        self.ask()
        found = self.kit("ask-ads", "alike")
        from_meta = found.pop("from_meta")
        self.assertEqual(found, plain)
        self.assertEqual(len(from_meta["ad_sets"]), 2)
        self.assertIn("doesn’t publish", " ".join(from_meta["difference"]))

    def test_a_choice_of_ads_keeps_their_sets(self):
        self.meta.say("adset", LABEL, WEST, "LOW")
        self.ask()
        found = self.kit("ask-ads", "meta", "--days", "7")
        self.assertIn("whatever days you chose", " ".join(found["notes"]))
        one = self.kit("ask-ads", "meta", "--ad", "Made-up ad 9")
        self.assertEqual(one["ad_set"]["name"], "East")

    def test_a_draft_has_none_and_the_answer_says_so(self):
        for name in ("new-001", "NEW-12"):
            with self.assertRaisesRegex(ValueError, "is a draft. Meta rates what it"):
                self.kit("ask-ads", "meta", "--ad", name)


class OtherAccount(Signals):
    def setUp(self):
        super().setUp()
        self.meta.accounts.append(self.meta.account(2, "Second Studio"))
        look = self.load("--route", "api", "--account", "Kilnleaf Studio")
        self.load("--confirm", look["confirmation"], "--permission", "yes")
        self.meta.requests.clear()

    def test_the_account_of_the_ads_is_the_one_that_is_asked(self):
        self.ask()
        paths = {path for path, _ in made.signal_requests(self.meta)}
        self.assertTrue(all(ACCOUNT in path for path in paths))

    def test_another_account_is_never_asked(self):
        found = self.ask("--account", "Second Studio")
        self.assertEqual((found["step"], found["saved"]), ("other_account", False))
        self.assertEqual(self.meta.requests, [])

    def test_a_token_for_another_account_changes_nothing(self):
        self.meta.accounts.pop(0)
        found = self.ask()
        self.assertEqual((found["step"], found["saved"]), ("connect", False))
        self.assertIn("can’t see Kilnleaf Studio", found["say"])
        self.assertEqual(made.signal_requests(self.meta), [])

    def test_saved_signals_of_another_account_are_not_shown(self):
        self.meta.say("adset", LABEL, WEST, "SECRET_OF_THE_OTHER")
        self.ask()
        text = self.saved().read_text("utf8").replace(ACCOUNT, "660000000002")
        self.saved().write_text(text, encoding="utf8")
        self.kit("pages")
        self.assertEqual(self.view()["state"], "other_account")
        self.assertNotIn("SECRET_OF_THE_OTHER", self.page())

    def test_a_waiting_reading_of_another_account_is_dropped_once(self):
        self.meta.ads |= {r["id"]: r for r in [fake.ad(13)]}
        look = self.load("--meta-signals")
        waiting = self.ads / meta_signals.FILE
        text = waiting.read_text("utf8").replace(ACCOUNT, "660000000002")
        waiting.write_text(text, encoding="utf8")
        done = self.load("--confirm", look["confirmation"], "--permission", "yes")
        self.assertEqual(done["step"], "done")
        self.assertIn("another ad account", done["meta_signals"])
        self.assertFalse(waiting.exists())
        self.assertFalse(self.saved().exists())

    def test_a_waiting_file_that_is_broken_is_never_saved(self):
        self.meta.ads |= {r["id"]: r for r in [fake.ad(13)]}
        look = self.load("--meta-signals")
        waiting = self.ads / meta_signals.FILE
        broken = json.loads(waiting.read_text("utf8"))
        broken["observations"] = [{"value": 1}]
        waiting.write_text(json.dumps(broken), encoding="utf8")
        done = self.load("--confirm", look["confirmation"], "--permission", "yes")
        self.assertEqual(done["step"], "done")
        self.assertIn("couldn’t be saved", done["meta_signals"])
        self.assertFalse(self.saved().exists())

    def test_without_a_noted_account_the_ads_have_to_be_there(self):
        """Such as ads that came from files."""
        source = json.loads((self.ads / "source.json").read_text("utf8"))
        for key in ("home", "account"):
            source.pop(key)
        (self.ads / "source.json").write_text(json.dumps(source), encoding="utf8")
        self.assertEqual(self.ask()["step"], "pick_account")
        self.assertEqual(self.ask("--account", "Kilnleaf Studio")["step"], "done")
        self.saved().unlink()
        self.meta.ads = {r["id"]: r for r in [fake.ad(77)]}
        found = self.ask("--account", "Second Studio")
        self.assertEqual((found["step"], found["saved"]), ("other_account", False))
        self.assertFalse(self.saved().exists())


class History(Signals):
    def setUp(self):
        super().setUp()
        self.first_load()

    def read_at(self, stamp):
        return patch.object(meta_signals, "now", return_value=stamp)

    def test_the_same_again_is_no_duplicate(self):
        self.meta.say("adset", LABEL, WEST, "LOW")
        for hour in (1, 2, 3):
            with self.read_at(f"2026-12-31T0{hour}:00:00Z"):
                self.ask()
        (one,) = self.readings()
        self.assertEqual(one["read_at"], "2026-12-31T01:00:00Z")
        self.assertEqual(one["seen_at"], "2026-12-31T03:00:00Z")
        before = self.saved().read_bytes()
        meta_signals.save(self.work, one)
        self.assertEqual(self.saved().read_bytes(), before)

    def test_history_stays_and_the_newest_counts(self):
        for hour, word in enumerate(("LOW", "HIGH", "LOW"), 1):
            self.meta.say("adset", LABEL, WEST, word)
            with self.read_at(f"2026-12-31T0{hour}:00:00Z"):
                self.ask()
        words = [r["observations"][0]["value"] for r in self.readings()]
        self.assertEqual(words, ["LOW", "HIGH", "LOW"])
        self.assertEqual(self.set_named("West")["signals"][0]["text"], "LOW")

    def test_an_older_reading_never_replaces_a_newer_one(self):
        """A load that waited for a yes while someone asked again."""
        self.meta.say("adset", LABEL, WEST, "OLDER")
        self.meta.ads |= {r["id"]: r for r in [fake.ad(13)]}
        with self.read_at("2026-12-31T01:00:00Z"):
            look = self.load("--meta-signals")
        self.assertEqual(look["step"], "check")
        self.assertIn("What Meta says", " ".join(look["check"]))
        self.meta.say("adset", LABEL, WEST, "NEWER")
        with self.read_at("2026-12-31T02:00:00Z"):
            self.ask()
        done = self.load("--confirm", look["confirmation"], "--permission", "yes")
        self.assertEqual(done["step"], "done")
        self.assertEqual(len(self.readings()), 2)
        self.assertEqual(self.set_named("West")["signals"][0]["text"], "NEWER")

    def test_a_failed_question_keeps_the_earlier_answer_in_sight(self):
        self.meta.say("adset", LABEL, WEST, "LOW")
        with self.read_at("2026-12-31T01:00:00Z"):
            self.ask()
        for refuse in ({LABEL: (400, 100)}, {"place": (400, 17)}):
            with self.subTest(refuse=refuse), self.read_at("2026-12-31T02:00:00Z"):
                self.meta.refuse = refuse
                self.ask()
                west = self.set_named("West")
                (signal,) = west["signals"]
                self.assertEqual(signal["text"], "")
                self.assertEqual(signal["before"]["text"], "LOW")
                self.assertIn("earlier answer", signal["before"]["said"])
                self.assertFalse(west["rated"])
                self.assertEqual(west["together"], [])

    def test_old_signals_say_that_they_are_old(self):
        self.ask()
        self.assertEqual(self.view()["old"], "")
        brand, _, ads, guide, _ = self.loaded()
        state = Store(self.work).load()
        today = date.fromisoformat(self.readings()[0]["seen_on"])
        for days, old in ((7, False), (8, True)):
            found = signals_view.shown(
                self.work, ads, brand, guide, state, str(today + timedelta(days))
            )
            self.assertEqual(bool(found["old"]), old)
        # Newer results make them old at once.
        newest = str(today + timedelta(1))
        ads[0]["daily"][newest] = ads[0]["daily"][max(ads[0]["daily"])]
        found = signals_view.shown(self.work, ads, brand, guide, state, str(today))
        self.assertIn("your results to", found["old"])

    def loaded(self):
        from src.creative_signal.ad_import import load

        return load(self.work)

    def test_ads_without_results_still_show_what_meta_says(self):
        self.meta.say("adset", LABEL, WEST, "LOW")
        self.meta.say("account", FATIGUED, ACCOUNT, [{"ad_id": fake.ad_id(1)}])
        self.ask()
        brand, _, ads, guide, _ = self.loaded()
        for ad in ads:
            ad["daily"] = {}
        state = Store(self.work).load()
        found = signals_view.shown(self.work, ads, brand, guide, state, "2026-12-31")
        self.assertEqual(found["state"], "asked", found)
        self.assertIn("no cost is compared", found["tired"][0]["kit"])

    def test_a_workspace_without_signals_opens_as_before(self):
        self.assertFalse(self.saved().exists())
        before = {p: p.read_bytes() for p in (self.work / "ads").rglob("*.json")}
        self.kit("pages")
        self.kit("ask-ads", "ad", "--ad", "ad-001")
        after = {p: p.read_bytes() for p in (self.work / "ads").rglob("*.json")}
        (
            before.pop(self.work / "ads/batch.json"),
            after.pop(self.work / "ads/batch.json"),
        )
        self.assertEqual(before, after)
        self.assertNotIn("from_meta", self.kit("ask-ads", "ad", "--ad", "ad-001"))

    def test_a_broken_file_stops_nothing_and_is_kept(self):
        for text in (
            "{",
            '{"schema": "creative-signal/meta-signals-v9"}',
            "[]",
            "[" * 9000,
        ):
            with self.subTest(text=text[:20]):
                self.saved().write_text(text, encoding="utf8")
                self.kit("pages")
                self.assertEqual(self.view()["state"], "unreadable")
                self.assertTrue(self.kit("ask-ads", "stop")["say"])
                with self.assertRaisesRegex(ValueError, "can’t be read"):
                    self.ask()
                self.assertEqual(self.saved().read_text("utf8"), text)
                done = self.load("--meta-signals")
                self.assertEqual(done["step"], "nothing_new")
                self.assertIn("can’t be read", done["meta_signals"])


class Together(Signals):
    """What both views mean next to each other."""

    def setUp(self):
        super().setUp()
        # Ad 1 and 2 cost more in the last week, and ad 3 and 4 don't.
        last = date.fromisoformat(self.newest())
        self.meta.actions["lead"] = lambda n, day: (
            1 if n < 3 and (last - day).days < 7 else 4
        )
        look = self.load(
            "--route", "api", "--result", "Leads, website and Meta together"
        )
        self.load("--confirm", look["confirmation"], "--permission", "yes")

    def newest(self):
        from src.creative_signal import ad_import

        today = date.fromisoformat(ad_import._today("America/Vancouver"))
        return str(today - timedelta(1))

    def tired(self, name):
        rows = {row["ad"]: row for row in self.view()["tired"]}
        return rows.get(name)

    def test_the_four_cases_of_fatigue_are_two_facts_each(self):
        listed = [{"ad_id": fake.ad_id(1)}, {"ad_id": fake.ad_id(3)}]
        self.meta.say("account", FATIGUED, ACCOUNT, listed)
        self.ask()
        both, cost = self.tired("ad-001"), self.tired("ad-002")
        self.assertIn("isn’t the reason for the cost", both["together"])
        self.assertIn("went up from", both["kit"])
        self.assertIn("alone is no fatigue", cost["together"])
        self.assertIn("doesn’t find it", cost["meta"])
        self.assertIn("isn’t one to stop", self.tired("ad-003")["together"])
        self.assertIn("No clear change", self.tired("ad-003")["kit"])
        self.assertIsNone(self.tired("ad-004"))

    def test_a_cost_that_cannot_be_compared_is_not_called_steady(self):
        self.meta.say("account", FATIGUED, ACCOUNT, [{"ad_id": fake.ad_id(1)}])
        self.ask()
        with patch.object(signals_view, "periods", return_value=None):
            self.kit("pages")
            row = self.tired("ad-001")
        self.assertIsNone(row["cost_up"])
        self.assertIn("no cost is compared", row["kit"])
        self.assertIn("can’t compare its cost", row["together"])
        self.assertNotIn("no clear rise", row["together"])
        self.assertNotIn("No clear change", row["kit"])

    def test_without_a_list_a_higher_cost_is_still_no_fatigue(self):
        self.ask()
        row = self.tired("ad-001")
        self.assertIsNone(row["listed"])
        self.assertIn("alone is no fatigue", row["together"])
        self.assertIsNone(self.tired("ad-003"))

    def test_a_list_of_one_set_says_nothing_about_the_other(self):
        self.meta.split = 1
        self.meta.say("adset", FATIGUED, WEST, [{"ad_id": fake.ad_id(1)}])
        self.ask()
        self.assertTrue(self.tired("ad-001")["listed"])
        self.assertIn("the ad set “West”", self.tired("ad-001")["meta"])
        self.assertIsNone(self.tired("ad-002")["listed"])

    def test_a_long_list_still_finds_its_last_ad(self):
        rows = [{"ad_id": str(10**14 + n)} for n in range(200)]
        self.meta.say("account", FATIGUED, ACCOUNT, [*rows, {"ad_id": fake.ad_id(4)}])
        self.ask()
        self.assertTrue(self.tired("ad-004")["listed"])
        self.assertEqual(self.view()["whole"]["signals"][0]["more"], 161)

    def test_a_summary_is_shown_and_not_judged(self):
        self.meta.say("ad", FATIGUE, fake.ad_id(4), [{"made_up_level": "ODD_WORD"}])
        self.ask()
        row = self.tired("ad-004")
        self.assertIsNone(row["listed"])
        self.assertIn("read them as they are", row["together"])
        (signal,) = self.view()["ads"]["ad-004"]["signals"]
        self.assertEqual(signal["lines"][0]["text"], "ODD_WORD")

    def test_likeness_has_two_readings_on_each_side(self):
        """Meta doesn't publish its words, so the kit never says which one it is."""
        self.meta.say("adset", LABEL, WEST, "ANY_WORD")
        self.ask()
        west = self.set_named("West")
        self.assertIs(west["kit"]["alike"], True)
        self.assertEqual(west["together"], list(signals_view.ALIKE))
        self.assertEqual(self.set_named("East")["together"], [])
        kit = dict(alike=False, said=[], groups=[])
        with patch.object(signals_view, "_kit", return_value=kit):
            self.kit("pages")
            self.assertEqual(
                self.set_named("West")["together"], list(signals_view.APART)
            )


class Hostile(Signals):
    BAD = "</script><img src=x onerror=alert(1)>\u202e\u0000 https://x.example/?access_token=1"

    def test_words_from_meta_are_only_words(self):
        self.meta.sets[WEST] = self.BAD + "W" * 500
        self.first_load()
        self.meta.say("adset", LABEL, WEST, self.BAD)
        self.meta.say("adset", SCORE, WEST, fake.TOKEN)
        secret = {"access_token": "abc", self.BAD: [self.BAD, fake.TOKEN]}
        self.meta.say("adset", DATA, WEST, [secret])
        self.ask()
        self.nothing_private_is_saved()
        for text in (self.page(), self.saved().read_text("utf8")):
            self.assertNotIn("\u202e", text)
            self.assertNotIn('"abc"', text)
        self.assertNotIn("<img", self.page())
        west = self.view()["sets"][0]
        self.assertLessEqual(len(west["name"]), 200)
        self.assertIn("(left out)", west["signals"][0]["text"])

    def test_a_long_number_of_meta_is_not_on_the_page(self):
        self.first_load()
        self.meta.say("adset", LABEL, WEST, "Set 55000000000001")
        self.meta.say("account", FATIGUED, ACCOUNT, [{"ad_id": "99887766554433"}])
        self.ask()
        for number in (WEST, EAST, "99887766554433", ACCOUNT, fake.ad_id(1)):
            self.assertNotIn(number, json.dumps(self.view()))
            self.assertNotIn(number, json.dumps(self.kit("ask-ads", "meta")))


class Words(TestCase):
    def test_every_state_has_words_and_none_promises_anything(self):
        used = {*meta_signals.GIVEN, "empty", "malformed", "too_large"}
        for kind in ("token", "access", "wait", "offline", "busy", "odd"):
            used.add(meta_signals._why(Refused(kind, "Words.")))
        unknown = Refused("odd")
        unknown.code = 100
        used.add(meta_signals._why(unknown))
        self.assertEqual(used, signals_view.STATES.keys())

    def test_the_reader_s_own_token_goes_whatever_it_looks_like(self):
        raw = [{"note": "before plain-7 after"}]
        self.assertEqual(
            meta_signals._value(DATA, raw, "plain-7"),
            ("given", [{"note": "before (left out) after"}]),
        )
        self.assertEqual(meta_signals._value(DATA, raw, "other"), ("given", raw))

    def test_the_error_number_is_all_that_stays_of_a_refusal(self):
        meta = made.SignalMeta()
        meta.refuse = {"place": (400, 100)}
        with patch("http.client.HTTPSConnection", side_effect=meta.connection):
            with self.assertRaises(Refused) as caught:
                Reader(fake.TOKEN).pages(
                    f"act_{ACCOUNT}/insights", fields="adset_id,adset_name"
                )
        self.assertEqual(caught.exception.code, 100)
        self.assertNotIn("Private", caught.exception.say + str(caught.exception))
