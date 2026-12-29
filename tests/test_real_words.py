"""A quote counts if its whole words stand in that field, in that order. Fictional."""

import unicodedata
import unittest
from itertools import permutations, product

from src.creative_signal.quotes import differences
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


class Reading(unittest.TestCase):
    def good(self, *anchors, **options):
        found = unquoted(seen(*anchors), dict(COPY, **options))
        self.assertEqual(found, {}, anchors)

    def bad(self, *anchors, **options):
        found = unquoted(seen(*anchors), dict(COPY, **options))
        self.assertIn("need", found, anchors)
        return found["need"]


class Quotes(Reading):
    def test_part_one_uses_main_title_only_without_exported_headlines(self):
        anchor = ("headline", "“Give them an afternoon”")
        self.good(anchor)
        self.bad(anchor, cards=["Night class", "Weekend workshop"])
        self.bad(anchor, cards=["", "Give them an afternoon"])
        self.good(
            ("headline", "“Night class”"), cards=["Night class", "Weekend workshop"]
        )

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
        self.good(("headline", '"GIVE THEM, an afternoon"'))
        self.good(("headline", "Give them an afternoon with clay"))
        self.good(("headline", "“l’argile”"), headline="Aimez l'argile !")

    def test_languages_without_spaces_are_read_sign_by_sign(self):
        self.good(("headline", "「陶芸体験」"), headline="週末の陶芸体験をどうぞ")
        self.bad(("headline", "「体験…陶芸」"), headline="週末の陶芸体験をどうぞ")
        self.bad(("headline", "「無料」"), headline="週末の陶芸体験をどうぞ")

    MARKS = ("“{}”", '"{}"', "„{}“", "„{}”", "”{}”", "«{}»", "« {} »", "»{}«")
    MARKS += ("‘{}’", "'{}'", "‚{}‘", "「{}」", "『{}』", '“{}"')

    def test_every_quote_counts_whatever_marks_stand_around_it(self):
        """One true quote never hides a false one that is written another way."""
        for one, two in product(self.MARKS, repeat=2):
            true, false = one.format("Give them"), two.format("Free lessons")
            with self.subTest(one=one, two=two):
                self.good(("headline", f"{true} and {two.format('with clay')}"))
                for note in (f"{true} and {false}", f"{false}, then {true}."):
                    self.assertEqual(
                        self.bad(("headline", note))[1].strip(), "Free lessons"
                    )

    # Two signs that people type for one mark, and marks that a web page spells out.
    TYPED = ("<<{}>>", ",,{}''", "``{}''", "''{}''", "`{}'", "`{}`", "´{}´", "‘{}'")
    TYPED += ("&quot;{}&quot;", "&ldquo;{}&rdquo;", "&#39;{}&#39;", "&laquo;{}&raquo;")

    def named(self):
        """Every sign that Unicode calls a quotation mark, or that looks like one."""
        kinds = ("QUOTATION MARK", "CORNER BRACKET", "ANGLE BRACKET", "PRIME")
        odd = ("WITH DOT", "SUBSTITUTION", "CURVED", "DOTTED", "TRIPLE", "QUADRUPLE")
        for code in (
            *range(0x80, 0x3100),
            *range(0xFE10, 0xFFEF),
            *range(0x1F676, 0x1F679),
        ):
            name = unicodedata.name(chr(code), "")
            if any(k in name for k in kinds) and not any(k in name for k in odd):
                yield chr(code), name

    def test_no_kind_of_marks_hides_an_invented_quote(self):
        signs = [sign for sign, _ in self.named()]
        self.assertGreater(len(signs), 60)
        # Some people close a quote with the sign that opened it: »so».
        ends = [sign for sign in signs if sign not in "」』｣﹂﹄"]
        for mark in (*self.TYPED, *(sign + "{}" + sign for sign in ends)):
            with self.subTest(mark):
                for words in ("Free lessons", "90s lessons", "'til late", "em all"):
                    false = mark.format(words)
                    for note in (f"“Give them” and {false}", f"{false}, “Give them”."):
                        self.bad(("headline", note))

    def test_two_signs_that_belong_together_keep_a_true_quote_true(self):
        signs = {name: sign for sign, name in self.named()}
        pairs = [
            (sign, signs[other])
            for name, sign in signs.items()
            for other in (name.replace("LEFT", "RIGHT"), name.replace("TURNED ", ""))
            if other != name and other in signs
        ]
        self.assertGreater(len(pairs), 20)
        for left, right in (*pairs, *(m.split("{}") for m in self.TYPED)):
            with self.subTest(left + right):
                self.good(("headline", f"“Give them” and {left}with clay{right}, ok"))
                self.bad(("headline", f"“Give them” and {left}Free clay{right}, ok"))

    def test_a_quote_needs_no_space_before_it(self):
        self.bad(("headline", "“Give them” and says‘free lessons’"))
        self.good(("headline", "“Give them” and says‘with clay’"))

    def test_a_quote_that_nobody_closed_still_counts(self):
        for mark in '“„"«「『‘':
            self.bad(("headline", f"“Give them” and {mark}Free lessons"))
            self.good(("headline", f"“Give them” and {mark}with clay"))

    def test_an_apostrophe_is_no_quotation_mark(self):
        gift = dict(headline="Give them a potter’s gift.")
        for note in (
            "‘a potter’s gift’",
            "'a potter's gift'",
            "“a potter’s gift” is the person’s own words",
            "It’s for a friend: “Give them”",
            "“Give them” sounds like the ’90s",
            "“Give them” sounds like the '90s",
            "“Give them” is the potters’ idea, and it isn’t new",
        ):
            self.good(("headline", note), **gift)
        many = dict(headline="The potters’ gift is clay.")
        self.good(("headline", "‘The potters’ gift’"), **many)
        self.good(("headline", "‘The potters’ gift’ and ‘is clay’"), **many)
        self.assertEqual(
            self.bad(("headline", "‘The potters’ free lessons’"), **many)[1],
            "The potters’ free lessons",
        )

    APOSTROPHES = "'’‘´`′ʼ＇"

    def test_a_piece_of_a_word_with_an_apostrophe_is_no_word(self):
        """“We can” would say the opposite of an ad with “We can't”."""
        for one, two in product(self.APOSTROPHES, repeat=2):
            ad = dict(headline=f"We can{one}t fire it. Beginners don{one}t need tools.")
            with self.subTest(ad=one, note=two):
                for piece in ("We can", "Beginners don", "t need tools", "can fire"):
                    self.bad(("headline", f"“{piece}” says who it is for"), **ad)
                for whole in (f"We can{two}t fire", f"BEGINNERS don{two}t", "fire it"):
                    self.good(("headline", f"“{whole}” says who it is for"), **ad)
        self.bad(("headline", "“the 80”"), headline="Back to the 80's.")
        self.bad(("headline", "“refundable”"), headline="A non-refundable place.")
        self.good(("headline", "“Non-refundable”"), headline="A non‑refundable place.")

    def test_signs_that_belong_to_a_letter_are_no_end_of_a_word(self):
        """Vowel signs in Hindi, marks in Arabic, and the dot of a Turkish İ."""
        for word, piece in (
            ("मिट्टी", "मिट"),
            ("மண்பாண்டம்", "மண"),
            ("مَجّاني", "جاني"),
            ("می‌خواهم", "خواهم"),
            ("İSTANBUL", "stanbul"),
            ("Cafe\u0301s", "Cafe"),
        ):
            with self.subTest(word):
                self.good(("headline", f"“{word}”"), headline=f"Clay {word}, now")
                self.bad(("headline", f"“{piece}”"), headline=f"Clay {word}, now")

    def test_a_sign_for_more_or_less_belongs_to_its_amount(self):
        """Ages 8+ and ages 8 are two offers, and so are <5 and >5."""
        for said, other in (
            ("8+", "8"),
            ("$20+", "$20"),
            ("20%+", "20%"),
            ("<5", ">5"),
            ("< 5", "5"),
            ("≥5", "≤5"),
            ("~90", "90"),
        ):
            with self.subTest(said):
                self.good(("headline", f"“{said}”"), headline=f"Clay {said}, now")
                self.bad(("headline", f"“{other}”"), headline=f"Clay {said}, now")
                self.bad(("headline", f"“{said}”"), headline=f"Clay {other}, now")
        self.good(("headline", "“1+1 free”"), headline="Clay 1+1 free")

    def test_a_french_article_is_a_word_of_its_own(self):
        ad = dict(headline="Aimez l’argile, dell'acqua et qu’elle n’est pas d’ici.")
        for piece in ("argile", "l'argile", "Aimez l’argile", "acqua", "ici"):
            self.good(("headline", f"« {piece} »"), **ad)
        self.bad(("headline", "« est pas »"), **ad)  # It leaves out the “not”.

    def test_an_inch_sign_is_no_quotation_mark(self):
        bowl = dict(headline='A 10" bowl in one hour.')
        self.good(("headline", '“A 10" bowl” names a size'), **bowl)
        self.good(("headline", '"A 10" bowl"'), **bowl)
        self.good(("headline", 'The 10" is a size: "in one hour"'), **bowl)
        self.bad(("headline", '"A 10" vase"'), **bowl)
        self.good(("headline", '"A 10" and "bowl"'), headline="A 10, bowl.")


