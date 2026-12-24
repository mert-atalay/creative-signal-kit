"""A quote counts if its whole words stand in that field, in that order. Fictional."""

import unittest

from src.creative_signal.vision_audit import unquoted

COPY = dict(
    headline="Give them an afternoon with clay.",
    primary="(no post text)",
    cta="Book now",
)


def seen(*anchors):
    """A vision reply whose question rests on these places in the ad."""
    evidence = [
        dict(id=str(n), part=1, source=source, note=note, start_ms=None, end_ms=None)
        for n, (source, note) in enumerate(anchors)
    ]
    ids = [row["id"] for row in evidence]
    need = dict(value="good_present", confidence=0.9, evidence_ids=ids)
    return dict(evidence=evidence, axes=dict(need=need))


class Quotes(unittest.TestCase):
    def good(self, *anchors, **options):
        found = unquoted(seen(*anchors), dict(COPY, **options))
        self.assertEqual(found, {}, anchors)

    def bad(self, *anchors, **options):
        found = unquoted(seen(*anchors), dict(COPY, **options))
        self.assertIn("need", found, anchors)
        return found["need"]

    def test_a_piece_of_a_word_is_no_word(self):
        self.bad(("headline", "“no”"))
        self.bad(("headline", "“after” names a time"))
        self.bad(("headline", "“ive them an after”"))

    def test_pieces_have_to_come_in_the_order_of_the_ad(self):
        self.bad(("headline", "“afternoon…Give”"))
        self.bad(("headline", "“clay ... them”"))
        self.good(("headline", "“Give…afternoon”"))
        self.good(("headline", "“Give them ... with clay” names a present"))

    def test_one_word_is_not_quoted_twice(self):
        self.bad(("headline", "“clay … clay”"))
        self.good(("headline", "“clay … clay”"), headline="Clay loves clay.")

    def test_a_field_without_text_has_nothing_to_quote(self):
        self.bad(("primary", "“no post text”"))
        self.bad(("headline", "“no headline”"), headline="(no headline)")
        self.bad(("platform_cta", "“no button”"), cta="(no button)")
        self.bad(("primary", "“anything”"), primary="")

    def test_the_words_have_to_be_in_the_field_it_names(self):
        self.bad(("primary", "“Give them”"))
        self.bad(("headline", "“Book now”"))
        self.good(("platform_cta", "“Book now”"))

    def test_a_true_quote_does_not_cover_for_a_false_one(self):
        good, fake = ("headline", "“Give them”"), ("headline", "“Free kiln”")
        self.assertEqual(self.bad(good, fake), ("headline", "Free kiln"))
        self.assertEqual(self.bad(fake, good), ("headline", "Free kiln"))

    def test_a_picture_does_not_cover_for_a_false_quote_either(self):
        self.bad(("pixels", "Two hands hold a bowl"), ("headline", "“Free kiln”"))

    def test_a_remark_next_to_real_evidence_is_no_quote(self):
        """Nobody claims that the ad says this, and the picture carries the label."""
        self.good(("pixels", "A ribbon on a bowl"), ("headline", "It fits the picture"))
        self.good(("headline", "“Give them”"), ("platform_cta", "An easy next step"))
        self.bad(("headline", "This is an offer"))

    def test_marks_case_and_punctuation_do_not_matter(self):
        self.good(("headline", "\"GIVE THEM, an afternoon\""))
        self.good(("headline", "Give them an afternoon with clay"))
        self.good(("headline", "“l’argile”"), headline="Aimez l'argile !")

    def test_languages_without_spaces_are_read_sign_by_sign(self):
        self.good(("headline", "「陶芸体験」"), headline="週末の陶芸体験をどうぞ")
        self.bad(("headline", "「体験…陶芸」"), headline="週末の陶芸体験をどうぞ")
        self.bad(("headline", "「無料」"), headline="週末の陶芸体験をどうぞ")
