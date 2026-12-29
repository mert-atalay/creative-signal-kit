"""What a fresh reviewer found in the offer rules, as cases that have to hold.

A made-up bicycle repair shop. The first cases of the repair had few price forms, no
date with a full stop and always a perfect reading. Real ads and real readers have more.
Nothing is added to a reading here: what it leaves out stays out.
"""

import re
from unittest.mock import patch

import codes
from full_reading import amount
from test_repair_offers import (
    ABSENT,
    END,
    MENTION,
    UNKNOWN,
    Shop,
    ad,
    none,
    note,
    ocr,
    quoted,
    stated as gift,
)

HEADLINE = "Your bike, looked after"
POST = "We true each wheel by hand."
BELL = "Free bell with every tune-up."
KLINGEL = "Gratis Klingel zu jeder Inspektion."
TODAY = "Free bell today."
BOTH = ("assistant", "gemini")

# Whole amounts, the way shops write them. None of them misses its number.
PRICES = {
    "49,- €": ("Gratis Klingel ab 49,- € Einkauf.", "ab 49,- € Einkauf"),
    "49,– €": ("Gratis Klingel ab 49,– € Einkauf.", "ab 49,– € Einkauf"),
    "1.000,-- €": ("Gratis Klingel ab 1.000,-- € Einkauf.", "ab 1.000,-- € Einkauf"),
    "40 US$": ("Free bell on orders over 40 US$.", "on orders over 40 US$"),
    "$US 40": ("Free bell on orders over $US 40.", "on orders over $US 40"),
    "10k $": ("Free bell on orders over 10k $.", "on orders over 10k $"),
    "2 Mio. €": ("Gratis Klingel ab 2 Mio. € Umsatz.", "ab 2 Mio. € Umsatz"),
    # These have more forms than the first controls of case B1.
    "€49,90": ("Gratis Klingel ab €49,90 Einkauf.", "ab €49,90 Einkauf"),
    "49.90 CHF": ("Gratis Klingel ab 49.90 CHF.", "ab 49.90 CHF"),
    "EUR 49": ("Gratis Klingel ab EUR 49 Einkauf.", "ab EUR 49 Einkauf"),
    "A$40": ("Free bell on orders over A$40.", "on orders over A$40"),
    "£40 until": ("Free bell on orders over £40 until May.", "on orders over £40"),
    "¥5,000": ("¥5,000以上でベル無料。", "¥5,000以上で"),
    "٨٥ $": ("جرس مجاني للطلبات فوق ٨٥ $.", "للطلبات فوق ٨٥ $"),
    # Next to the words that miss their number below, these have one.
    "40 USD today": ("Free bell on orders over 40 USD today.", "on orders over 40 USD"),
    "2 for $5": ("Get 2 bells for $5.", None),
    "٢٠٪": ("خصم ٢٠٪ على أول صيانة.", None),
}
# Lines that don't limit the offer. A price, a lone sign or capitals in them say nothing.
OTHERS = {
    KLINGEL: (
        "Inspektion ab 49,- € bei uns.",
        "Reifen ab 49,– € im Laden.",
        "Räder ab 1.000,-- € im Laden.",
        "Schon 2 Mio. € für Radwege.",
        "Unsere %-Aktion läuft.",
        "Alle Preise in €.",
    ),
    BELL: (
        "Tune-ups from 40 US$.",
        "Tune-ups from $US 40.",
        "We saved riders 10k $ last year.",
        "% SALE %",
        "We take € and $.",
        "Give it a TRY!",
        "Ride to the TOP.",
    ),
}
# The amount is missing. The second part is the sign or the code that waits for it.
HELD = {
    "at the end": ("Free bell on orders over $", "on orders over $", "$"),
    "before a date": (
        "Free bell on orders over $ until Sunday.",
        "on orders over $ until Sunday",
        "$",
    ),
    "a placeholder": ("Free bell on orders over $XX.", "on orders over $XX", "$"),
    "a count before it": ("Get 2 bells for $.", None, "$"),
    "another number before it": ("Buy 5, $ off.", "Buy 5", "$"),
}
MISSED = {
    "a code before a date": (
        "Free bell on orders over USD today.",
        None,
        "USD",
    ),
    "a code in capitals": (
        "FREE BELL ON ORDERS OVER USD",
        "ON ORDERS OVER USD",
        "USD",
    ),
    "a code before a word": (
        "Gratis Klingel ab EUR Einkaufswert.",
        "ab EUR Einkaufswert",
        "EUR",
    ),
    "an Arabic percent sign": ("خصم ٪ على أول صيانة.", None, "٪"),
}