class Amounts(Reading):
    """A number with its sign is one word. Half of it is another number."""

    DIFFERENT = (
        *("20", "$20", "€20", "£20", "¥20", "₺20", "20%", "20‰", "20°", "-20%", "+20%"),
        *("2", "200", "20k", "20x", "20.5", "20,5", "0.20", "$.20", "20-30%", "30%"),
        *(
            "$1",
            "$1,000",
            "$1.00",
            "1,000",
            "1000",
            "000",
            "$2",
            "$20k",
            "1/20",
            "20/7",
        ),
        *("20:30", "20円", "20万円", "120", "$120", "2020", "1st", "1"),
    )

    def test_every_amount_is_only_itself(self):
        for said, quoted in permutations(self.DIFFERENT, 2):
            ad = dict(headline=f"Save {said} now, and come in.")
            with self.subTest(said=said, quoted=quoted):
                for note in (f"“Save {quoted}”", f"“{quoted} now”", f"“{quoted}”"):
                    self.bad(("headline", note), **ad)

    def test_the_same_amount_counts_with_other_spaces_and_letters(self):
        for said in self.DIFFERENT:
            ad = dict(headline=f"Save {said} now, and come in.")
            for note in (
                f"“SAVE {said}”",
                f"“{said}, now”",
                f"‘{said}’",
                f"«{said} now»",
            ):
                self.good(("headline", note), **ad)
        for same in (
            ("20%", "20 %", "20\u00a0%", "２０％"),
            ("$20", "$ 20", "＄20"),
            ("20€", "20 €", "€20", "€ 20", "20\u202f€"),
            ("20–30%", "20-30%", "20-30 %"),
            ("−20%", "-20%"),
            ("1 000 €", "1\u202f000 €", "1\u00a0000\u00a0€"),
        ):
            for said, quoted in product(same, repeat=2):
                with self.subTest(said=said, quoted=quoted):
                    self.good(("headline", f"“{quoted}”"), headline=f"Now {said}.")

    def test_two_amounts_stay_apart(self):
        ad = dict(headline="From $20 to €30, or 40% and 50 in 2026, 12 classes.")
        for note in (
            "$20",
            "€30",
            "or 40%",
            "50 in 2026",
            "2026, 12 classes",
            "12 classes",
        ):
            self.good(("headline", f"“{note}”"), **ad)
        for note in ("€20", "30%", "40", "$50", "20 to 30"):
            self.bad(("headline", f"“{note}”"), **ad)
        self.bad(("headline", "“000 €”"), headline="Now 1 000 € less.")
        self.bad(("headline", "“555 0123”"), headline="Call 604 555 0123.")


