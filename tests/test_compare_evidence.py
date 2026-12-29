"""What a check of a new ad may claim. All fictional, on the made-up pottery studio."""

import json
import random
from itertools import permutations
from unittest import TestCase

from PIL import Image

import test_new_ad_answer as answer
from pottery import EXAMPLE, SAVED_AGAIN
from src.creative_signal.ad_groups import same_words, tokens
from test_new_ad_answer import LABELS, OF_GIFT, OF_VASE, VASE

Case = answer.Twins.__base__  # The studio with its labels, ready for a new ad.
LOVED = json.loads((EXAMPLE / "labels.json").read_text("utf8"))


class Pairs(Case):
    """Each new ad next to each other one, on its own."""

    def mug(self):
        return self.media("mug.png")

    def test_the_same_words_do_not_make_a_twin_of_another_picture(self):
        self.new()
        self.new()
        self.new(*self.mug())
        rows = self.listed()
        self.assertEqual(rows["new-001"]["twin"], "Almost the same as new-002")
        self.assertEqual(rows["new-002"]["twin"], "Almost the same as new-001")
        self.assertIsNone(rows["new-003"]["twin"])
        page = {row["id"]: row["twin"] for row in self.data()["fresh"]}
        self.assertEqual(page["new-001"]["ads"], ["new-002"])
        self.assertEqual(page["new-002"]["ads"], ["new-001"])
        self.assertIsNone(page["new-003"])

    def test_the_same_words_are_said_apart_and_on_both_sides(self):
        self.new()
        self.new()
        self.new(*self.mug())
        notes = {row["id"]: " ".join(row["notes"]) for row in self.data()["fresh"]}
        self.assertIn("new-003 has nearly the same words", notes["new-001"])
        self.assertIn(
            "new-001 and new-002 have nearly the same words", notes["new-003"]
        )

    def test_the_order_of_the_drafts_does_not_matter(self):
        self.new(*self.mug())
        self.new()
        self.new()
        rows = self.listed()
        self.assertIsNone(rows["new-001"]["twin"])
        self.assertEqual(rows["new-002"]["twin"], "Almost the same as new-003")
        self.assertEqual(rows["new-003"]["twin"], "Almost the same as new-002")

    def test_a_copy_and_the_same_idea_are_told_apart(self):
        """Two equal ads, and a third with other words, another picture, one idea."""
        self.gift()
        self.gift("new-002")
        self.new(*self.mug(), headline="A thoughtful gift for a potter.")
        labels = self.of_gift()
        labels["evidence"][0]["note"] = "“A thoughtful gift” is for giving."
        done = self.reply(labels, "new-003")
        self.assertEqual(done["twin"]["ads"], ["new-001", "new-002"])
        self.assertEqual(done["twin"]["says"], "The same idea as new-001 and new-002")
        self.assertEqual(
            self.listed()["new-001"]["twin"],
            "Almost the same as new-002, and the same idea as new-003",
        )