def bike(offer, *notes, others=(), text=POST, headline=HEADLINE, **more):
    """An ad of the shop. Its reading explains the headline and these other lines."""
    if offer["value"] != "none":
        plain = [line for line in (headline, POST) if line in (headline, text)]
        offer = offer | dict(not_terms=[*plain, *others, "Learn more"])
    return ad(offer, *notes, headline=headline, text=text, **more)


def posted(sentence, condition=None, others=(), *, amounts=(), **more):
    """The offer stands in the post text, next to other lines."""
    text = " ".join([sentence, *others])
    return bike(
        gift(sentence, condition, amounts=amounts), text=text, others=others, **more
    )


def pictured(sentence, *notes, condition=None, cite=("sign",), amounts=(), **more):
    """The offer stands in the picture."""
    seen = gift(sentence, condition, cite=cite, kind="image", amounts=amounts)
    return bike(seen, *notes, **more)


def left(sentence, condition):
    """An offer that waits, with the condition that the reader copied."""
    missing = {
        "Get 2 bells for $.": [amount("quantity", "2 bells"), amount("price", None)],
        "Buy 5, $ off.": [amount("quantity", "5"), amount("saving", None)],
        "خصم ٪ على أول صيانة.": [amount("saving", None)],
    }
    terms = missing.get(sentence, [amount("minimum", None)])
    return posted(sentence, condition, amounts=terms), MENTION


class Bikes(Shop):
    def setUp(self):
        super().setUp()
        # The helper for older tests completes a label file. A real reader has no helper.
        self.enterContext(patch.object(codes, "fill", lambda labels, unit: labels))

    def reasons(self, cases, route="assistant"):
        """Label these ads through one route, and give the reason for each."""
        self.open(cases)
        self.read(route, cases)
        return {key: self.label(self.names[key]) for key in cases}

    def says(self, row, *wanted):
        """It waits, and the reason has all of this."""
        self.assertEqual((row["state"], row["offer_status"]), ("check", "unverified"))
        for some in wanted:
            self.assertRegex(row["why"], some)


