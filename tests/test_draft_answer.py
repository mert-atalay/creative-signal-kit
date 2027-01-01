"""Is a new ad really different? Acceptance tests from the docs. All fictional.

Only a reading of two ads decides, or the same picture file with the same words. No
answer may say more than somebody read.
"""

import hashlib
import json
import sqlite3
import unittest
from itertools import product

import ads_folder
import draft_case as made
import pottery
import test_new_ad_answer as answers
from draft_case import BOWL, GIFT, MUG, MUG_WORDS, VASE
from src.creative_signal.pair_review import opening_history

CLASSES = {
    ("similar", "similar"): ("close_variation", "Close variation"),
    ("similar", "different"): ("message_variation", "Message variation"),
    ("different", "similar"): ("visual_refresh", "Visual refresh"),
    ("different", "different"): ("distinct_concept", "Distinct concept"),
}
OPEN = (None, "Insufficient evidence")
NEW = "new-001"


class Classes(made.Draft):
    def test_two_openings_give_the_four_classes_and_a_gap_stays_open(self):
        for look, promise in product(("similar", "different", "unclear"), repeat=2):
            with self.subTest(look=look, promise=promise):
                self.first(NEW, MUG, look, promise)
                found = self.answered(NEW)
                wanted = CLASSES.get((look, promise), OPEN)
                self.assertEqual((found["kind"], found["title"]), wanted)

    def test_a_promise_that_people_see_at_once_need_not_be_shown_again(self):
        self.first(NEW, MUG, "similar", "different")
        found = self.answered(NEW)
        self.assertEqual(found["kind"], "message_variation")
        self.assertNotIn("Show the new promise", found["change"])
        self.assertIn("new look", found["change"])

    def test_whole_ads_with_the_same_promise_are_a_repeat_or_a_new_look(self):
        for template, wanted in (
            ("same", "close_variation"),
            ("different", "visual_refresh"),
            ("unclear", None),
        ):
            with self.subTest(template):
                self.whole(NEW, MUG, "same", template)
                self.assertEqual(self.answered(NEW)["kind"], wanted)

    def test_whole_ads_alone_never_say_what_people_notice_first(self):
        for promise, template in product(
            ("different", "unclear"), ("same", "different", "unclear")
        ):
            with self.subTest(promise=promise, template=template):
                saved = self.whole(NEW, MUG, promise, template)["diversity"]
                found = self.answered(NEW)
                self.assertEqual((found["kind"], found["title"]), OPEN)
                self.assertEqual(saved["visual_diversity"], "unclear")
                self.assertEqual(
                    saved["semantic_diversity"]["opening_promise"], "unclear"
                )
        self.assertIsNone(saved["overall_diversity"])

    def test_the_openings_decide_when_both_were_read(self):
        for ad, whole in ((MUG, ("same", "same")), (VASE, ("different", "different"))):
            self.whole(NEW, ad, *whole)
            for first, wanted in CLASSES.items():
                with self.subTest(whole=whole, first=first):
                    self.first(NEW, ad, *first)
                    (row,) = [
                        r
                        for r in opening_history(self.workspace)
                        if ad in (r["left"], r["right"])
                    ]
                    self.assertEqual(row["reading"]["title"], wanted[1])
                    self.assertEqual(row["full"]["promise"], whole[0])

    def test_a_whole_ad_never_overrules_half_an_opening(self):
        """A reader saw the look and left the promise open, or the other way round."""
        for first, whole, wrong in (
            (("similar", "unclear"), ("same", "different"), "visual_refresh"),
            (("different", "unclear"), ("same", "same"), "close_variation"),
            (("unclear", "different"), ("same", "same"), "close_variation"),
        ):
            with self.subTest(first=first, whole=whole):
                self.first(NEW, MUG, *first)
                self.whole(NEW, MUG, *whole)
                self.assertNotEqual(self.answered(NEW)["kind"], wrong)

    def test_two_readers_who_disagree_leave_it_open_also_with_a_whole_reading(self):
        self.first(NEW, MUG, "different", "similar", "similar", "different")
        self.assertIsNone(self.answered(NEW)["kind"])
        self.whole(NEW, MUG, "same", "same")
        found = self.answered(NEW)
        self.assertNotIn("weren’t read", found["basis"])
        self.assertIsNone(found["kind"])

    def test_a_longer_post_text_under_the_same_opening_is_no_new_concept(self):
        text = "A whole new reason to come, told in many more words than before. " * 4
        new = self.add(self.loaded("mug.png"), MUG_WORDS[0], text)
        self.assertIsNone(self.answered(new)["kind"])
        self.whole(new, MUG, "different", "same")
        self.assertIsNone(self.answered(new)["kind"])
        self.first(new, MUG, "similar", "similar")
        found = self.answered(new)
        self.assertEqual(found["kind"], "close_variation")
        self.assertIn("same opening", found["basis"])

    def test_the_ad_with_the_same_promise_comes_before_one_that_only_starts_alike(self):
        """A real assistant was told to keep a new promise that the closest ad has too."""
        for ad, whole in ((MUG, "different"), (VASE, "same")):
            self.whole(NEW, ad, whole, "same")
            self.first(NEW, ad, "similar", "similar")
        found = self.answered(NEW)
        self.assertEqual(found["kind"], "close_variation")
        self.assertEqual([row["ad"] for row in found["like"]], [VASE, MUG])
        self.assertNotIn("Keep the new promise", found["keep"])
        self.whole(NEW, VASE, "different", "same")
        self.assertIn("Keep the new promise", self.answered(NEW)["keep"])

    def test_new_words_on_the_same_picture_come_to_an_end(self):
        """People see the same thing first, so no reader has to find a way out of it."""
        new = self.add(self.loaded("mug.png"), GIFT)
        self.whole(new, MUG, "different", "same")
        form = self.run_kit("compare-ads", new, MUG, "--opening-only")
        self.assertIn("the very same picture", form["same_opening"])
        with self.assertRaisesRegex(ValueError, "the very same picture"):
            self.first(new, MUG, "similar", "different")
        self.first(new, MUG, "similar", "similar")
        found = self.answered(new)
        self.assertEqual(found["kind"], "close_variation")
        self.assertIn("promise different things", found["basis"])
        self.assertIn("Show the new promise in the picture", found["change"])
        self.assertNotIn("same_opening", self.run_kit("compare-ads", NEW, MUG, "--opening-only"))

    def test_a_reading_next_to_an_earlier_version_counts(self):
        """“Door” was edited. The new ad has its first picture, so the kit asks for that."""
        new = self.add(self.loaded("door.png"), GIFT)
        self.assertEqual(self.check(new)["found_by"]["same_file"], ["ad-001"])
        self.first(new, "ad-001", "similar", "similar")
        found = self.answered(new)
        self.assertEqual(found["kind"], "close_variation")
        self.assertNotIn("Read it next to ad-001", found["test"])
        # A brief still starts from ads as they run now.
        from src.creative_signal.pair_review import opening_history

        self.first("ad-001", MUG, "different", "different")
        rows = opening_history(self.workspace, market="Harbour")
        self.assertNotIn("ad-001", {row[side] for row in rows for side in ("left", "right")})

    def test_the_order_of_the_two_ads_changes_nothing(self):
        for first, wanted in CLASSES.items():
            with self.subTest(first):
                self.first(NEW, MUG, *first)
                one = self.answered(NEW)
                self.first(MUG, NEW, *first)
                other = self.answered(NEW)
                self.assertEqual(other["title"], wanted[1])
                for key in ("kind", "like", "change", "keep", "test", "read"):
                    self.assertEqual(one[key], other[key])
        for n, whole in enumerate((("same", "same"), ("same", "different"))):
            with self.subTest(whole):
                found = []
                for two in ((NEW, VASE), (VASE, NEW)):
                    self.whole(*two, *whole)
                    row = next(r for r in self.answered(NEW)["like"] if r["ad"] == VASE)
                    found.append(row["says"])
                self.assertEqual(found, [("Close variation", "Visual refresh")[n]] * 2)

    def test_openings_read_with_sound_settle_the_pair_too(self):
        """Whole ads have no sound setting. The openings of a video can have one."""
        film = "ad-004"
        self.whole(NEW, film, "different", "different")
        self.first(NEW, film, "different", "different", sound=("--sound", "on"))
        found = self.answered(NEW)
        self.assertNotIn("read the openings", found["basis"])
        self.assertEqual(found["kind"], "distinct_concept")