class Offers(Case):
    """Nearly the same words can say something else. One word is enough for that."""

    FREE = "Your first class is {}free to all studio members."
    PAIRS = (
        (FREE.format(""), FREE.format("not "), "", "not"),
        *(
            (text.format(one), text.format(two), one, two)
            for text, one, two in (
                ("Book your pottery session for {} per person.", "USD 20", "USD 200"),
                ("Save {} on your first class this weekend.", "20%", "USD 20"),
                ("Pottery workshops are for people aged {} and up.", "8", "18"),
                ("All materials are {} with your first class.", "included", "excluded"),
                ("Your first pottery class starts on June {} at noon.", "2", "3"),
                (
                    "Reserve a seat for {} in our pottery class.",
                    "one person",
                    "two people",
                ),
                ("Bring a friend to your pottery class for {}.", "free", "half price"),
                ("Save {} today", "$20", "20%"),
                ("Ages {} only", "8+", "8"),
                ("For groups of {} people", "<5", ">5"),
                ("Classes take {} minutes", "~90", "90"),
            )
        ),
    )

    def two(self, one, two):
        for ident in self.listed():
            self.run_kit("check-ad", "--remove", ident)
        return [self.new(headline=words)["ad"] for words in (one, two)]

    def test_the_answer_names_the_words_that_differ_on_both_sides(self):
        for one, two, mine, theirs in self.PAIRS:
            with self.subTest(two):
                first, second = self.two(one, two)
                for ident, other, here, there in (
                    (first, second, mine, theirs),
                    (second, first, theirs, mine),
                ):
                    twin = self.fresh(ident)["twin"]
                    self.assertIn(
                        f"Same picture and nearly the same words as {other}",
                        twin["says"],
                    )
                    self.assertIn("nearly the same words", twin["why"])
                    self.assertNotIn("say the same", twin["why"])
                    # “USD 20” and “USD 200” share a word, so only the rest is named.
                    same = set(here.split()) & set(there.split())
                    left, right = (
                        " ".join(word for word in text.split() if word not in same)
                        for text in (here, there)
                    )
                    said = f"“{left}” here and “{right}” in {other}"
                    if not left or not right:
                        said = f"“{left or right}” only {'here' if left else 'in ' + other}"
                    self.assertIn(f"These words differ: {said}.", twin["why"])

    def test_a_number_is_named_the_way_the_ad_shows_it(self):
        hours = "Kids get {} hours of pottery this Saturday."
        price = "Book a class today for {} per person."
        cotton = "Includes {} 100% cotton aprons for your class."
        for text, one, two in (
            (hours, "1½", "2½"),
            (price, "$19⁹⁹", "$29⁹⁹"),
            (cotton, "2", "3"),
            ("Book for ages {}", ">  8", "<  8"),
        ):
            with self.subTest(two):
                self.two(text.format(one), text.format(two))
                rows = [row for row in self.data()["fresh"] if row["twin"]]
                self.assertEqual(len(rows), 2)
                # The newest one comes first.
                for row, (here, there) in zip(rows, ((two, one), (one, two))):
                    other = next(r["id"] for r in rows if r is not row)
                    said = f"“{here}” here and “{there}” in {other}."
                    self.assertIn(said, row["twin"]["why"])

    def test_a_number_nobody_wrote_is_no_evidence(self):
        for headline, wrong, right in (
            ("Includes 3 100% cotton aprons.", "3100%", "3 100% cotton"),
            ("Kids get 2½ hours of pottery.", "21/2 hours", "2½ hours"),
            ("Book today for $29⁹⁹ per person.", "$2999", "$29⁹⁹ per person"),
        ):
            with self.subTest(headline):
                name = self.new(headline=headline)["ad"]
                labels = self.of_gift()
                labels["evidence"][0]["note"] = f"“{wrong}”"
                with self.assertRaises(ValueError):
                    self.reply(labels, name)
                labels["evidence"][0]["note"] = f"“{right}”"
                self.assertTrue(self.reply(labels, name)["saved"])

    def test_an_ad_that_ran_is_named_the_way_it_shows_it(self):
        mug = next(r for r in self.rows("ads.csv") if r["Ad name"] == "Mug")
        head = "Kids get {} hours of clay."
        self.correct(head.format("2½"))
        found = self.new(
            *self.media("mug.png"), headline=head.format("1½"), text=mug["Post text"]
        )
        self.assertIn("These words differ: “1½” here and “2½” in", found["because"])

    def test_the_same_words_have_no_difference(self):
        for ident in self.two(*[self.FREE.format("")] * 2):
            why = self.fresh(ident)["twin"]["why"]
            self.assertIn("the same picture and the same words", why)
            self.assertNotIn("differ", why)

    def test_other_words_with_the_same_picture_are_no_twin(self):
        for ident in self.two("Make your first bowl.", "Give a class as a gift."):
            self.assertIsNone(self.fresh(ident)["twin"])

    def test_labels_that_agree_are_called_that(self):
        """Nobody compared an offer then, only the question, the audience and the reason."""
        self.gift()
        self.new(*self.media("mug.png"), headline="A thoughtful gift for a potter.")
        labels = self.of_gift()
        labels["evidence"][0]["note"] = "“A thoughtful gift” is for giving."
        why = self.reply(labels, "new-002")["twin"]["why"]
        self.assertIn("the same question, audience and reason", why)
        self.assertNotIn("differ", why)

    def test_an_ad_that_ran_is_compared_the_same_way(self):
        rows = self.rows("ads.csv")
        mug = next(row for row in rows if row["Ad name"] == "Mug")
        text = mug["Post text"]
        near = self.new(
            *self.media("mug.png"), headline="Not " + mug["Headline"], text=text
        )
        said = "Same picture and nearly the same words. But check “Not” only here"
        self.assertEqual(near["answer"], said)
        self.assertIn("These words differ: “Not” only here.", near["because"])
        close = near["closest"][0]
        self.assertEqual(close["says"], "Nearly the same words")
        same = self.new(*self.media("mug.png"), headline=mug["Headline"], text=text)
        self.assertNotIn("differ", same["because"])