class Amounts(Bikes):
    """B1. A missing amount stays open. Any other price or sign says nothing about it."""

    def test_a_price_or_a_sign_in_another_line_never_blocks_the_offer(self):
        cases = {
            line: (posted(offer, others=[line]), ("gift", None))
            for offer, lines in OTHERS.items()
            for line in lines
        }
        self.every_route(cases, routes=BOTH)

    def test_a_price_in_the_offer_and_its_condition_counts(self):
        # Most keys are the exact minimum. Some also describe the rest of the line.
        other = {
            "£40 until": [amount("minimum", "£40")],
            "40 USD today": [amount("minimum", "40 USD")],
            "2 for $5": [amount("quantity", "2 bells"), amount("price", "$5")],
            "٢٠٪": [amount("saving", "٢٠٪")],
        }
        cases = {}
        for key, (sentence, limit) in PRICES.items():
            terms = other.get(key, [amount("minimum", key)])
            cases[key] = posted(sentence, limit, amounts=terms), ("gift", limit)
        for line in ("Free first tune-up for ALL!", "FREE BELL FOR ALL"):
            cases[line] = posted(line), ("gift", None)
        self.every_route(cases, routes=BOTH)

    def test_the_same_in_the_picture_and_through_the_other_routes(self):
        sentence, limit = PRICES["49,- €"]
        sale = ocr("sale", quoted("% SALE %"), box=[0.1, 0.5, 0.7, 0.7])
        cases = {
            "price in the picture": (
                pictured(
                    sentence,
                    ocr("sign", quoted(sentence)),
                    condition=limit,
                    amounts=[amount("minimum", "49,- €", "sign")],
                ),
                ("gift", limit),
            ),
            "sign next to it": (
                pictured(TODAY, ocr("sign", quoted(TODAY)), sale, others=["% SALE %"]),
                ("gift", None),
            ),
        }
        self.every_route(cases, routes=("hosted", "replace"))

    def test_a_new_ad_with_an_ordinary_price(self):
        sentence, limit = PRICES["49,- €"]
        row = posted(
            sentence,
            limit,
            others=["Alle Preise in €."],
            amounts=[amount("minimum", "49,- €")],
        )
        self.assert_draft(self.draft(row), ("gift", limit))

    def test_control_a_sign_without_its_number_stays_open(self):
        cases = {key: left(*some[:2]) for key, some in HELD.items()}
        later = "Only on orders over $ until Sunday."
        text = f"{TODAY} {later}"
        reading = gift(TODAY, later, amounts=[amount("minimum", None)])
        cases["in the second line"] = bike(reading, text=text), MENTION
        self.every_route(cases, routes=BOTH)

    def test_a_code_or_an_arabic_sign_without_its_number_stays_open(self):
        cases = {key: left(*some[:2]) for key, some in MISSED.items()}
        later = "Nur ab EUR Einkaufswert."
        text = f"Gratis Klingel heute. {later}"
        reading = gift(
            "Gratis Klingel heute.", later, amounts=[amount("minimum", None)]
        )
        row = bike(reading, text=text)
        cases["in the second line"] = row, MENTION
        self.every_route(cases, routes=BOTH)

    def test_a_new_ad_without_the_amount(self):
        row, want = left(*MISSED["a code before a date"][:2])
        self.assert_draft(self.draft(row), want)

    def test_the_reason_names_the_words_without_a_number(self):
        every = HELD | MISSED
        found = self.reasons({key: left(*some[:2])[0] for key, some in every.items()})
        for key, (sentence, _, sign) in every.items():
            with self.subTest(key):
                self.says(found[key], r"(?i)\b(amount|number|price)\b")
                named = re.findall("“([^”]+)”", found[key]["why"])
                here = [some for some in named if sign in some and some in sentence]
                self.assertTrue(here, found[key]["why"])


class Places(Bikes):
    """B2. A condition in another place is never mixed in, and never hidden."""

    LIMIT = "New riders only."

    def elsewhere(self):
        """The offer and its condition on two cards, and at two moments of a clip."""
        both = dict(condition=self.LIMIT, cite=("sign", "small"))
        return {
            "another card": pictured(
                TODAY,
                ocr("sign", quoted(TODAY), 1),
                ocr("small", quoted(self.LIMIT), 3),
                cards=3,
                **both,
            ),
            "another moment": pictured(
                TODAY,
                ocr("sign", quoted(TODAY), span=(0, 3000)),
                ocr("small", quoted(self.LIMIT), span=(9000, END)),
                film=True,
                **both,
            ),
        }

    def test_control_a_condition_from_another_place_is_not_mixed_in(self):
        cases = {key: (row, MENTION) for key, row in self.elsewhere().items()}
        same = (ocr("sign", quoted(TODAY), 2), ocr("small", quoted(self.LIMIT), 2))
        both = dict(condition=self.LIMIT, cite=("sign", "small"))
        row = pictured(TODAY, *same, cards=3, **both)
        cases["control: the same card"] = row, ("gift", self.LIMIT)
        self.every_route(cases, routes=BOTH)

    def test_the_reason_says_where_it_stands_and_not_to_hide_it(self):
        for key, row in self.reasons(self.elsewhere()).items():
            with self.subTest(key):
                other = r"(?i)\banother\b|\bdifferent\b|\belsewhere\b|\bnot the same\b"
                self.says(row, other, "(?i)condition", "not_terms")
                every = re.split(r"(?<=[.!?])\s+", row["why"])
                said = " ".join(one for one in every if "not_terms" in one)
                # Not “put it there”, but the opposite, if it does limit the offer.
                self.assertRegex(said, r"(?i)n['’]t\b|\bnot\b|\bnever\b|\bonly if\b")
                self.assertRegex(said, r"(?i)\blimits?\b")