class Closest(made.Draft):
    def test_no_distinct_concept_while_a_pair_that_was_read_is_open(self):
        self.first(NEW, MUG, "different", "different")
        self.assertEqual(self.answered(NEW)["kind"], "distinct_concept")
        self.whole(NEW, VASE, "different", "same")
        found = self.answered(NEW)
        self.assertEqual((found["kind"], found["title"]), OPEN)
        self.first(NEW, VASE, "different", "different")
        self.assertEqual(self.answered(NEW)["kind"], "distinct_concept")

    def test_the_closest_ad_gives_the_answer(self):
        self.first(NEW, MUG, "different", "different")
        for ad, first in ((VASE, ("different", "similar")), (BOWL, ("similar",) * 2)):
            self.first(NEW, ad, *first)
            self.assertEqual(self.answered(NEW)["title"], CLASSES[first][1])
        self.first(NEW, "ad-002", "different", "different")
        self.whole(NEW, "ad-005", "different", "different")
        found = self.answered(NEW)
        self.assertEqual(found["kind"], "close_variation")
        self.assertEqual([row["title"] for row in found["like"]], ["Bowl", "Vase"])

    def test_another_new_ad_counts_like_one_that_ran(self):
        other = self.add(answers.pottery.EXAMPLE / "new-ads/vase-new.png", "Tall vases")
        self.first(NEW, other, "similar", "similar")
        for mine, theirs in ((NEW, other), (other, NEW)):
            with self.subTest(mine):
                found = self.answered(mine)
                self.assertEqual(found["kind"], "close_variation")
                self.assertEqual(
                    [(r["ad"], r["draft"]) for r in found["like"]], [(theirs, True)]
                )
                self.assertTrue(found["read"].startswith("0 of"))