class Literal(Reading):
    """A number is what the ad shows. The kit never puts another one together."""

    def test_a_fraction_keeps_its_whole_number(self):
        for said, wrong in (
            (
                "2½ hours",
                ("21/2 hours", "½ hours", "2 hours", "2.5 hours", "21⁄2 hours"),
            ),
            ("2 ½ hours", ("½ hours", "21/2 hours", "2 hours")),
            ("2 1/2 hours", ("1/2 hours", "21/2 hours", "2 hours")),
            ("¾ price", ("3/4 of the price", "4 price", "¼ price")),
            ("½ price", ("1 price", "2 price", "price ½")),
            ("$2½ off", ("2½ off", "$21/2 off", "$2 off")),
        ):
            ad = dict(headline=f"Clay for {said}, today")
            with self.subTest(said):
                self.good(("headline", f"“{said}”"), **ad)
                for other in wrong:
                    self.bad(("headline", f"“{other}”"), **ad)
        self.good(("headline", "“2½ hours”"), headline="Kids get 2 ½ hours.")

    def test_raised_digits_are_no_plain_ones(self):
        for said, wrong in (
            ("$29⁹⁹", ("$2999", "$29", "$29.99", "2999", "⁹⁹")),
            ("10² tiles", ("102 tiles", "10 tiles")),
            ("20 m²", ("20 m2", "20 m", "20 m³")),
            ("20 ㎡", ("20 m2", "20 m²", "20 ㎥")),
            ("10⁻³ g", ("10-3 g", "10³ g", "103 g", "10 g")),
            ("CO₂ free", ("CO2 free", "CO free")),
            ("Step ①", ("Step 1", "Step ②")),
        ):
            ad = dict(headline=f"Now {said} here")
            with self.subTest(said):
                self.good(("headline", f"“{said}”"), **ad)
                for other in wrong:
                    self.bad(("headline", f"“{other}”"), **ad)

    def test_a_count_and_a_unit_are_not_one_number(self):
        ad = dict(headline="Includes 3 100% cotton aprons for your class.")
        for note in ("3 100% cotton", "100% cotton aprons", "Includes 3"):
            self.good(("headline", f"“{note}”"), **ad)
        for note in ("3100%", "3100% cotton", "2 100% cotton", "00% cotton", "3,100%"):
            self.bad(("headline", f"“{note}”"), **ad)

    def test_nobody_knows_if_a_space_joins_two_numbers(self):
        """Two bags of 500 g, or 2,500 g. Only all of it says what the ad says."""
        for said, wrong in (
            ("2 500 g", ("2500 g", "500 g", "2", "2,500 g")),
            ("2 500 €", ("2500 €", "500 €", "€500")),
            ("12 000 people", ("12000 people", "000 people", "12")),
        ):
            ad = dict(headline=f"Now {said} here")
            with self.subTest(said):
                self.good(("headline", f"“{said}”"), **ad)
                for other in wrong:
                    self.bad(("headline", f"“{other}”"), **ad)
        for space in ("\u00a0", "\u202f", "\u2009", " "):
            price = dict(headline=f"Now 1{space}000{space}€ here")
            for other in ("\u00a0", "\u202f", " "):
                self.good(("headline", f"“1{other}000 €”"), **price)
            self.bad(("headline", "“000 €”"), **price)
        # With such a space it's one number, also with a percent sign.
        whole = dict(headline="Now 1\u202f100\u202f% here")
        self.good(("headline", "“1 100 %”"), **whole)
        self.bad(("headline", "“100 %”"), **whole)

    def test_a_sign_counts_with_any_space(self):
        for space in ("", " ", "  ", "\u00a0", "\t", " \n "):
            ad = dict(headline=f"Book for ages >{space}8 now")
            with self.subTest(repr(space)):
                for note in ("> 8", ">8", "ages >  8"):
                    self.good(("headline", f"“{note}”"), **ad)
                for note in ("< 8", "8", "ages 8", ">= 8", "≥ 8", "> 80"):
                    self.bad(("headline", f"“{note}”"), **ad)

    def test_a_sign_between_two_numbers_counts(self):
        for one, two in permutations(("2 × 4", "2 + 4", "2 ÷ 4", "2 = 4", "2 4"), 2):
            self.good(("headline", f"“{one}”"), headline=f"Now {one} here")
            self.bad(("headline", f"“{one}”"), headline=f"Now {two} here")

    def test_a_difference_shows_what_stands_there(self):
        for one, two, said in (
            ("Kids get 1½ hours", "Kids get 2½ hours", ("1½", "2½")),
            ("Now $19⁹⁹ each", "Now $29⁹⁹ each", ("$19⁹⁹", "$29⁹⁹")),
            ("Ages >  8", "Ages <  8", (">  8", "<  8")),
            ("Has 2 100% wool", "Has 3 100% wool", ("2", "3")),
            ("Get 2 500 g", "Get 3 500 g", ("2 500", "3 500")),
            ("Get 2 500 g", "Get 2500 g", ("2 500", "2500")),
            ("From € 20", "From € 30", ("€ 20", "€ 30")),
            ("20 m² here", "20 m³ here", ("m²", "m³")),
            ("2 × 4 clay", "2 + 4 clay", ("×", "+")),
            ("You can’t go", "You can go", ("can’t", "can")),
        ):
            with self.subTest(two):
                self.assertEqual(differences(one, two), [said])
                self.assertEqual(differences(two, one), [said[::-1]])

    def test_the_same_offer_in_another_spelling_is_no_difference(self):
        for one, two in (
            ("Now 20 €", "Now €20"),
            ("Now 1\u202f000 €", "Now 1 000 €"),
            ("Save 20 %", "Save 20%"),
            ("Ages 8+", "ages ８+"),
            ("Ages 8+", "ages 8﹢"),
            ("You can’t", "You can't"),
            ("Now $1,000", "now $ 1,000"),
            ("2½ hours", "2 ½ hours"),
        ):
            with self.subTest(one):
                self.assertEqual(differences(one, two), [])


if __name__ == "__main__":
    unittest.main()