class LongCarousel(Bikes):
    """B5 and B6. A full reading of a long ad without an offer can be saved."""

    CARDS = 10

    def carousel(self, leave=None):
        """Ten cards and 1,000 characters of text, every word of it quoted."""
        text = ""
        for n in range(1, 100):
            if len(text) < 1000:
                text += f"Wheel {n} is trued by hand in our small shop. "
        text, pieces = text.strip(), [""]
        self.assertGreaterEqual(len(text), 1000)
        for word in text.split():
            if len(pieces[-1]) + len(word) > 212:  # A note has up to 220 characters.
                pieces.append("")
            pieces[-1] = f"{pieces[-1]} {word}".strip()
        notes = [
            note(f"text-{n}", "primary", quoted(piece))
            for n, piece in enumerate(pieces)
        ]
        looks = [f"look-{n}" for n in range(1, self.CARDS + 1)]
        cite = ["title", "button", *(one["id"] for one in notes), *looks]
        cite = [ident for ident in cite if ident != leave]
        more = dict(cards=self.CARDS, leave=("body",))
        return bike(none(*cite), *notes, text=text, **more)

    def test_a_long_carousel_without_an_offer_counts(self):
        cases = {
            "long": (self.carousel(), ABSENT),
            "short": (bike(none()), ABSENT),
        }
        self.every_route(cases, routes=BOTH)

    def test_control_one_piece_or_one_card_left_out_stays_unknown(self):
        cases = {
            "a piece of the text": (self.carousel("text-2"), UNKNOWN),
            "a card": (self.carousel("look-7"), UNKNOWN),
        }
        self.every_route(cases, routes=BOTH)