class WithoutAReader(made.Draft):
    def test_the_same_file_with_the_same_words_needs_no_reader(self):
        new = self.add(self.loaded("mug.png"), *MUG_WORDS)
        found = self.answered(new)
        self.assertEqual(found["kind"], "close_variation")
        self.assertEqual(found["like"][0]["ad"], MUG)

    def test_it_does_not_say_that_somebody_read_it(self):
        found = self.answered(self.add(self.loaded("mug.png"), *MUG_WORDS))
        self.assertTrue(found["read"].startswith("0 of"), found["read"])

    def test_labels_do_not_take_that_answer_away(self):
        new = self.add(self.loaded("mug.png"), *MUG_WORDS)
        listed = self.check(new, "--to-label")["to_label"][0]
        labels = json.loads(json.dumps(answers.OF_GIFT))
        labels["evidence"][0]["note"] = "“A mug wants stoneware” names the mug"
        labels.update(segments=[dict(part=1, tags={})], code=listed["code"])
        path = self._save("labels.json", {new: labels})
        self.check(new, "--labels", path, "--assistant", "example")
        self.assertEqual(self.answered(new)["kind"], "close_variation")

    def test_two_new_ads_with_one_file_and_the_same_words_are_close(self):
        other = self.add(pottery.EXAMPLE / "new-ads/gift.png")
        for ident in (NEW, other):
            with self.subTest(ident):
                self.assertEqual(self.answered(ident)["kind"], "close_variation")

    def test_a_changed_offer_needs_a_reader(self):
        long = "Come by on Friday, learn to throw a mug and take two of them home for {}."
        for n, (one, two) in enumerate((("$20", "20%"), ("$20", "$200"))):
            with self.subTest(two):
                file = self.plain(f"plate-{n}.png", ("#8FA98F", "#763F2D")[n])
                first = self.add(file, "Mug night", long.format(one))
                second = self.add(file, "Mug night", long.format(two))
                self.assertIsNone(self.answered(second)["kind"])
                self.assertIsNone(self.answered(first)["kind"])

    def test_a_changed_word_next_to_an_ad_that_ran_needs_a_reader(self):
        text = MUG_WORDS[1].replace("holds", "loses")
        found = self.answered(self.add(self.loaded("mug.png"), MUG_WORDS[0], text))
        self.assertIsNone(found["kind"])

    def test_an_unread_ad_with_the_same_message_holds_a_new_idea_back(self):
        """A reviewer got “Distinct concept” next to “The same idea again”."""
        new = self.add(pottery.EXAMPLE / "new-ads/vase-new.png", answers.VASE)
        code = self.check(new, "--to-label")["to_label"][0]["code"]
        given = answers.OF_VASE | dict(segments=[dict(part=1, tags={})], code=code)
        path = self._save("labels.json", {new: given})
        self.check(new, "--labels", path, "--assistant", "example")
        self.first(new, MUG, "different", "different")
        found = self.different(new)
        self.assertEqual((found["kind"], found["title"]), OPEN)
        same = self.check(new)["found_by"]["same_labels"]
        self.assertIn(VASE, same)
        for name in same[:3]:
            self.assertIsNone(self.different(new)["kind"])
            self.first(new, name, "different", "different")
        for name in self.check(new)["found_by"]["same_words"]:
            self.first(new, name, "different", "different")
        self.assertEqual(self.different(new)["kind"], "distinct_concept")
        self.assertIn("go by different", self.check(new)["answer_is"])

    def test_the_answer_waits_for_the_labels_and_says_so(self):
        new = self.add(pottery.EXAMPLE / "new-ads/vase-new.png", answers.VASE)
        waiting = self.check(new)
        self.assertIsNone(waiting["different"])
        self.assertIn("after the labels", waiting["different_waits"])
        self.assertNotIn("answer_is", waiting)

    def test_labels_words_or_a_picture_alone_give_no_class(self):
        """Each finds an ad to read. None of them says if the promise is the same."""
        words = self.add(pottery.EXAMPLE / "new-ads/gift.png", *MUG_WORDS)
        picture = self.add(self.loaded("mug.png"), GIFT)
        near = self.near_mug()
        again = self.add(near, *MUG_WORDS)
        self.run_kit("check-ad", "--remove", NEW)
        labels = self.add(pottery.EXAMPLE / "new-ads/vase-new.png", answers.VASE)
        code = self.check(labels, "--to-label")["to_label"][0]["code"]
        given = answers.OF_VASE | dict(segments=[dict(part=1, tags={})], code=code)
        path = self._save("labels.json", {labels: given})
        self.check(labels, "--labels", path, "--assistant", "example")
        leads = self.check(labels)["found_by"]
        self.assertIn(VASE, leads["same_labels"])
        for name, ident in dict(
            words=words, picture=picture, near=again, labels=labels
        ).items():
            with self.subTest(name):
                found = self.answered(ident)
                self.assertEqual((found["kind"], found["title"]), OPEN)
                self.assertEqual(found["like"], [])

    def near_mug(self, sign="#F6ECD8"):
        """The mug with a small sign on it. It can be another price."""
        from PIL import Image, ImageDraw

        with Image.open(self.loaded("mug.png")) as image:
            image = image.convert("RGB")
        ImageDraw.Draw(image).rectangle((20, 20, 60, 36), fill=sign)
        path = self.home / f"near-{sign[1:]}.png"
        image.save(path)
        return path

    def test_nearly_the_same_picture_gives_no_class_among_new_ads_either(self):
        one = self.add(self.near_mug(), "Two new mugs", "Come and see both of them.")
        two = self.add(
            self.near_mug("#183E38"), "Two new mugs", "Come and see both of them."
        )
        self.assertIsNone(self.answered(one)["kind"])
        rows = self.page_data()["fresh_pairs"]["rows"]
        said = [row["says"] for row in rows if row["ads"] == [one, two]]
        self.assertNotIn("Close variation", said)


