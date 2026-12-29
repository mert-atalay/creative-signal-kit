"""One right answer for a new ad. All fictional, on the made-up pottery studio."""

import copy
import json
import shutil
from pathlib import Path

import ads_folder as made
import pottery
from src.creative_signal import new_ads
from src.creative_signal.vision_audit import audit_unit

GIFT = "Give them an afternoon with clay."
VASE = "Tall vases need grog."
MADE = json.loads((pottery.EXAMPLE / "new-labels.json").read_text("utf8"))
OF_VASE, OF_GIFT = MADE["new-001"], MADE["new-002"]
# One picture and the same labels. Nobody compared what both ads promise.
LABELS = "Same picture, other words. The labels match"
FIRST_HOUR = (
    "Your first hour at the wheel.",
    "Centre the clay, open it, then pull up the wall. One step at a time.",
)


class Case(pottery.Studio):
    """The studio with its labels, ready for a new ad."""

    labelled = pottery.EXAMPLE / "labels.json"

    def setUp(self):
        super().setUp()
        self.prepare()
        self.load()
        self.label(self.labels())

    def prepare(self):
        """What changes in the folder before it comes in."""

    def labels(self):
        return self.labelled

    def file(self, name, of="new-ads"):
        return pottery.EXAMPLE / of / name

    def media(self, *names):
        return [self.ads / "media" / name for name in names]

    def new(self, *files, headline=GIFT, text="none"):
        files = files or [self.file("new-ads/gift.png", of=".")]
        words = ("--headline", headline, "--text", text, "--permission", "yes")
        self.asked = self.run_kit("check-ad", *files, *words)
        return self.asked

    def reply(self, labels, ident="new-001", code=None):
        """Labels for the ad as it was listed last, or for a code from before."""
        if code is None:
            code = self.asked["to_label"][0]["code"]
        cards = len(self.kept(ident)["parts"])
        parts = [dict(part=n + 1, tags={}) for n in range(cards)]
        path = self.home / "reply.json"
        path.write_text(
            json.dumps({ident: {**labels, "segments": parts, "code": code}})
        )
        return self.run_kit(
            "check-ad", ident, "--labels", path, "--assistant", "example"
        )

    def gift(self, ident="new-001", **changes):
        """The gift ad with its labels. `changes` gives other labels, None removes one."""
        self.new()
        return self.reply(self.of_gift(**changes), ident)

    def correct(self, headline):
        """Mug gets other words for the same version, through to-fix.csv."""
        head = ["Ad", "Version", "Headline"]
        made.table(self.ads / "to-fix.csv", head, [["ad-007", 1, headline]])
        self.load()

    def of_gift(self, **changes):
        labels = copy.deepcopy(OF_GIFT)
        for axis, value in changes.items():
            if value is None:
                labels["axes"].pop(axis, None)
            else:
                labels["axes"][axis]["value"] = value
        return labels

    def kept(self, ident="new-001"):
        path = self.workspace / f"ads/new/{ident}.json"
        return json.loads(path.read_text("utf8"))

    def fresh(self, ident="new-001"):
        """The new ad on the page."""
        return next(row for row in self.data()["fresh"] if row["id"] == ident)

    def listed(self):
        return {row["ad"]: row for row in self.run_kit("check-ad")["new_ads"]}


class Twins(Case):
    def test_two_equal_drafts_name_each_other_everywhere(self):
        self.gift()
        second = self.gift("new-002")
        self.assertEqual(second["twin"]["says"], "Almost the same as new-001")
        self.assertLess([*second].index("twin"), [*second].index("answer"))
        rows = self.listed()
        for ident, other in (("new-001", "new-002"), ("new-002", "new-001")):
            with self.subTest(ident):
                says = f"Almost the same as {other}"
                self.assertEqual(self.fresh(ident)["twin"]["says"], says)
                self.assertEqual(rows[ident]["twin"], says)

    def test_the_other_draft_is_named_before_what_could_not_be_checked(self):
        self.new()
        done = self.new()
        self.assertEqual(done["answer"], "One step left")
        self.assertEqual(done["twin"]["ads"], ["new-001"])

    def test_it_ends_when_one_is_removed_or_changed(self):
        self.gift()
        self.gift("new-002")
        self.run_kit("check-ad", "--remove", "new-001")
        self.assertIsNone(self.fresh("new-002")["twin"])
        self.gift("new-003")
        self.assertTrue(self.fresh("new-002")["twin"])
        vase = self.file("vase-new.png")
        words = ("--headline", VASE, "--text", "none")
        self.run_kit("check-ad", "new-003", vase, *words)
        self.assertIsNone(self.fresh("new-002")["twin"])
        self.assertIsNone(self.fresh("new-003")["twin"])

    def test_an_edited_draft_is_not_its_own_twin(self):
        self.gift()
        done = self.run_kit("check-ad", "new-001", "--headline", GIFT + " Wrapped.")
        self.assertIsNone(done["twin"])


