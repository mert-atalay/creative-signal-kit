"""Themes by look, the empty boxes next to what works, and shared words. Fictional."""

import random
import time
from unittest import TestCase

from src.creative_signal import ad_ideas as ideas
from src.creative_signal import ad_status as status
from test_ad_groups import BRAND, GUIDE, ad, day


def made(n, theme, look, spend="50.00", results=10, **more):
    labels = {"messaging_theme": theme, "visual_format": look}
    return ad(n, [day(spend, leads=results)], labels=labels, **more)


def plain(n, spend, results):
    """An ad without labels. It isn't in the table, but the others are compared with it."""
    return ad(n, [day(spend, leads=results)])


def said(n, headline="", text="", **more):
    one = ad(n, [day("50.00", leads=n)], **more)
    one["versions"][0].update(headline=headline, text=text)
    return one


class ByLook(TestCase):
    def look(self, *ads, minimum="10"):
        rule = status.rule(ads, {"minimum": minimum})
        return ideas.by_look(ads, rule, BRAND, GUIDE)

    def test_each_theme_stands_next_to_each_look(self):
        ads = [
            made(1, "orientation", "still_scene"),
            made(2, "orientation", "still_scene", "30.00", 2),
            made(3, "material", "step_sequence", "200.00", 10),
            made(4, "material", ("check", "still_scene"), "5.00", 1),  # Under 10.
        ]
        found = self.look(*ads)
        self.assertEqual(
            [column["value"] for column in found["columns"]],
            ["step_sequence", "still_scene"],
        )
        self.assertEqual(
            [row["value"] for row in found["rows"]], ["material", "orientation"]
        )
        (dear, none), (empty, cheap) = (row["cells"] for row in found["rows"])
        self.assertIsNone(none)
        self.assertIsNone(empty)
        self.assertEqual((cheap["spend"], cheap["each"]), ("80.00", "6.67"))
        self.assertEqual(cheap["ads"], ["ad-001", "ad-002"])
        states = lambda: (cheap["status"]["key"], dear["status"]["key"])
        self.assertEqual(states(), ("early", "early"))
        self.assertEqual(found["missing"], 1)
        # A box shows a pattern from five ads on. So the same ads come again.
        for count, want in ((4, ("early", "early")), (5, ("good", "costly"))):
            ads += [
                made(n, "orientation", "still_scene") for n in range(10, 8 + count)
            ]
            ads += [
                made(n, "material", "step_sequence", "200.00", 10)
                for n in range(20, 19 + count)
            ]
            (dear, _), (_, cheap) = (row["cells"] for row in self.look(*ads)["rows"])
            self.assertEqual((len(cheap["ads"]), len(dear["ads"])), (count, count))
            self.assertEqual(states(), want)
            del ads[4:]

    def test_an_edited_ad_is_missing_only_once_or_not_at_all(self):
        one, two = made(1, "orientation", "still_scene"), made(2, "", "")
        for ad_, label in ((one, "orientation"), (two, "")):
            old = made(1, label, "")["versions"][0]
            ad_["versions"].insert(0, dict(old, name=f"{ad_['ad']}-v0"))
        # Of the first ad, one version is in the table. Of the second one, none is.
        self.assertEqual(self.look(one, two)["missing"], 1)

    def test_an_empty_box_next_to_what_works_is_an_idea(self):
        found = self.look(
            made(1, "orientation", "still_scene", "500.00", 100),  # Works well.
            made(2, "material", "step_sequence", "600.00", 120),  # Works well too.
            made(3, "small", "testimonial_card", "7000.00", 1000),  # About average.
            plain(4, "3000.00", 300),
        )["ideas"]
        rows = [(i["theme"]["value"], i["look"]["value"]) for i in found]
        self.assertEqual(
            rows,
            [
                ("material", "still_scene"),  # Both work well somewhere, most spend.
                ("orientation", "step_sequence"),
                ("material", "testimonial_card"),  # Only the message does.
                ("orientation", "testimonial_card"),
                ("small", "step_sequence"),  # Only the look does.
            ],
        )
        message, seen = found[0]["message"], found[0]["seen"]
        self.assertEqual((message["name"], message["ad"]), ("Step sequence", "ad-002"))
        self.assertEqual((seen["name"], seen["ad"]), ("Orientation", "ad-001"))
        self.assertIsNone(found[2]["seen"])

    def test_few_results_or_a_good_box_start_no_idea(self):
        """The same costs with a tenth of the results can be luck, so nobody builds on it."""
        few = (
            made(1, "orientation", "still_scene", "50.00", 10),
            made(3, "small", "testimonial_card", "700.00", 100),
            plain(4, "300.00", 30),
        )
        found = self.look(*few)
        self.assertEqual((found["starts"], found["ideas"]), (False, []))
        # Six such ads are worth a test together. An idea still needs one clear ad.
        box = [made(n, "orientation", "still_scene", "50.00", 8) for n in range(10, 16)]
        rest = [made(n, "small", "testimonial_card", "90.00", 10) for n in range(20, 26)]
        found = self.look(*box, *rest)
        self.assertEqual(
            [c["status"]["key"] for row in found["rows"] for c in row["cells"] if c],
            ["costly", "good"],
        )
        self.assertEqual((found["starts"], found["ideas"]), (False, []))

    def test_what_speaks_against_an_idea_is_there_too(self):
        """The look has only cost more so far. So this idea comes after the others."""
        ads = [
            made(1, "orientation", "still_scene", "500.00", 100),  # Works well.
            made(2, "material", "testimonial_card", "2000.00", 50),  # Costs more.
            made(3, "small", "step_sequence", "7000.00", 1000),  # About average.
            plain(4, "5000.00", 1000),
        ]
        found = {
            (i["theme"]["value"], i["look"]["value"]): i["against"]
            for i in self.look(*ads)["ideas"]
        }
        self.assertEqual(
            list(found),
            [
                ("orientation", "step_sequence"),
                ("small", "still_scene"),
                ("orientation", "testimonial_card"),
                ("material", "still_scene"),
            ],
        )
        self.assertIsNone(found["orientation", "step_sequence"])
        against = found["orientation", "testimonial_card"]
        self.assertEqual((against["name"], against["each"]), ("Material", "40.00"))
        self.assertEqual(found["material", "still_scene"]["name"], "Testimonial card")
        # Once it did fine somewhere, nothing speaks against it.
        ads.append(made(5, "wheel", "testimonial_card", "700.00", 100))
        found = [i["against"] for i in self.look(*ads)["ideas"] if i["message"]]
        self.assertEqual(found, [None] * len(found))

    def test_the_reasons_in_words(self):
        """Also for ads that spent money and brought nothing."""
        ads = [
            made(1, "orientation", "still_scene", "500.00", 100),
            made(2, "material", "testimonial_card", "2000.00", 0),
            plain(3, "1000.00", 100),
        ]
        idea = next(
            idea
            for idea in self.look(*ads)["ideas"]
            if idea["look"]["value"] == "testimonial_card"
        )
        self.assertEqual(
            ideas.reasons(idea, lambda value: f"USD {value}"),
            [
                "ad-001 works well. It is about Orientation, made as Still scene, and"
                " cost USD 5.00 per result.",
                "But ad-002 costs more. It is about Material, made as Testimonial card,"
                " and got no result.",
            ],
        )

    def test_the_message_counts_more_than_the_look(self):
        found = self.look(
            made(1, "orientation", "still_scene"),
            made(2, "material", "testimonial_card", "200.00", 5),
        )["ideas"]
        self.assertEqual(
            [(bool(i["message"]), bool(i["seen"])) for i in found],
            [(True, False), (False, True)],
        )

    def test_nothing_that_works_gives_no_idea(self):
        ads = (
            made(1, "orientation", "still_scene"),
            made(2, "material", "step_sequence"),
        )
        self.assertEqual(self.look(*ads)["ideas"], [])
        self.assertEqual(self.look(*ads, minimum="500")["ideas"], [])
        self.assertEqual(ideas.by_look(ads, None, BRAND, GUIDE)["ideas"], [])

    def test_no_clear_kind_of_look_is_no_idea(self):
        found = self.look(
            made(1, "orientation", "still_scene"),
            made(2, "material", "other", "200.00", 5),
        )["ideas"]
        self.assertEqual([i["look"]["value"] for i in found], ["still_scene"])

    def test_a_long_list_is_cut(self):
        looks = ["still_scene", "step_sequence", "testimonial_card", "side_by_side"]
        looks += ["macro_demo", "text_card", "photo_grid"]
        ads = [
            made(n, "material", look, "200.00", 5) for n, look in enumerate(looks, 2)
        ]
        found = self.look(made(1, "orientation", "talking_head"), *ads)["ideas"]
        self.assertEqual(len(found), 5)

    def test_without_labels_there_is_no_table(self):
        found = self.look(ad(1, [day(leads=1)]))
        self.assertEqual(
            (found["columns"], found["rows"], found["missing"]), ([], [], 1)
        )