class Says(made.Draft):
    def test_an_unread_ad_says_so_and_names_the_next_step(self):
        found = self.different()
        self.assertEqual((found["kind"], found["title"]), OPEN)
        self.assertEqual(found["like"], [])
        self.assertTrue(found["read"].startswith("0 of your 12 ads"))
        self.assertIn("Look at all your pictures", found["test"])
        self.assertEqual((found["change"], found["keep"]), ("", ""))

    def test_each_class_answers_what_to_change_keep_and_test(self):
        keep = dict(message_variation="look", visual_refresh="promise")
        tested = {}
        for first, (kind, _) in CLASSES.items():
            with self.subTest(kind):
                self.first(NEW, MUG, *first)
                found = self.answered(NEW)
                for key in ("says", "basis", "change", "keep", "test"):
                    self.assertTrue(found[key].strip(), key)
                self.assertIn(keep.get(kind, ""), found["keep"])
                self.assertEqual(bool(found["like"]), kind != "distinct_concept")
                self.assertTrue(found["read"].startswith("1 of your 12 ads here was"))
                tested[kind] = found["test"]
        self.assertIn("“Mug”", tested["message_variation"])
        self.assertIn("“Mug”", tested["visual_refresh"])
        self.assertEqual(len({*tested.values()}), 4)

    def test_the_reason_of_the_reader_is_the_first_reason(self):
        self.whole(NEW, MUG, "same", "different", why="Both offer an afternoon.")
        self.assertIn("Both offer an afternoon.", self.answered(NEW)["why"][0])

    def test_after_the_whole_ads_the_next_step_is_their_openings(self):
        """It was read, so the page must not ask for the same reading again."""
        new = self.add(self.loaded("mug.png"), GIFT)
        self.assertIn(f"next to {MUG}", self.answered(new)["test"])
        self.whole(new, MUG, "different", "same")
        self.assertIn("opening", self.answered(new)["test"].lower())

    def test_it_names_the_next_ad_to_read_and_stops_when_that_is_done(self):
        new = self.add(self.loaded("mug.png"), GIFT)
        self.assertIn(f"next to {MUG}", self.answered(new)["test"])
        self.first(new, MUG, "similar", "similar")
        found = self.answered(new)
        self.assertEqual(found["kind"], "close_variation")
        self.assertNotIn(f"next to {MUG}", found["todo"])

    def test_all_new_ads_are_counted_as_ideas_only_when_every_pair_was_read(self):
        vase = self.add(pottery.EXAMPLE / "new-ads/vase-new.png", "Tall vases")
        mug = self.add(self.loaded("mug.png"), "Your own mug")
        self.first(NEW, vase, "similar", "similar")
        self.first(NEW, mug, "different", "different")
        both = self.page_data()["fresh_pairs"]
        self.assertEqual((both["ads"], both["pairs"], both["read"]), (3, 3, 2))
        self.whole(vase, mug, "different", "different")
        self.assertEqual(self.page_data()["fresh_pairs"]["read"], 2)
        self.first(vase, mug, "different", "different")
        both = self.page_data()["fresh_pairs"]
        self.assertEqual((both["read"], both["groups"]), (3, 2))


