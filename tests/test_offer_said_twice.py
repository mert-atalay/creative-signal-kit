"""A sale ad says its offer in the picture and again in the post text. All fictional.

That is the normal way to make one. A careful labeller needed four tries with such ads,
because each refusal gave one more reason and none of them said what to do.
"""

import unittest
from copy import deepcopy

from src.creative_signal.assistant_labels import OFFERED
from src.creative_signal.offers import offer

TEXT = "Set a new table and save up to 30% during the Spring Sale."
LINE = "THE SPRING SALE UP TO 30% OFF"
OTHERS = ["Small plates. Long evenings.", "TAMBER CERAMICS", "Shop now", "Made to be used"]


def amount(role, quote, source="words"):
    return dict(role=role, evidence_id=source, quote=quote)


def sale(*amounts, not_terms=(LINE,), line=LINE, text=TEXT, video=None, inspection=None, **more):
    """One ad with the offer in both places, labelled as the form says."""
    still = None if video is None else 0
    spot = dict(start_ms=still, end_ms=still and 1000) if still is None else dict(
        start_ms=0, end_ms=1000
    )
    evidence = [
        dict(id="words", source="primary", part=None, box=None, start_ms=None, end_ms=None,
             note=f"“{text}”"),
        dict(id="art", source="ocr", part=1, box=[0, 0, 1, 1], **spot,
             note=f"“TAMBER CERAMICS {line}”"),
    ]
    tag = dict(
        value="price_reduction", confidence=0.9, evidence_ids=["words"], offers_now="yes",
        condition="during the Spring Sale", full_sentence=text, source_kind="text",
        ending="complete", not_terms=[*OTHERS, *not_terms], amounts=list(amounts),
    ) | more
    kind = "video" if video else "image"
    seen = inspection or [dict(surface="picture", part=1, state="inspected")]
    return offer(
        dict(
            format="video" if video else "static",
            parts=[dict(part=1, media=kind, sha256="0" * 64, duration_ms=8000 if video else None,
                        **(dict(has_audio=True) if video else {}))],
            copy=dict(headline="Made to be used", cta="Shop now",
                      primary=f"Small plates. Long evenings. {text}"),
            completeness="full",
            vision=dict(evidence=evidence, inspection=seen, axes=dict(offer_type=tag),
                        segments=[dict(part=1, start_ms=None, end_ms=None, tags={})]),
        )
    )


class SaidTwice(unittest.TestCase):
    def test_the_line_in_the_picture_is_the_same_offer_again(self):
        self.assertIsNone(sale(amount("saving", "up to 30%"))["doubt"])

    def test_its_amount_may_be_named_too(self):
        both = amount("saving", "up to 30%"), amount("saving", "UP TO 30%", "art")
        self.assertIsNone(sale(*both, evidence_ids=["words", "art"])["doubt"])

    def test_another_amount_in_that_line_says_what_to_do(self):
        line = "UP TO 40% OFF CUPS"
        both = amount("saving", "up to 30%"), amount("saving", "UP TO 40%", "art")
        doubt = sale(*both, line=line, not_terms=(line,), evidence_ids=["words", "art"])["doubt"]
        self.assertIn("“UP TO 40%”", doubt)
        self.assertIn("not_terms", doubt)
        self.assertIn("out of amounts", doubt)

    def test_it_never_stands_in_for_the_amount_of_the_offer(self):
        """The sentence has an amount of its own, and that one needs its own source."""
        only = sale(amount("saving", "UP TO 30%", "art"), evidence_ids=["words", "art"])
        self.assertIsNotNone(only["doubt"])

    def test_a_minimum_under_not_terms_is_a_contradiction(self):
        """It has the value of the saving, but it’s no repeat of it."""
        text, line = "Save $20 during the Spring Sale.", "MINIMUM $20"
        both = amount("saving", "$20"), amount("minimum", "$20", "art")
        doubt = sale(*both, text=text, line=line, not_terms=(line,))["doubt"]
        self.assertIn("into condition", doubt)

    def test_a_line_that_nobody_named_says_where_it_goes(self):
        doubt = sale(amount("saving", "up to 30%"), not_terms=())["doubt"]
        self.assertIn(f"“TAMBER CERAMICS {LINE}”" if LINE not in doubt else LINE, doubt)
        self.assertIn("same offer again", doubt)

    def test_a_minimum_in_the_picture_is_still_asked_for(self):
        line = "UP TO 30% OFF FROM $80"
        doubt = sale(amount("saving", "up to 30%"), line=line, not_terms=())["doubt"]
        self.assertIn("$80", doubt)