class SameWords(TestCase):
    LONG = "Come in, hang up your coat and pick an apron. We show you the rest in {}."

    def test_ads_with_the_same_words_are_one_group(self):
        ads = [
            said(1, "Your first class", self.LONG.format("Harbour")),
            said(2, "your first class!", "Another text about the wheel and the clay."),
            said(3, "A mug wants stoneware", self.LONG.format("Hillside")),
        ]
        found = ideas.wordings(ads)
        self.assertEqual(
            found["headline"], [["Your first class", ["ad-001", "ad-002"]]]
        )
        self.assertEqual(
            found["text"], [[self.LONG.format("Harbour"), ["ad-001", "ad-003"]]]
        )
        rule = status.rule(ads, {"minimum": "10"})
        rows = ideas.repeated(ads, found, rule)
        (row,) = rows["text"]
        self.assertEqual(
            (row["spend"], row["results"], row["each"]), ("100.00", 4, "25.00")
        )
        self.assertEqual(row["status"]["key"], "early")
        self.assertEqual(row["status"]["name"], "Too few ads")

    def test_five_ads_with_the_same_words_can_show_a_pattern(self):
        """Ad 1 has one result for 50.00, and ad 10 has ten."""
        for same, want in (
            ((7, 8, 9, 10), "early"),
            ((6, 7, 8, 9, 10), "good"),
            ((1, 3, 5, 7, 9), "usual"),
            ((1, 2, 3, 4, 5), "costly"),
        ):
            with self.subTest(same):
                own = lambda n: " ".join(f"word{n}{k}" for k in range(8))
                text = lambda n: self.LONG.format(f"town {n}") if n in same else own(n)
                ads = [said(n, f"Headline {n}", text(n)) for n in range(1, 11)]
                rule = status.rule(ads, {"minimum": "10"})
                (row,) = ideas.repeated(ads, ideas.wordings(ads), rule)["text"]
                self.assertEqual(row["ads"], [f"ad-{n:03d}" for n in same])
                self.assertEqual(row["status"]["key"], want)

    def test_words_that_differ_are_named_with_their_ads(self):
        """One row adds up a price of 20 and of 200. The row says so."""
        price = "Book your pottery session for {} per person."
        free = "Your first class is {}free to all studio members."
        for texts, want in (
            (("Save $20 today", "Save 20% today"), "“20%” instead of “$20”"),
            (
                (price.format("USD 20"), price.format("USD 200")),
                "“200” instead of “20”",
            ),
            ((free.format(""), free.format("not ")), "“not” added"),
            ((free.format("not "), free.format("")), "“not” left out"),
            (("Ages 8 only", "Ages 8+ only"), "“8+” instead of “8”"),
            ((free.format("2½ x "), free.format("1½ x ")), "“1½” instead of “2½”"),
            (
                (price.format("$19⁹⁹"), price.format("$29⁹⁹")),
                "“$29⁹⁹” instead of “$19⁹⁹”",
            ),
            (("Ages >  8", "Ages <  8"), "“<  8” instead of “>  8”"),
            (("Come and see", "Come, and see!"), None),
        ):
            with self.subTest(want):
                ads = [said(n, text) for n, text in enumerate([*texts, texts[1]], 1)]
                (row,) = ideas.repeated(ads, ideas.wordings(ads), None)["headline"]
                named = [[want, ["ad-002", "ad-003"]]] if want else []
                self.assertEqual((row["text"], row["differ"]), (texts[0], named))
                # The first one isn't in the chosen days. The others still differ.
                (row,) = ideas.repeated(ads[1:], ideas.wordings(ads), None)["headline"]
                self.assertEqual(row["differ"], named)

    def test_one_ad_with_two_versions_is_no_group(self):
        one = said(1, "Your first class", "")
        second = dict(one["versions"][0], name="ad-001-v2", n=2)
        one["versions"].append(second)
        self.assertEqual(ideas.wordings([one])["headline"], [])

    def test_empty_words_are_no_words(self):
        ads = [said(1), said(2), said(3, "(no headline)"), said(4, "(no headline)")]
        self.assertEqual(ideas.wordings(ads), dict(headline=[], text=[]))

    def test_a_group_needs_two_ads_in_the_chosen_days(self):
        ads = [said(1, "Your first class"), said(2, "Your first class")]
        families = ideas.wordings(ads)
        self.assertEqual(ideas.repeated(ads[:1], families, None)["headline"], [])

    def test_five_hundred_long_texts_take_no_time(self):
        luck = random.Random(1)
        words = [f"word{n}" for n in range(300)]
        text = lambda: " ".join(luck.choices(words, k=120))
        ads = [said(n, f"Headline {n}", text()) for n in range(1, 501)]
        start = time.process_time()  # Other programs can’t make this one slow.
        ideas.wordings(ads)
        self.assertLess(time.process_time() - start, 3)