class Lines(Bikes):
    """B2 and B6. What was copied is compared as a whole, also over a full stop."""

    def test_a_full_stop_in_a_date_or_a_short_word_splits_no_offer(self):
        self.every_route(
            {
                "the last day": (
                    posted(
                        "Gratis Klingel bis 31. Dezember.",
                        "bis 31. Dezember",
                        amounts=[amount("context", "31. Dezember")],
                    ),
                    ("gift", "bis 31. Dezember"),
                ),
                "one day": (
                    posted(
                        "Gratis Klingel am 5. Mai.",
                        "am 5. Mai",
                        amounts=[amount("context", "5. Mai")],
                    ),
                    ("gift", "am 5. Mai"),
                ),
                "a short word": (
                    bike(
                        gift("Gratis Klingel inkl. Montage."),
                        text="Gratis Klingel inkl. Montage.",
                        others=["inkl. Montage"],
                    ),
                    ("gift", None),
                ),
            },
            routes=BOTH,
        )

    def test_control_a_restriction_in_the_copied_sentence_is_still_named(self):
        limit = "Nur für neue Gäste."
        cases = {}
        for sentence, condition in (
            (f"Gratis Klingel heute. {limit}", None),
            (f"Gratis Klingel bis 31. Dezember. {limit}", "bis 31. Dezember"),
        ):
            amounts = [amount("context", "31. Dezember")] if condition else []
            cases[sentence] = posted(sentence, condition, amounts=amounts)
        self.every_route({key: (row, MENTION) for key, row in cases.items()}, BOTH)
        for key in cases:  # The labels of the last route are still there.
            with self.subTest(key):
                self.says(self.label(self.names[key]), re.escape(limit))

    def test_the_reason_asks_for_the_whole_sentence_with_every_sign(self):
        cases = {
            "a sign left out": bike(
                gift("Free bell"),
                text="✅ Free bell\n✅ Free air",
                others=["✅ Free air"],
            ),
            "the end left out": bike(
                gift("Free bell"), text="Free bell with a tune-up on Fridays."
            ),
        }
        for key, row in self.reasons(cases).items():
            with self.subTest(key):
                self.says(row, "(?i)whole sentence", r"(?i)\b(every|each|all)\b.*sign")

    def test_a_mark_for_the_direction_changes_nothing(self):
        """Nobody sees it. Phones put it next to Arabic and Hebrew sentences."""
        arabic, open_ = "خصم 20% على أول صيانة.", "نفتح كل يوم."
        daily = "Open every day."
        want = "gift", None
        cases = {
            "right to left": (
                bike(
                    gift(arabic, amounts=[amount("saving", "20%")]),
                    text=f"\u200f{arabic}\u200f {open_}",
                    others=[open_],
                ),
                want,
            ),
            "left to right": (
                bike(gift(BELL), text=f"{BELL}\u200e {daily}", others=[daily]),
                want,
            ),
            "in the picture": (
                pictured(
                    arabic,
                    ocr("sign", quoted(f"{arabic}\u200f {open_}")),
                    amounts=[amount("saving", "20%", "sign")],
                    others=[open_],
                ),
                want,
            ),
            "control: none": (
                posted(arabic, others=[open_], amounts=[amount("saving", "20%")]),
                want,
            ),
        }
        self.every_route(cases, routes=BOTH)


class OwnWords(Bikes):
    """B2. An ocr or speech note holds only words of the ad."""

    def notes(self, more=", a big red sign on the wheel"):
        voice = note(
            "voice", "speech", f"{quoted('We open at nine.')}{more}", 1, None, (0, 3000)
        )
        return {
            "ocr": pictured(TODAY, ocr("sign", quoted(TODAY) + more)),
            "speech": bike(
                gift(TODAY), voice, text=TODAY, others=["We open at nine."], film=True
            ),
        }

    def test_the_reason_says_to_leave_own_words_out_of_the_note(self):
        for key, row in self.reasons(self.notes()).items():
            with self.subTest(key):
                self.says(
                    row, r"(?i)\bown words\b|words of your own", r"(?i)\bnotes?\b"
                )

    def test_control_only_a_note_without_own_words_counts(self):
        cases = {key: (row, MENTION) for key, row in self.notes().items()}
        for key, row in self.notes("").items():
            cases[f"control: {key}"] = row, ("gift", None)
        self.every_route(cases, routes=BOTH)


class Unhelped(Bikes):
    """B5. Older tests complete a label file by themselves. Here nobody does."""

    def test_control_what_a_reader_leaves_out_stays_open(self):
        silent = gift(TODAY)
        del silent["not_terms"]
        cases = {
            "no word on the other lines": (ad(silent, text=TODAY), MENTION),
            "no word on the picture": (posted(TODAY, looked=[]), MENTION),
            "no offer, no word on the picture": (bike(none(), looked=[]), UNKNOWN),
            "control": (posted(TODAY), ("gift", None)),
        }
        self.every_route(cases, routes=BOTH)