class Conditions(unittest.TestCase):
    def test_a_condition_without_a_number_needs_no_second_row(self):
        for words in ("during the Spring Sale", "for members", "in our studio"):
            with self.subTest(words):
                text = f"Save up to 30% {words}."
                self.assertIsNone(
                    sale(amount("saving", "up to 30%"), text=text, condition=words)["doubt"]
                )

    def test_a_minimum_that_may_be_cut_off_stays_open(self):
        for words in ("on orders over kr", "on orders over USD", "over $", "from 80"):
            with self.subTest(words):
                text = f"Save up to 30% {words}."
                self.assertIsNotNone(
                    sale(amount("saving", "up to 30%"), text=text, condition=words)["doubt"]
                )


class Example(unittest.TestCase):
    def test_who_copies_the_example_of_the_form_is_accepted_at_once(self):
        tag = deepcopy(OFFERED)
        said, limit = tag["full_sentence"], tag["condition"]
        self.assertIn(limit, said)
        again = next(line for line in tag["not_terms"] if "%" in line)
        found = offer(
            dict(
                format="static",
                parts=[dict(part=1, media="image", sha256="0" * 64, duration_ms=None)],
                copy=dict(headline=tag["not_terms"][0], primary=said, cta=tag["not_terms"][-1]),
                completeness="full",
                vision=dict(
                    evidence=[
                        dict(id="words", source="primary", part=None, box=None, start_ms=None,
                             end_ms=None, note=f"“{said}”"),
                        dict(id="art", source="ocr", part=1, box=[0, 0, 1, 1], start_ms=None,
                             end_ms=None, note=f"“{again}”"),
                    ],
                    inspection=[dict(surface="picture", part=1, state="inspected")],
                    axes=dict(offer_type=tag | dict(value="price_reduction")),
                    segments=[dict(part=1, start_ms=None, end_ms=None, tags={})],
                ),
            )
        )
        self.assertEqual((found["doubt"], found["ask"]), (None, False))


class Video(unittest.TestCase):
    """An assistant sees stills and hears nothing. A person can watch the film."""

    SEEN = [
        dict(surface="picture", part=1, state="partial"),
        dict(surface="sound", part=1, state="unknown"),
    ]

    def test_a_person_can_settle_what_nobody_saw_or_heard_of_a_video(self):
        found = sale(amount("saving", "up to 30%"), video=True, inspection=self.SEEN)
        self.assertTrue(found["ask"])
        self.assertIn("Watch", found["doubt"])

    def test_it_asks_only_if_nothing_else_is_missing(self):
        for more in (dict(not_terms=()), dict(ending="cut_off"), dict(offers_now="no")):
            with self.subTest(more):
                found = sale(
                    amount("saving", "up to 30%"), video=True, inspection=self.SEEN, **more
                )
                self.assertFalse(found["ask"])
        self.assertFalse(sale(video=True, inspection=self.SEEN)["ask"])

    def test_a_still_picture_needs_somebody_who_looked_at_all_of_it(self):
        seen = [dict(surface="picture", part=1, state="partial")]
        found = sale(amount("saving", "up to 30%"), inspection=seen)
        self.assertIsNotNone(found["doubt"])
        self.assertFalse(found["ask"])


if __name__ == "__main__":
    unittest.main()