class NoResults(made.Draft):
    """What the ads cost has no place in a class, and no reader gets to see it."""

    HIDDEN = ("spend", "results", "impressions", "clicks", "cost", "status", "label")

    def test_a_reader_of_a_pair_gets_no_result_label_or_earlier_answer(self):
        self.whole(NEW, MUG, "same", "different", why="Both offer an afternoon.")
        self.first(NEW, VASE, "similar", "different")
        number = self.data_numbers()
        for other, more in product((MUG, VASE), ((), ("--opening-only",))):
            with self.subTest(other=other, more=more):
                form = self.run_kit("compare-ads", NEW, other, *more)
                self.assertFalse(form["saved"])
                keys = self.keys(form)
                for hidden in self.HIDDEN:
                    self.assertFalse([k for k in keys if hidden in k.lower()], hidden)
                self.assertFalse(keys & {"title", "name", "campaign", "diversity"})
                said = json.dumps(form, ensure_ascii=False)
                for hidden in (*number, "Both offer", "material_choices", "Choose your"):
                    self.assertNotIn(hidden, said)
                if more:
                    self.assertNotIn(MUG_WORDS[0], said)
                    self.assertNotIn(GIFT, said)

    def data_numbers(self):
        """What these ads spent, as My ads has it."""
        from src.creative_signal import new_ads

        desk = new_ads._Desk(self.workspace)
        found = [str(desk.versions[ad][1]["sums"]["spend"]) for ad in (MUG, VASE)]
        self.assertTrue(all(float(n) > 1 for n in found))
        return found

    def keys(self, value):
        if isinstance(value, dict):
            return {*value}.union(*map(self.keys, value.values()))
        if isinstance(value, list):
            return set().union(*map(self.keys, value))
        return set()

    def test_other_results_never_change_the_class(self):
        self.first(NEW, MUG, "similar", "different")
        self.first(NEW, VASE, "different", "similar")
        before = self.different()
        costs = [pottery.SPEND, pottery.BOOKINGS]
        for spend, booked in (("900.00", "0"), ("1.00", "60")):
            with self.subTest(spend):
                both = lambda row: row.update(dict(zip(costs, (spend, booked))))
                self.edit(
                    "results.csv",
                    lambda rows: [
                        both(row) for row in rows if pottery.of(row, pottery.MUG)
                    ]
                    and rows,
                )
                self.reload(change=lambda rows: rows)
                found = self.different()
                for key in ("kind", "says", "basis", "like", "change", "test", "read"):
                    self.assertEqual(found[key], before[key])

    def test_how_an_ad_did_is_not_named_before_somebody_read_it(self):
        new = self.add(self.loaded("mug.png"), GIFT)
        said = json.dumps(self.answered(new), ensure_ascii=False)
        for word in ("works well", "costs more", "cost"):
            self.assertNotIn(word, said)