class BothWays(Case):
    """What two new ads have in common doesn't depend on which one came first."""

    FRIENDS = "Join us for a pottery class. Bring your friends."
    TWICE = "Join us for a pottery class. Friends bring friends."

    def said(self):
        """Each new ad with the ones the kit names for it, on the page and in a list."""
        named = {row["ad"]: row["twin"] for row in self.listed().values()}
        found = {}
        for row in self.data()["fresh"]:
            twin, notes = row["twin"], " ".join(row["notes"])
            self.assertEqual(twin and twin["says"], named[row["id"]])
            same = [ident for ident in named if ident != row["id"] and ident in notes]
            found[row["id"]] = (twin["ads"] if twin else []), same
        return found

    def test_two_headlines_get_one_answer_in_both_orders(self):
        seen = []
        for one, two in permutations((self.FRIENDS, self.TWICE)):
            for ident in self.listed():
                self.run_kit("check-ad", "--remove", ident)
            first = self.new(headline=one)["ad"]
            second = self.new(headline=two)["ad"]
            found = self.said()
            self.assertEqual(found[first][0], [second])
            self.assertEqual(found[second][0], [first])
            # Always from the side of the same headline, whichever came first.
            mine, other = (first, second) if one == self.FRIENDS else (second, first)
            seen.append(self.fresh(mine)["twin"]["says"].replace(other, "the other"))
        self.assertEqual(*seen)

    def test_shared_words_are_said_on_both_sides_or_on_neither(self):
        self.new(headline=self.FRIENDS)
        self.new(*self.media("mug.png"), headline=self.TWICE)
        found = self.said()
        self.assertEqual(found["new-001"], ([], ["new-002"]))
        self.assertEqual(found["new-002"], ([], ["new-001"]))

    def test_two_shapes_at_the_limit_get_one_answer_in_both_orders(self):
        """1000 to 1104 is over ten percent more, and 1104 to 1000 is less than that."""
        sizes = []
        with Image.open(self.file("new-ads/gift.png", of=".")) as picture:
            for high in (1000, 1104):
                path = self.home / f"gift-{high}.png"
                picture.convert("RGB").resize((1000, high)).save(path)
                sizes.append(path)
        labels = self.of_gift()
        labels["evidence"][0].update(note="The hands show it.", source="pixels")
        seen = set()
        for pair in permutations(sizes):
            for ident in self.listed():
                self.run_kit("check-ad", "--remove", ident)
            for path, words in zip(
                pair, ("Clay for two.", "Wrap up a whole afternoon.")
            ):
                self.reply(labels, self.new(path, headline=words)["ad"])
            for row in self.data()["fresh"]:
                seen.add(row["twin"] and row["twin"]["says"].partition(" new-")[0])
        self.assertEqual(len(seen), 1, seen)
        self.assertNotIn(None, seen)


class Ratio(TestCase):
    def test_any_two_texts_are_as_alike_as_the_other_way_around(self):
        luck, words = random.Random(7), "clay friends bring your a class us for".split()
        near = 0
        for _ in range(4000):
            one = luck.choices(words, k=luck.randint(1, 14))
            two = list(one)
            for _ in range(luck.randint(0, 4)):
                at = luck.randrange(len(two) + 1)
                two[at : at + luck.randint(0, 1)] = luck.choices(
                    words, k=luck.randint(0, 2)
                )
            self.assertEqual(same_words(one, two), same_words(two, one), (one, two))
            near += same_words(one, two) and one != two
        self.assertGreater(near, 500)  # Enough of them are close to the limit.
        self.assertTrue(same_words(*map(tokens, (BothWays.TWICE, BothWays.FRIENDS))))