class Joined(Bikes):
    """B2. A second sentence in the copied one is a condition, or the offer waits.

    One wrong reading can't be caught: the condition holds the offer itself, and one
    other sentence is left. “Free bell today. New riders only.” with the first sentence
    as its condition looks the same as an honest “New riders only. Free bell today.”:
    two sentences, and the first one is the condition. Only the meaning differs, and the
    kit never reads that. If every joined copy waited, honest ones would too. So this is
    a known limit, and the person still sees all of the words.
    """

    LIMIT = "New riders only."
    GERMAN = "Gratis Klingel bis 31. Dezember."
    # The copied sentences, the condition, the other lines, and what has to be named.
    HIDDEN = {
        "the offer comes first": (f"{TODAY} {LIMIT}", None, [TODAY], [LIMIT]),
        "the offer comes last": (f"{LIMIT} {TODAY}", None, [TODAY], [LIMIT]),
        "nothing is explained": (f"{LIMIT} {TODAY}", None, [], [LIMIT]),
        "the restriction is called harmless": (
            f"{TODAY} {LIMIT}",
            None,
            [LIMIT],
            [LIMIT],
        ),
        "both are called harmless": (
            f"{TODAY} {LIMIT}",
            None,
            [TODAY, LIMIT],
            [LIMIT],
        ),
        "the offer is called the condition, and two are left": (
            f"{TODAY} {LIMIT} Not on Sunday.",
            TODAY,
            [],
            [LIMIT, "Not on Sunday."],
        ),
        "two restrictions": (
            f"{TODAY} {LIMIT} Not on Sunday.",
            None,
            [TODAY],
            [LIMIT, "Not on Sunday."],
        ),
        "one of two is the condition": (
            f"{TODAY} {LIMIT} Not on Sunday.",
            LIMIT,
            [TODAY],
            ["Not on Sunday."],
        ),
        "a date with a full stop": (
            f"{GERMAN} Nur für neue Gäste.",
            None,
            [GERMAN],
            ["Nur für neue Gäste."],
        ),
        "Japanese": (
            "ベル無料。新規の方のみ。",
            None,
            ["ベル無料。"],
            ["新規の方のみ。"],
        ),
    }

    def hidden(self):
        """Each of these ads, and one where the words stand in the picture."""
        cases = {
            key: bike(
                gift(
                    said,
                    limit,
                    amounts=[amount("context", "31. Dezember")]
                    if key == "a date with a full stop"
                    else [],
                ),
                text=said,
                others=others,
            )
            for key, (said, limit, others, _) in self.HIDDEN.items()
        }
        both = f"{TODAY} {self.LIMIT}"
        cases["in the picture"] = pictured(
            both, ocr("sign", quoted(both)), others=[TODAY]
        )
        return cases

    def test_a_second_sentence_that_is_no_condition_never_counts(self):
        cases = {key: (row, MENTION) for key, row in self.hidden().items()}
        self.every_route(cases, routes=BOTH)

    def test_a_new_ad_with_a_second_sentence(self):
        row = self.hidden()["the offer comes first"]
        self.assert_draft(self.draft(row), MENTION)

    def test_the_reason_names_it_and_asks_for_the_offer_alone(self):
        named = {key: some[-1] for key, some in self.HIDDEN.items()}
        named["in the picture"] = [self.LIMIT]
        for key, row in self.reasons(self.hidden()).items():
            with self.subTest(key):
                self.says(row, *map(re.escape, named[key]))
                alone = r"(?i)\b(only|just)\b[^.]*\bsentence\b[^.]*\boffer\b"
                self.assertRegex(row["why"], alone)

    def test_control_a_known_limit_hides_no_words_from_the_person(self):
        """See above. The label keeps the whole copied sentence next to its condition."""
        german = f"{self.GERMAN} Nur für neue Gäste."
        cases = {}
        for text, limit in (
            (f"{TODAY} {self.LIMIT}", TODAY),
            (german, "Gratis Klingel bis 31. Dezember"),
        ):
            terms = [amount("context", "31. Dezember")] if text == german else []
            cases[text] = bike(gift(text, limit, amounts=terms), text=text)
        for text, row in self.reasons(cases).items():
            with self.subTest(text):
                limit = cases[text]["offer"]["condition"]
                self.assertEqual(row["offer"]["full_sentence"], text)
                self.assertEqual(row["offer"]["condition"], limit)

    def test_control_the_offer_alone_or_with_its_condition_counts(self):
        cases = {}
        for offer, limit in (
            (TODAY, self.LIMIT),
            (self.GERMAN, "Nur für neue Gäste."),  # Its date is a condition too.
            ("ベル無料。", "新規の方のみ。"),
        ):
            space = "" if offer.endswith("。") else " "
            orders = [space.join(two) for two in ((offer, limit), (limit, offer))]
            terms = []
            if offer == self.GERMAN:
                terms = [
                    amount("context", "31. Dezember"),
                    amount("restriction", limit),
                ]
                limit = f"bis 31. Dezember\n{limit}"
            for text in orders:
                want = "gift", " ".join(limit.split())
                alone = gift(offer, limit, amounts=terms)
                joined = gift(text, limit, amounts=terms)
                cases[f"alone: {text}"] = bike(alone, text=text), want
                cases[f"joined: {text}"] = bike(joined, text=text), want
        short = "Gratis Klingel inkl. Montage."
        cases[short] = posted(short), ("gift", None)
        cases[short][0]["offer"]["not_terms"].append("inkl. Montage")
        self.every_route(cases, routes=BOTH)