class Saving(made.Draft):
    def files(self):
        return {
            str(path.relative_to(self.workspace)): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in self.workspace.rglob("*")
            if path.is_file()
        }

    def test_nothing_is_written_without_remember(self):
        before = self.files()
        one = self.whole(NEW, MUG, "same", "same", remember=False)
        two = self.first(NEW, MUG, "similar", "similar", remember=False)
        both = ("--review", self.reply, "--openings", self.opened)
        three = self.run_kit("compare-ads", NEW, MUG, *both)
        self.assertEqual([x["saved"] for x in (one, two, three)], [False] * 3)
        self.assertEqual(self.files(), before)
        self.assertIsNone(self.answered(NEW)["kind"])

    def test_both_halves_stay_together_in_either_order(self):
        whole = lambda ad: self.whole(NEW, ad, "different", "same", why="Two reasons.")
        first = lambda ad: self.first(NEW, ad, "similar", "similar")
        for ad, steps in ((MUG, (whole, first)), (VASE, (first, whole))):
            with self.subTest(steps[0] is whole):
                for step in steps:
                    self.assertTrue(step(ad)["saved"])
                (row,) = [
                    r
                    for r in opening_history(self.workspace, include_evidence=True)
                    if ad in (r["left"], r["right"])
                ]
                self.assertEqual(row["reading"]["kind"], "close_variation")
                self.assertEqual(row["full"]["promise"], "different")
                self.assertEqual(row["full"]["why"], "Two reasons.")
                self.assertEqual(
                    row["diversity"]["semantic_diversity"]["full_message"], "different"
                )

    def test_the_other_order_cannot_lose_the_first_half(self):
        self.whole(NEW, MUG, "different", "different")
        with self.assertRaisesRegex(ValueError, "new-001 next to ad-007"):
            self.first(MUG, NEW, "different", "different")
        self.assertEqual(len(self.rows_saved()), 1)
        self.first(NEW, MUG, "different", "different")
        self.assertEqual(self.answered(NEW)["kind"], "distinct_concept")

    def test_the_same_reading_twice_adds_nothing(self):
        self.whole(NEW, MUG, "same", "different")
        self.first(NEW, MUG, "different", "similar")
        before = self.rows_saved()
        self.whole(NEW, MUG, "same", "different")
        self.first(NEW, MUG, "different", "similar")
        self.assertEqual(self.rows_saved(), before)

    def test_a_new_reading_counts_and_the_old_one_is_kept(self):
        self.first(NEW, MUG, "similar", "similar")
        old = self.rows_saved()
        self.first(NEW, MUG, "different", "similar")
        self.assertEqual(self.rows_saved()[: len(old)], old)
        self.assertEqual(self.answered(NEW)["kind"], "visual_refresh")

    def close(self):
        self.whole(NEW, MUG, "same", "same")
        self.first(NEW, MUG, "similar", "similar")
        self.assertEqual(self.answered(NEW)["kind"], "close_variation")

    def gone(self):
        self.assertIsNone(self.answered(NEW)["kind"])
        self.assertEqual(self.answered(NEW)["like"], [])
        self.assertEqual(opening_history(self.workspace), [])

    def test_a_change_to_the_new_ad_ends_it(self):
        self.close()
        for words in (("--headline", "Another present."), ("--button", "Book")):
            with self.subTest(words[0]):
                self.check(NEW, *words)
                self.gone()
                self.check(NEW, "--headline", GIFT, "--button", "none")

    def test_another_picture_in_the_new_ad_ends_it(self):
        self.close()
        file = pottery.EXAMPLE / "new-ads/vase-new.png"
        self.check(NEW, file, "--permission", "yes")
        self.gone()

    def test_a_no_ends_it_and_a_yes_brings_it_back(self):
        self.close()
        self.check(NEW, "--permission", "no")
        self.gone()
        self.check(NEW, "--permission", "yes")
        self.assertEqual(self.answered(NEW)["kind"], "close_variation")

    def test_a_change_to_the_ad_that_ran_ends_it(self):
        for change in (
            dict(Headline="A mug loves porcelain."),
            dict(Permission="no"),
        ):
            with self.subTest(change):
                self.close()
                self.one_ad(pottery.MUG, **change)
                self.gone()
                self.tearDown()
                self.doCleanups()
                self.setUp()

    def test_a_correction_of_the_ad_that_ran_ends_it(self):
        self.close()
        rows = [["ad-007", 1, "A mug loves porcelain."]]
        ads_folder.table(self.ads / "to-fix.csv", ["Ad", "Version", "Headline"], rows)
        self.reload(change=lambda rows: rows)
        self.gone()

    def test_a_missing_or_replaced_file_ends_it(self):
        self.close()
        part = self.record(pottery.MUG)["versions"][0]["parts"][0]
        path = self.workspace / "ads/media" / part["file"]
        data = path.read_bytes()
        path.write_bytes(data + b"more")
        self.gone()
        path.unlink()
        self.gone()
        path.write_bytes(data)
        self.assertEqual(self.answered(NEW)["kind"], "close_variation")

    def test_what_1_7_0_saved_opens_unchanged(self):
        """Its own file, with a draft, two openings with a whole reading, and a gap."""
        old = json.loads((pottery.ROOT / "tests/cases/openings_170.json").read_text("utf8"))
        path = self.workspace / "ads/openings.sqlite"
        con = sqlite3.connect(path)
        con.executescript("\n".join(old["sql"]))
        con.close()
        draft = self.workspace / f"ads/new/{NEW}.json"
        draft.write_text(json.dumps(old["draft"]), encoding="utf8")
        before, rows = path.read_bytes(), self.rows_saved()
        found = {
            (r["left"], r["right"]): r for r in opening_history(self.workspace)
        }
        kinds = {two: row["reading"]["kind"] for two, row in found.items()}
        self.assertEqual(
            kinds,
            {
                (NEW, MUG): "distinct_concept",
                (VASE, NEW): None,
                (MUG, VASE): "close_variation",
            },
        )
        self.assertEqual(found[NEW, MUG]["full"]["promise"], "different")
        # One pair is open, so the new ad isn't called a distinct concept yet.
        self.assertIsNone(self.different()["kind"])
        self.assertEqual(path.read_bytes(), before)
        self.first(VASE, NEW, "different", "different")
        self.assertEqual(self.rows_saved()[: len(rows)], rows)
        self.assertEqual(self.answered(NEW)["kind"], "distinct_concept")

    def test_variety_and_the_new_ad_say_the_same_about_a_pair(self):
        self.whole(NEW, MUG, "same", "different")
        self.first(NEW, VASE, "similar", "different")
        self.whole(NEW, BOWL, "different", "same")
        data = self.page_data()
        variety = {
            (r["left"], r["right"]): r["reading"] for r in data["opening_comparisons"]
        }
        (card,) = data["fresh"]
        mine = {
            (r["left"], r["right"]): r["reading"] for r in card["opening_comparisons"]
        }
        self.assertEqual(variety, mine)
        self.assertEqual(
            {row["ad"]: row["says"] for row in card["different"]["like"]},
            {two[1]: r["title"] for two, r in variety.items() if r["kind"]},
        )
        self.assertEqual(variety[NEW, MUG]["kind"], "visual_refresh")
        self.assertIsNone(variety[NEW, BOWL]["kind"])
        self.assertEqual(card["different"]["kind"], self.different()["kind"])