class Replies(Case):
    def test_labels_for_the_old_picture_are_refused(self):
        self.gift()
        old = self.asked["to_label"][0]["code"]
        words = ("--headline", VASE, "--text", "none")
        self.asked = self.run_kit(
            "check-ad", "new-001", self.file("vase-new.png"), *words, "--permission", "yes"
        )
        with self.assertRaisesRegex(ValueError, "changed after"):
            self.reply(OF_GIFT, code=old)
        self.assertIsNone(self.kept()["vision"])
        self.assertEqual(self.reply(OF_VASE)["answer"], LABELS)

    def test_labels_without_a_code_say_where_it_is(self):
        self.new()
        with self.assertRaisesRegex(ValueError, "code.*listed"):
            self.reply(OF_GIFT, code="")

    def test_an_old_reply_is_refused_after_a_loaded_ad_was_corrected(self):
        self.correct("A mug loves porcelain.")
        self.run_kit("save-labels")  # It lists the ad again, with its new words.
        words = ("--labels", self.labels(), "--assistant", "example", "--replace")
        with self.assertRaisesRegex(ValueError, "ad-007: .*changed after"):
            self.run_kit("save-labels", *words)
        self.assertIsNone(self.record(pottery.MUG)["versions"][0]["vision"])


class Quotes(Case):
    def refused(self, note, source="headline"):
        self.new()
        labels = self.of_gift()
        labels["evidence"][0].update(note=note, source=source)
        with self.assertRaises(ValueError) as caught:
            self.reply(labels)
        self.assertIsNone(self.kept()["vision"])
        return str(caught.exception)

    def test_words_that_are_not_in_the_ad_are_refused(self):
        said = self.refused("“Free kiln for every buyer” names a present")
        self.assertIn("“Free kiln for every buyer” isn’t in the headline", said)
        for name in ("need", "intended_audience", "angle"):
            self.assertIn(name, said)

    def test_a_note_without_a_quote_is_refused(self):
        said = self.refused("This is an offer")
        self.assertIn("exact words", said)

    def test_what_only_looks_like_a_quote_is_refused(self):
        for note, source in (
            ("“no”", "headline"),
            ("“afternoon…Give”", "headline"),
            ("“no post text”", "primary"),
        ):
            with self.subTest(note):
                self.new()
                labels, ident = self.of_gift(), self.asked["ad"]
                labels["evidence"][0].update(note=note, source=source)
                with self.assertRaisesRegex(ValueError, "whole words") as caught:
                    self.reply(labels, ident)
                self.assertIsNone(self.kept(ident)["vision"])
                none = "There is no text above the ad" in str(caught.exception)
                self.assertEqual(none, source == "primary")

    def test_a_paid_reply_is_kept_and_its_false_quote_does_not_count(self):
        self.gift()
        brand = json.loads((self.workspace / "brand.json").read_text("utf8"))
        ad = new_ads.unit(self.kept(), brand)
        ad["vision"]["prompt_version"] = "evidence-v5"
        self.assertIn("need", audit_unit(ad, 0.8)["eligible_axes"])
        ad["vision"]["evidence"][0]["note"] = "“no”"
        before = copy.deepcopy(ad)
        found = audit_unit(ad, 0.8)
        self.assertEqual(found["axis_issues"]["need"], "needs_quote")
        self.assertNotIn("need", found["eligible_axes"])
        self.assertEqual(ad, before)
        # Nobody asked for the exact words in earlier replies, so these stay.
        ad["vision"]["prompt_version"] = "evidence-v4"
        self.assertIn("need", audit_unit(ad, 0.8)["eligible_axes"])

    def test_words_from_another_field_are_refused(self):
        said = self.refused("“Give them an afternoon” is a present", "primary")
        self.assertIn("isn’t in the text above the ad", said)

    def test_the_exact_words_can_come_in_any_marks_or_none(self):
        for note in (
            '"give them an afternoon" is for someone else',
            "«Give them» … a present",
            "'afternoon with clay' names the present",
            "Give them an afternoon with clay",
            "“Give them … with clay” names a present",
        ):
            with self.subTest(note):
                self.new()
                labels = self.of_gift()
                labels["evidence"][0]["note"] = note
                self.assertEqual(
                    self.reply(labels, self.asked["ad"])["ad"], self.asked["ad"]
                )

    def test_a_label_from_the_picture_needs_no_quote(self):
        self.new()
        labels = self.of_gift()
        for axis in ("need", "intended_audience", "angle"):
            labels["axes"][axis]["evidence_ids"] = ["look"]
        self.assertRegex(self.reply(labels)["answer"], "^No match in ")

    def test_the_instructions_ask_for_it(self):
        self.new()
        self.assertIn("exact words", self.asked["then"])
        self.assertIn("code", self.asked["then"])
        example = self.asked["write"]["name of the ad"]
        self.assertIn("code", example)
        self.assertIn("exact words", example["evidence"][0]["note"])