class RealLines(Bikes):
    """B2. The kit can't tell whose words a note holds. So it never says to drop them."""

    LIMIT = "Not on Sunday."

    def test_the_hint_about_own_words_is_only_an_if(self):
        both = quoted(f"{TODAY} {self.LIMIT}")
        voice = note("voice", "speech", quoted(self.LIMIT), 1, None, (0, 3000))
        cases = {
            "ocr": pictured(TODAY, ocr("sign", both)),
            "speech": bike(gift(TODAY), voice, text=TODAY, film=True),
        }
        for key, row in self.reasons(cases).items():
            with self.subTest(key):
                self.says(row, re.escape(self.LIMIT), "(?i)condition")
                for said in re.split(r"(?<=[.!?”])\s+", row["why"]):
                    if re.search(r"(?i)\bown words\b|words of your own", said):
                        self.assertRegex(said, r"(?i)\b(if|unless|when)\b")


class ArabicMark(Bikes):
    """B6. Another mark for the direction that nobody sees."""

    OFFER, OPEN = "خصم 20% على أول صيانة.", "نفتح كل يوم."
    MARK = "\u061c"

    def test_an_arabic_letter_mark_changes_nothing(self):
        text = f"{self.MARK}{self.OFFER}{self.MARK} {self.OPEN}"
        more = dict(others=[self.OPEN])
        saving = [amount("saving", "20%")]
        want = "gift", None
        cases = {
            "in the post text": (
                bike(gift(self.OFFER, amounts=saving), text=text, **more),
                want,
            ),
            "in the picture": (
                pictured(
                    self.OFFER,
                    ocr("sign", quoted(text)),
                    amounts=[amount("saving", "20%", "sign")],
                    **more,
                ),
                want,
            ),
            "only in the label": (
                bike(
                    gift(f"{self.OFFER}{self.MARK}", amounts=saving),
                    text=f"{self.OFFER} {self.OPEN}",
                    **more,
                ),
                want,
            ),
        }
        self.every_route(cases, routes=BOTH)

    def test_control_the_mark_hides_no_restriction(self):
        limit = "للزبائن الجدد فقط."
        text = f"{self.OFFER} {self.MARK}{limit}{self.MARK}"
        cases = {
            "after the offer": (
                bike(gift(self.OFFER, amounts=[amount("saving", "20%")]), text=text),
                MENTION,
            ),
            "in the picture": (
                pictured(
                    self.OFFER,
                    ocr("sign", quoted(text)),
                    amounts=[amount("saving", "20%", "sign")],
                ),
                MENTION,
            ),
        }
        self.every_route(cases, routes=BOTH)