class Places(made.Draft):
    def setUp(self):
        super().setUp()
        path = self.workspace / "brand.json"
        brand = json.loads(path.read_text("utf8"))
        brand["locations"]["hillside"] = brand["locations"]["harbour"]
        path.write_text(json.dumps(brand), encoding="utf8")
        self.reload(
            change=lambda rows: [
                row | dict(Market="hillside" if pottery.of(row, 8) else "harbour")
                for row in rows
            ]
        )

    def test_a_reading_next_to_an_ad_of_another_place_does_not_count(self):
        self.check(NEW, "--market", "harbour")
        self.first(NEW, MUG, "different", "similar")
        self.first(NEW, VASE, "similar", "similar")
        found = self.answered(NEW)
        self.assertEqual([row["ad"] for row in found["like"]], [MUG])
        self.assertEqual(found["kind"], "visual_refresh")
        self.check(NEW, "--market", "hillside")
        self.assertNotIn(MUG, [row["ad"] for row in self.answered(NEW)["like"]])

    def test_a_saved_reading_counts_or_the_kit_says_what_is_missing(self):
        """Nobody has said where the new ad runs. Then the answer covers all places."""
        try:
            saved = self.first(NEW, MUG, "different", "similar")["saved"]
        except ValueError as error:
            self.assertRegex(str(error), "place|market|runs")
            return
        self.assertTrue(saved)
        self.assertEqual(self.answered(NEW)["kind"], "visual_refresh")