class Coverage(Case):
    """Shelf and Three pots have no labels in the example."""

    def labels(self):
        given = json.loads(self.labelled.read_text("utf8"))
        for name in ("ad-009", "ad-010"):
            del given[name]
        path = self.home / "labels.json"
        path.write_text(json.dumps(given), encoding="utf8")
        return path

    def test_ads_that_could_not_be_checked_are_named(self):
        done = self.gift()
        total = len(self.data()["ads"])
        gone = done["compared"]["not_checked"]
        self.assertEqual(
            done["answer"], f"No match in {total - len(gone)} of {total} ads"
        )
        self.assertIn("Bowl", gone)
        self.assertIn("Test tiles", gone)
        self.assertIn("couldn’t be checked: Bowl", done["because"])
        self.assertIn("save-labels", done["then"])
        self.assertEqual(self.fresh()["title"], done["answer"])

    def test_a_question_alone_is_not_enough_for_a_new_idea(self):
        """An unlabelled ad may answer the very same question."""
        done = self.gift(intended_audience=None, angle=None)
        self.assertRegex(done["answer"], "^No match in ")
        self.assertIn("Bowl", done["compared"]["not_checked"])

    def test_a_match_counts_also_if_many_are_unknown(self):
        self.new(self.file("vase-new.png"), headline=VASE)
        done = self.reply(OF_VASE)
        self.assertEqual(done["answer"], LABELS)
        self.assertEqual(done["closest"][0]["title"], "Vase")

    def test_unknown_never_looks_different(self):
        def bare(labels, name):
            for axis in ("intended_audience", "angle"):
                labels[name]["axes"].pop(axis)

        self.new(self.file("vase-new.png"), headline=VASE)
        self.reply(OF_VASE)
        path = self.home / "again.json"
        labels = json.loads(self.labelled.read_text("utf8"))
        bare(labels, "ad-008")
        path.write_text(json.dumps({"ad-008": labels["ad-008"]}))
        words = ("--labels", path, "--assistant", "example", "--replace")
        self.run_kit("save-labels", *words)
        facts = {name: state for name, _, state in self.fresh()["facts"]}
        self.assertEqual(facts["Question"], "same")
        self.assertEqual((facts["For"], facts["Reason"]), ("unknown", "unknown"))
        (close, *_) = self.run_kit("check-ad", "new-001", "--headline", VASE)["closest"]
        self.assertEqual(close["parts"]["Question"], "same")


class HalfKnown(Case):
    def labels(self):
        """Most of the ads only have a hook that somebody is sure of."""
        given = json.loads(self.labelled.read_text("utf8"))
        for n in range(3, 10):
            axes = given[f"ad-{n:03d}"]["axes"]
            given[f"ad-{n:03d}"]["axes"] = {"hook_tactic": axes["hook_tactic"]}
        path = self.home / "labels.json"
        path.write_text(json.dumps(given), encoding="utf8")
        return path

    def test_fewer_than_half_is_not_clear(self):
        done = self.gift()
        self.assertEqual(done["answer"], "Not clear yet")
        self.assertIn("save-labels", done["then"])


class Running(Case):
    def test_it_says_that_all_loaded_ads_were_compared_and_which_run(self):
        self.new(self.file("vase-new.png"), headline=VASE)
        done = self.reply(OF_VASE)
        self.assertEqual(done["compared"]["loaded"], len(self.data()["ads"]))
        self.assertGreater(done["compared"]["running"], 0)
        self.assertEqual(done["closest"][0]["running"], "Running")