class Known(Case):
    """One shared question isn't a shared idea."""

    def only_question(self, ident, quote):
        labels = self.of_gift()
        labels["axes"] = {"need": labels["axes"]["need"]}
        labels["evidence"] = [dict(id="words", source="headline", note=f"“{quote}”")]
        return self.reply(labels, ident)

    def test_two_drafts_with_one_known_label_are_no_twins(self):
        self.new()
        self.only_question("new-001", "Give them")
        self.new(*self.media("mug.png"), headline="A thoughtful gift for a potter.")
        done = self.only_question("new-002", "gift")
        self.assertIsNone(done["twin"])
        self.assertIsNone(self.fresh("new-001")["twin"])

    def like(self, name, **without):
        """A new picture with the labels of a loaded ad, as far as they are given."""
        labels = json.loads(json.dumps(LOVED[name]))
        self.new(headline="Something else here.")
        given = self.of_gift()
        # Match the full topic too. The source fixture is about a different gift.
        for axis in (
            "need",
            "messaging_theme",
            "intended_audience",
            "angle",
            "asset_type",
            "visual_format",
        ):
            given["axes"].pop(axis, None)
            if axis not in without:
                given["axes"][axis] = dict(
                    labels["axes"][axis], evidence_ids=[OF_GIFT["evidence"][1]["id"]]
                )
        return self.reply(given)

    def test_a_shared_question_is_said_and_is_no_shared_idea(self):
        done = self.like("ad-008", intended_audience=0, angle=0)
        self.assertEqual(done["answer"], "The same question. The rest isn’t clear")
        self.assertIn("answers the same question", done["because"])
        self.assertIn("Vase", [row["title"] for row in done["closest"]])
        close = next(row for row in done["closest"] if row["title"] == "Vase")
        self.assertEqual(close["says"], "The same question")
        self.assertEqual(close["parts"]["Reason"], "not known")
        self.assertIn("Vase", done["compared"]["not_checked"])
        self.assertEqual(self.fresh()["title"], done["answer"])
        self.assertEqual(self.listed()["new-001"]["answer"], done["answer"])

    def test_two_of_three_parts_are_not_enough_either(self):
        done = self.like("ad-008", angle=0)
        self.assertEqual(done["answer"], "The same question. The rest isn’t clear")
        self.assertIn("for the same people", done["because"])

    def test_nearly_the_same_picture_is_said_first(self):
        """An unclear message doesn't hide a picture that the kit did compare."""
        self.new(self.file("vase-new.png"), headline="Something else here.")
        labels = json.loads(json.dumps(LOVED["ad-008"]["axes"]["need"]))
        given = self.of_gift()
        given["axes"] = {"need": dict(labels, evidence_ids=["look"])}
        done = self.reply(given)
        title = "The same look and the same question. The rest isn’t clear"
        self.assertEqual(done["answer"], title)
        self.assertIn("picture is nearly the same as in “Vase”", done["because"])
        self.assertEqual(done["closest"][0]["title"], "Vase")

    def test_with_every_part_known_it_is_the_same_idea(self):
        done = self.like("ad-008")
        self.assertEqual(done["answer"], "The same idea again")

    def test_an_unknown_look_is_not_made_the_same_way(self):
        done = self.like("ad-008", asset_type=0, visual_format=0)
        self.assertEqual(done["answer"], "The same message")
        self.assertIn("don’t say if it’s made the same way", done["because"])

    def test_a_clear_other_look_is_still_a_new_look(self):
        labels = json.loads(json.dumps(LOVED["ad-008"]))
        self.assertNotEqual(labels["axes"]["visual_format"]["value"], "montage")
        self.new(headline="Something else here.")
        given = self.of_gift()
        for axis, label in labels["axes"].items():
            if axis in given["axes"]:
                ids = [OF_GIFT["evidence"][1]["id"]]
                given["axes"][axis] = dict(label, evidence_ids=ids)
        given["axes"]["visual_format"]["value"] = "montage"
        self.assertEqual(self.reply(given)["answer"], "New look, same message")

    def test_the_same_labels_and_picture_are_called_that(self):
        self.new(self.file("vase-new.png"), headline=VASE)
        self.assertEqual(self.reply(OF_VASE)["answer"], LABELS)

    def test_the_same_words_and_picture_need_no_labels(self):
        vase = next(r for r in self.rows("ads.csv") if r["Ad name"] == "Vase")
        words = dict(headline=vase["Headline"], text=vase["Post text"])
        done = self.new(self.file("vase-new.png"), **words)
        # The vase is green now and was brown, so it isn't the same picture saved again.
        self.assertEqual(done["answer"], "Almost the same ad. Look at both pictures")
        self.assertNotIn("to_label", done)
        done = self.new(self.file("vase.png", of="my-ads/media"), **words)
        self.assertEqual(done["answer"], "Almost the same ad")
        self.assertNotIn("to_label", done)