class Decisions(made.Draft):
    def test_each_new_answer_is_kept_with_its_day_reason_and_test(self):
        self.assertFalse(self.kept().get("decisions"))
        self.whole(NEW, MUG, "same", "different", why="Both offer an afternoon.")
        self.first(NEW, VASE, "similar", "similar")
        rows = self.kept()["decisions"]
        self.assertEqual(
            [row["kind"] for row in rows], ["visual_refresh", "close_variation"]
        )
        for row in rows:
            self.assertRegex(row["on"], r"^\d{4}-\d\d-\d\d$")
            self.assertTrue(row["basis"] and row["test"])
        self.assertIn("Both offer an afternoon.", " ".join(rows[0]["why"]))
        self.assertIn(VASE, rows[1]["like"])

    def test_asking_again_keeps_one(self):
        self.first(NEW, MUG, "different", "similar")
        self.check(NEW)
        self.check(NEW)
        self.assertEqual(len(self.kept()["decisions"]), 1)

    def test_a_changed_new_ad_starts_without_them(self):
        file = pottery.EXAMPLE / "new-ads/vase-new.png"
        for change in (("--headline", "Clay for two."), ("--text", "Two hours."), (file,)):
            with self.subTest(change[0]):
                self.first(NEW, MUG, "different", "similar")
                self.assertTrue(self.kept()["decisions"])
                self.check(NEW, *change, "--permission", "yes")
                self.assertFalse(self.kept().get("decisions"))

    def test_an_edit_that_changes_nothing_keeps_them(self):
        self.first(NEW, MUG, "different", "similar")
        before = self.kept()["decisions"]
        self.check(NEW, "--headline", GIFT, "--name", "Gift")
        self.assertEqual(self.kept()["decisions"], before)

    def test_an_answer_that_no_longer_holds_is_not_today_s(self):
        self.first(NEW, MUG, "different", "similar")
        self.first(NEW, MUG, "different", "similar", "similar", "similar")
        self.assertIsNone(self.different()["kind"])
        self.assertEqual(self.kept()["decisions"][0]["kind"], "visual_refresh")


if __name__ == "__main__":
    unittest.main()