class Paused(Case):
    def prepare(self):
        def pause(rows):
            for row in rows:
                row["Status"] = "Paused"

        self.edit("ads.csv", pause)

    def test_it_says_that_none_of_them_runs(self):
        done = self.gift()
        self.assertEqual(done["compared"]["running"], 0)
        self.assertIn("None of your loaded ads is running", " ".join(done["notes"]))
        self.assertIn(
            "None of your loaded ads is running", " ".join(self.fresh()["notes"])
        )


class NoStatus(Case):
    def prepare(self):
        def forget(rows):
            for row in rows:
                row["Status"] = ""

        self.edit("ads.csv", forget)

    def test_an_unknown_status_is_not_a_pause(self):
        self.new(self.file("vase-new.png"), headline=VASE)
        done = self.reply(OF_VASE)
        self.assertIsNone(done["compared"]["running"])
        said = " ".join(done["notes"])
        self.assertNotIn("None of your loaded ads", said)
        self.assertIn("don’t say which ads are running", said)
        self.assertEqual(done["closest"][0]["running"], "Not known")


class Cards(Case):
    def test_reused_cards_are_counted(self):
        gift = shutil.copy(self.file("gift.png"), self.home / "gift.png")
        self.new(Path(gift), *self.media("hour-2.png", "hour-3.png"))
        done = self.reply(OF_GIFT)
        self.assertNotEqual(done["answer"], "New idea")
        self.assertIn("2 of 3 cards are from “First hour”", done["because"])
        self.assertEqual(done["closest"][0]["title"], "First hour")
        self.assertEqual(done["closest"][0]["looks"], "2 of 3 cards")

    def test_one_card_from_a_carousel_is_not_almost_the_same_ad(self):
        cards = self.media("hour-1.png", "mug.png", "bowl.png")
        done = self.new(*cards, headline=FIRST_HOUR[0], text=FIRST_HOUR[1])
        self.assertNotEqual(done["answer"], "Almost the same ad")
        self.assertIn("1 of 3 cards is from “First hour”", done["because"])

    def test_all_cards_in_order_are_almost_the_same_ad(self):
        cards = self.media("hour-1.png", "hour-2.png", "hour-3.png")
        done = self.new(*cards, headline=FIRST_HOUR[0], text=FIRST_HOUR[1])
        self.assertEqual(done["answer"], "Almost the same ad")
        done = self.new(*reversed(cards), headline=FIRST_HOUR[0], text=FIRST_HOUR[1])
        self.assertEqual(done["answer"], "The same idea again")
        self.assertIn("in another order", done["because"])


class Films(Case):
    def again(self, *words):
        """The Wheel clip saved another time: other bytes, the same film."""
        path = self.home / "wheel-again.mp4"
        data = self.media("wheel.mp4")[0].read_bytes()
        path.write_bytes(data + pottery.SAVED_AGAIN)
        headline, text = words
        self.new(path, headline=headline, text=text)

    def test_the_same_words_with_another_file(self):
        self.again(
            "Watch a bowl take shape.",
            "Eight weeks of clay work start with one slow turn of the wheel.",
        )
        done = self.asked
        self.assertIn("The look wasn’t compared", done["because"])
        self.assertIn(
            "The words are nearly the same as in “Wheel video”", done["because"]
        )
        self.assertEqual(done["closest"][0]["looks"], "Not compared")

    def test_a_new_message_makes_no_claim_about_the_look(self):
        self.again(GIFT, "none")
        labels = self.of_gift()
        labels["evidence"][1].update(start_ms=0, end_ms=1000)
        labels["axes"]["asset_type"]["value"] = "product_demo"
        code = self.asked["to_label"][0]["code"]
        end = self.kept()["parts"][0]["duration_ms"]
        parts = [dict(part=1, start_ms=0, end_ms=end, tags={})]
        path = self.home / "reply.json"
        path.write_text(
            json.dumps({"new-001": {**labels, "segments": parts, "code": code}})
        )
        done = self.run_kit(
            "check-ad", "new-001", "--labels", path, "--assistant", "example"
        )
        self.assertRegex(done["answer"], "^(New message|No match in .*)")
        self.assertNotIn("New idea", done["answer"])
        self.assertIn("The look wasn’t compared", done["answer"] + done["because"])