class Unseen(Case):
    """The kit can't see a video. So it never says that one looks new."""

    WORDS = (
        "Watch a bowl take shape.",
        "Eight weeks of clay work start with one slow turn of the wheel.",
    )

    def film(self, **changes):
        path = self.home / "wheel-again.mp4"
        data = self.media("wheel.mp4")[0].read_bytes()
        path.write_bytes(data + SAVED_AGAIN)
        self.new(path, headline=self.WORDS[0], text=self.WORDS[1])
        labels = json.loads(json.dumps(LOVED["ad-004"]))
        for axis, value in changes.items():
            labels["axes"][axis]["value"] = value
        labels["code"] = self.asked["to_label"][0]["code"]
        path = self.home / "reply.json"
        path.write_text(json.dumps({"new-001": labels}), encoding="utf8")
        words = ("--labels", path, "--assistant", "example")
        return self.run_kit("check-ad", "new-001", *words)

    def test_the_title_the_reason_and_the_list_agree(self):
        done = self.film(visual_format="montage")
        title = "The same message. The look wasn’t compared"
        self.assertEqual(done["answer"], title)
        self.assertIn("The look wasn’t compared", done["because"])
        self.assertIn("words are nearly the same", done["because"])
        self.assertEqual(done["closest"][0]["looks"], "Not compared")
        self.assertEqual(self.fresh()["title"], title)
        self.assertEqual(self.listed()["new-001"]["answer"], title)

    def test_the_same_labels_are_still_the_same_idea(self):
        done = self.film()
        self.assertEqual(done["answer"], "The same idea again")
        self.assertNotIn("New look", json.dumps(done, ensure_ascii=False))

    def test_the_same_file_is_still_the_same_ad(self):
        done = self.new(
            *self.media("wheel.mp4"), headline=self.WORDS[0], text=self.WORDS[1]
        )
        self.assertEqual(done["answer"], "Almost the same ad")


class History(Case):
    def test_a_warning_about_another_new_ad_stays_as_history(self):
        self.gift()
        self.gift("new-002")
        self.assertIsNone(self.listed()["new-002"]["last_check"])
        self.run_kit("check-ad", "--remove", "new-001")
        row = self.listed()["new-002"]
        self.assertIsNone(row["twin"])
        self.assertIn("Almost the same as new-001", row["last_check"]["title"])
        self.assertEqual(self.fresh("new-002")["last"], row["last_check"])

    def test_a_warning_that_still_holds_is_no_history(self):
        """A third equal ad makes the line longer. What it said before is still true."""
        self.gift()
        self.gift("new-002")
        self.gift("new-003")
        row = self.listed()["new-002"]
        self.assertEqual(row["twin"], "Almost the same as new-001 and new-003")
        self.assertIsNone(row["last_check"])

    def test_a_twin_that_came_later_is_no_history(self):
        self.gift()
        self.gift("new-002")
        self.assertIsNone(self.listed()["new-001"]["last_check"])


del Case