class BestMatches(Case):
    def test_the_same_file_stands_first_and_the_message_match_stays(self):
        """The new door picture, with the words of the first class ad."""
        self.new(
            *self.media("door-new.png"),
            headline="Wear what you like.",
            text="Aprons are on the hook by the door. Clay washes out of most clothes.",
        )
        done = self.asked
        self.assertEqual(done["closest"][0]["title"], "Door")
        self.assertEqual(done["closest"][0]["looks"], "The same file")
        self.assertIn("Apron", [row["title"] for row in done["closest"]])

    def test_two_versions_of_one_ad_can_both_be_close(self):
        first = "Come in, hang up your coat and pick an apron. We’ll show you the rest."
        done = self.new(
            *self.media("door-new.png"),
            headline="Your first class starts here.",
            text=first,
        )
        ads = [row["ad"] for row in done["closest"]]
        self.assertEqual(ads[0], "ad-001-v2")
        self.assertIn("ad-001", ads)


class Today(Case):
    def publish(self):
        """The gift ad goes live and comes in with the next export."""
        shutil.copy(self.file("gift.png"), self.ads / "media/gift.png")

        def add(rows):
            last = {**rows[-1], "Ad ID": "99000000000013", "Ad name": "Gift"}
            last.update(
                {
                    "Headline": GIFT,
                    "Post text": "none",
                    "Files": "gift.png",
                    "Card headlines": "",
                }
            )
            return [*rows, last]

        self.edit("ads.csv", add)
        self.edit(
            "results.csv", lambda rows: [*rows, {**rows[-1], "Ad ID": "99000000000013"}]
        )
        self.load()

    def test_the_page_shows_the_answer_of_today_and_keeps_the_last_check(self):
        self.gift()
        before = self.kept()["result"]
        self.publish()
        row = self.fresh()
        self.assertEqual(row["title"], "Almost the same ad")
        self.assertEqual(row["last"]["on"], before["on"])
        self.assertNotEqual(row["last"]["title"], row["title"])
        self.assertEqual(self.listed()["new-001"]["answer"], "Almost the same ad")
        self.assertEqual(self.kept()["result"], before)  # Looking changes nothing.
        done = self.run_kit("check-ad", "new-001")
        self.assertEqual(done["answer"], "Almost the same ad")
        self.assertIsNone(self.fresh()["last"])

    def test_a_check_from_an_earlier_version_of_the_kit_still_opens(self):
        self.gift()
        new = self.kept()
        new["result"] = dict(
            key="new",
            on="2026-11-03",
            ads=12,
            clear=11,
            closest=[],
            perhaps=None,
            more=0,
            used=["need"],
            open_=[],
            video=False,
        )
        new["vision"]["prompt_version"] = "assistant-v1"
        new["vision"]["evidence"][0]["note"] = "This is an offer"
        path = self.workspace / "ads/new/new-001.json"
        path.write_text(json.dumps(new))
        self.assertEqual(self.listed()["new-001"]["answer"].split()[0], "No")


class YourYes(Case):
    HOOK = "hook_tactic=result_first"

    def hook(self):
        rows = next(ad for ad in self.data()["ads"] if ad["ad"] == "ad-007")["labels"]
        return next(row for row in rows if row["key"] == "hook_tactic")

    def test_a_yes_ends_when_the_words_are_corrected(self):
        self.run_kit("save-labels", "--agree", self.HOOK)
        version = self.record(pottery.MUG)["versions"][0]
        self.assertEqual(version["agreed"], {"hook_tactic": "result_first"})
        self.correct("A mug loves porcelain.")
        version = self.record(pottery.MUG)["versions"][0]
        self.assertFalse(version.get("agreed"))
        self.assertFalse(version.get("settled"))

    def test_a_yes_stays_with_new_results(self):
        self.run_kit("save-labels", "--agree", self.HOOK)
        self.results(lambda row: row.update({"Impressions": "9999"}))
        self.load("2026-11-03")
        version = self.record(pottery.MUG)["versions"][0]
        self.assertEqual(version["agreed"], {"hook_tactic": "result_first"})

    def test_the_page_keeps_your_yes_apart_from_a_new_reason(self):
        self.run_kit("save-labels", "--agree", self.HOOK)
        self.assertTrue(self.hook()["agreed"])
        text = (pottery.ROOT / "src/creative_signal/ads.js").read_text("utf8")
        self.assertIn("The labeller’s reason, not yours: ", text)


class Kept(Case):
    def test_pictures_are_compared_once(self):
        """The page is built often. It mustn't open every picture each time."""
        self.gift()
        seen = []
        real, new_ads.opened = (
            new_ads.opened,
            lambda path: seen.append(path) or real(path),
        )
        self.addCleanup(setattr, new_ads, "opened", real)
        self.listed()
        self.assertEqual(seen, [])


del Case
