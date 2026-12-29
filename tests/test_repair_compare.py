"""Comparisons that only certify what the ads really say. Cases C1 to C5.

Two ways lead here: a folder with pictures and copy.csv, and two saved ads. Each case
uses the real command. All ads are fictional.
"""

import json
import re
import shutil
import unicodedata

import ads_folder as made
import new_case
import test_folder_compare as folders
from src.creative_signal import quotes
from test_folder_compare import A, B, C, D, E, FLASK, PNG, visible

LONG_HAUL = "A pen for long days."
# The quote says the opposite of the sentence it is cut from.
CUT = (
    ("It won", "It won’t last 80 hours."),
    ("It won", "It won't last 80 hours."),
    ("You can", "You can’t get 80 hours from one charge."),
    ("You can", "You can't get 80 hours from one charge."),
    ("The glaze is", "The glaze isn’t food safe."),
    ("They do", "They don't fade in the sun."),
)
JOINER = "\u2060"  # Nobody sees it. It only keeps a line from breaking there.


def same_letters(text):
    """An é in one sign or in two is one letter. Everything else stays apart."""
    return unicodedata.normalize("NFC", text)


class Quoted:
    def shown(self, text, said):
        self.assertIn(same_letters(text), same_letters(said))

    def not_checked(self, said, why="A clipped phrase counts as checked"):
        if said is not None:
            self.fail(why)


class Folder(Quoted, folders.Folder):
    """a.png has the words of the case. The other two ads stay as they are."""

    def reply(self, job, *more, **changes):
        """An ad that has no headline is read by its picture."""
        reply = super().reply(job, *more, **changes)
        for ad, row in zip(job["ads"], reply["ads"]):
            if not ad["headline"]:
                row["evidence"] = dict(part=1, detail="A flask on a plain ground")
        return reply

    def words(self, field, text):
        ours = dict(zip(folders.FIELDS, FLASK[A])) | {field: text}
        self.put(a=tuple(ours.values()))
        return self.packet()

    def quoting(self, job, field, quote, place="evidence"):
        reply, point = self.reply(job), dict(field=field, quote=quote)
        reply["ads"][0][place] = [point] if place == "terms" else point
        return reply

    def outcome(self, field, quote, text, place="evidence"):
        """The checked answer, or None if the kit refused this very quote."""
        reply = self.quoting(self.words(field, text), field, quote, place)
        try:
            return visible(self.review(reply)["answer"])
        except ValueError as problem:
            self.assertRegex(str(problem), r"(?i)\bquote", "Refused for another reason")
            return None

    def honest(self, field, quote, text, sentence=None, place="evidence"):
        """Either it asks for another quote, or it shows the whole sentence."""
        said = self.outcome(field, quote, text, place)
        if said is not None:
            self.shown(sentence or text, said)
        return said

    def accepted(self, field, quote, text, sentence=None, place="evidence"):
        said = self.outcome(field, quote, text, place)
        self.assertIsNotNone(said, f"A true quote was refused: {quote}")
        self.shown(sentence or text, said)
        return said


class Saved(Quoted, new_case.Base):
    """Two saved ads: the case, and ad-001 next to it."""

    OTHER = "Four people at one table."

    def load(self, *rows):
        """Each row is a headline, a text and maybe the headlines of the cards."""
        ads = [made.ad(1, Headline=self.OTHER, **{"Post text": "Bring your friends."})]
        for n, (headline, text, *cards) in enumerate(rows, 2):
            more = {"Card headlines": "|".join(cards)} if cards else {}
            if cards:
                more["Files"] = "|".join(f"card-{n}-{k}.png" for k in range(len(cards)))
            ads.append(made.ad(n, Headline=headline, **{"Post text": text}, **more))
        made.write(
            self.ads, ads, [d for n in range(1, len(ads) + 1) for d in made.days(n)]
        )
        self.confirm()

    def job(self, n=2):
        return self.run_kit("compare-ads", f"ad-{n:03d}", "ad-001")

    def answer_for(self, job, point, **changes):
        right = dict(field="headline", quote=self.OTHER)
        reply = dict(code=job["code"], promise="different", template="unclear")
        reply |= dict(left=point, right=right, why="One is for groups.") | changes
        path = self.home / "review.json"
        path.write_text(json.dumps(reply, ensure_ascii=False), encoding="utf8")
        return path

    def review(self, point, n=2):
        path = self.answer_for(self.job(n), point)
        return self.run_kit("compare-ads", f"ad-{n:03d}", "ad-001", "--review", path)

    def outcome(self, point, n=2):
        """What it says about the pair, or None if the kit refused this very quote."""
        try:
            return json.dumps(self.review(point, n), ensure_ascii=False)
        except ValueError as problem:
            self.assertRegex(str(problem), r"(?i)\bquote", "Refused for another reason")
            return None


class C1Folder(Folder):
    def test_C1_a_cut_through_a_contraction_is_refused_in_every_field(self):
        for quote, text in CUT:
            for field in folders.FIELDS:
                with self.subTest(text=text, field=field):
                    said = self.outcome(field, quote, text)
                    self.not_checked(said, "A clipped phrase counts as checked")

    def test_C1_a_cut_through_a_contraction_is_no_term(self):
        for quote, text in CUT:
            for field in ("headline", "text"):
                with self.subTest(text=text, field=field):
                    said = self.outcome(field, quote, text, place="terms")
                    self.not_checked(said, "A clipped term counts as checked")

    def test_C1_a_sign_nobody_sees_does_not_hide_the_cut(self):
        text = f"It won{JOINER}’t last 80 hours."
        self.not_checked(self.outcome("headline", "It won", text))

    def test_C1_the_whole_contraction_is_a_true_quote(self):
        """Control."""
        for text in ("It won’t last 80 hours.", "You can't wash it hot."):
            for quote in (text, " ".join(text.split()[:3]).rstrip(".")):
                with self.subTest(quote):
                    self.accepted("headline", quote, text)
                    self.accepted("text", quote, text, place="terms")

    def test_C1_a_product_named_Winner_is_a_name(self):
        """Control. No list of forbidden words may come back."""
        said = self.accepted(
            "headline", "Winner", "Winner keeps tea hot for nine hours."
        )
        self.assertIn("Winner", said)
        self.accepted("button", "Get the Winner", "Get the Winner")


class C1Saved(Saved):
    def test_C1_a_cut_through_a_contraction_is_refused_for_saved_ads(self):
        self.load(
            *((LONG_HAUL, text) for _, text in CUT),
            *((text, LONG_HAUL) for _, text in CUT),
        )
        for k, (quote, text) in enumerate(CUT * 2):
            field = "text" if k < len(CUT) else "headline"
            with self.subTest(text=text, field=field):
                said = self.outcome(dict(field=field, quote=quote), k + 2)
                self.not_checked(said, "A clipped phrase counts as checked")

    def test_C1_a_cut_through_a_contraction_is_refused_on_a_card(self):
        cards = ("It won’t chip.", "You can't lose the lid.")
        self.load((LONG_HAUL, "Two cards.", *cards))
        for part, quote in enumerate(("It won", "You can"), 1):
            with self.subTest(quote):
                point = dict(field="card", part=part, quote=quote)
                self.not_checked(self.outcome(point))

    def test_C1_whole_phrases_and_a_name_are_true_quotes_for_saved_ads(self):
        """Control."""
        self.load(
            (
                "Winner writes for a year.",
                "It won’t dry out. You can't break the clip.",
            ),
            (LONG_HAUL, "Two cards.", "The Winner set.", "It won’t leak."),
        )
        for point, n in (
            (dict(field="headline", quote="Winner"), 2),
            (dict(field="text", quote="It won’t dry out."), 2),
            (dict(field="text", quote="You can't break the clip"), 2),
            (dict(field="card", part=1, quote="Winner"), 3),
            (dict(field="card", part=2, quote="It won’t leak"), 3),
        ):
            with self.subTest(point):
                self.assertEqual(self.review(point, n)["assessment"]["left"], point)


YES_AND_NO = (
    ("free trial", "Get a free trial today. The basic plan has no free trial."),
    ("Ücretsiz deneme", "Ücretsiz deneme bugün var. Ücretsiz deneme yarın yok."),
    ("leaks", "Never leaks. Other bottles say so, but this one leaks."),
)
NO_TRIAL = ("free trial", "No free trial available.")


class C2Folder(Folder):
    def test_C2_a_denial_is_shown_around_the_fragment(self):
        """Control. The reader sees the no."""
        for place in ("evidence", "terms"):
            with self.subTest(place):
                self.honest("text", *NO_TRIAL, place=place)
        self.honest(
            "headline",
            "refund",
            "Read this first. There is no refund.",
            "There is no refund.",
        )
        self.honest("headline", "無料", "体験は無料ではありません。")

    def test_C2_fragment_in_two_opposite_sentences(self):
        for quote, text in YES_AND_NO:
            for place in ("evidence", "terms"):
                with self.subTest(quote=quote, place=place):
                    job = self.words("text", text)
                    reply = self.quoting(job, "text", quote, place)
                    with self.assertRaisesRegex(
                        ValueError, r"(?i)long|more words|which"
                    ):
                        self.review(reply)

    def test_C2_a_longer_quote_settles_which_sentence_it_is(self):
        """Control. Only its own sentence is shown, not the friendlier one."""
        yes, no = "Get a free trial today.", "The basic plan has no free trial."
        said = self.accepted("text", "no free trial", f"{yes} {no}", no)
        self.assertNotIn(yes, said)
        said = self.accepted("text", yes, f"{yes} {no}", yes)
        self.assertNotIn(no, said)

    def test_C2_the_same_words_in_another_field_are_no_second_place(self):
        """Control."""
        self.put(a=("Free trial for a week.", "Free trial, no card needed.", "Start"))
        reply = self.quoting(self.packet(), "headline", "Free trial")
        self.assertIn("Free trial for a week.", visible(self.review(reply)["answer"]))

    def test_C2_the_sentence_comes_from_the_place_that_counts(self):
        """Control. The first place in the text is only a part of another word."""
        text = "It won’t rust. It won a design prize in May."
        said = self.accepted("text", "It won", text, "It won a design prize in May.")
        self.assertNotIn("rust", said)
        text = "Save $1,000 a year. Or take $1 off today."
        said = self.accepted("text", "$1", text, "Or take $1 off today.")
        self.assertNotIn("$1,000", said)

    def test_C2_a_part_of_a_number_or_word_is_not_shown_as_the_whole(self):
        for name, quote, text in (
            ("a decimal without its zero", "5 litres", "Holds only .5 litres."),
            ("thousands with a firm space", "000 steps", "Good for 10\u202f000 steps."),
            ("a fraction", "2 cups", "Holds 1/2 cups."),
            ("a currency sign", "75 for the set", "€75 for the set."),
            ("a hyphen that never breaks", "toxic glaze", "Non\u2011toxic glaze."),
            ("a Persian word with its joiner", "خواهم", "می\u200cخواهم"),
            ("an accent of its own", "Rose", "Rose\u0301 for two."),
        ):
            with self.subTest(name):
                self.honest("headline", quote, text)

    def test_C2_the_parts_that_were_refused_before_stay_refused(self):
        """Control."""
        for quote, text in (
            ("Only 4", "Only 4.5 litres fit."),
            ("5 litres", "Only 1,5 litres fit."),
            ("Save $1", "Save $1,000 this year."),
            ("Save 20", "Save 20% this week."),
            ("Save 20", "Save 20\u202f% this week."),
            ("Lead", "Lead-free clay."),
            ("toxic glaze", "Non-toxic glaze."),
            ("Holds 1", "Holds 1½ litres."),
        ):
            with self.subTest(text):
                self.assertIsNone(self.outcome("headline", quote, text))

    TRUE = (
        ("argile", "L’argile est comprise."),
        ("Essai gratuit", "Essai gratuit pendant 7 jours."),
        ("İlk ders", "İlk ders ücretsiz."),
        ("เรียนฟรี", "ทดลองเรียนฟรีวันนี้"),
        ("無料", "初回の体験は無料です。"),
        ("می\u200cخواهم", "می\u200cخواهم یاد بگیرم."),
        ("$38.75", "A set for $38.75 only."),
        ("20%", "Save 20% this week."),
        ("4.5 litres", "Only 4.5 litres fit."),
        ("Lead-free", "Lead-free clay."),
        (f"80{JOINER}hours", f"Runs for 80{JOINER}hours."),
    )

    def test_C2_true_quotes_in_many_languages_and_amounts(self):
        """Control. The words come back with every sign the ad has."""
        for quote, text in self.TRUE:
            for place in ("evidence", "terms"):
                with self.subTest(quote=quote, place=place):
                    self.accepted("headline", quote, text, place=place)

    def test_C2_locate_gives_the_place_in_the_original_text(self):
        """The named interface. Old copies have no such function."""
        locate = getattr(quotes, "locate", None)
        self.assertTrue(callable(locate), "quotes.locate isn’t there")
        for quote, text in self.TRUE:
            with self.subTest(quote):
                places = [tuple(place) for place in locate(quote, text)]
                self.assertEqual([text[a:b] for a, b in places], [quote])
        text = "It won’t rust. It won a prize."
        self.assertEqual([tuple(p) for p in locate("It won", text)], [(15, 21)])
        self.assertEqual(len([*locate("free trial", YES_AND_NO[0][1])]), 2)
        for quote, text in (
            *CUT,
            ("Save 20", "Save 20% now."),
            ("Save 20", f"Save 20{JOINER}% now."),
            ("Lead", "Lead\u2011free clay."),
            ("می", "می\u200cخواهم"),
            ("Free tote", "Free mug."),  # Nearly right is not right.
        ):
            with self.subTest(text):
                self.assertEqual([*locate(quote, text)], [])


class C2Saved(Saved):
    def test_C2_a_denial_is_shown_around_the_fragment_for_saved_ads(self):
        quote, text = NO_TRIAL
        self.load(
            (LONG_HAUL, text), (text, LONG_HAUL), (LONG_HAUL, "Cards.", text, "Two.")
        )
        for n, point in (
            (2, dict(field="text", quote=quote)),
            (3, dict(field="headline", quote=quote)),
            (4, dict(field="card", part=1, quote=quote)),
        ):
            with self.subTest(point):
                said = self.outcome(point, n)
                if said is not None:
                    self.shown(text, said)

    def test_C2_fragment_in_two_opposite_sentences_for_saved_ads(self):
        self.load(*((LONG_HAUL, text) for _, text in YES_AND_NO))
        for n, (quote, text) in enumerate(YES_AND_NO, 2):
            with self.subTest(quote):
                said = self.outcome(dict(field="text", quote=quote), n)
                self.not_checked(said, "Nobody asked which of the two sentences it is")

    def test_C2_parts_of_numbers_and_words_for_saved_ads(self):
        cases = (
            ("Only 4", "Only 4.5 litres fit."),
            ("Save $1", "Save $1,000 this year."),
            ("Save 20", "Save 20% this week."),
            ("75 for the set", "€75 for the set."),
            ("toxic glaze", "Non-toxic glaze."),
            ("ink", "Pink pens."),
        )
        self.load(*((LONG_HAUL, text) for _, text in cases))
        for n, (quote, text) in enumerate(cases, 2):
            with self.subTest(text):
                said = self.outcome(dict(field="text", quote=quote), n)
                if said is not None:
                    self.shown(text, said)

    def test_C2_true_quotes_in_many_languages_for_saved_ads(self):
        """Control."""
        cases = C2Folder.TRUE
        self.load(*((LONG_HAUL, text) for _, text in cases))
        for n, (quote, text) in enumerate(cases, 2):
            with self.subTest(quote):
                point = dict(field="text", quote=quote)
                self.assertEqual(self.review(point, n)["assessment"]["left"], point)


NO_TEST = r"(?i)\bno\b[^.\n]{0,40}\b(test|change)\b"


class C3(Folder):
    """What a next test starts from has to be known, and it has to change something."""

    def propose(self, change, to, **words):
        self.put(**words)
        reply = self.reply(self.packet())
        self.review(reply)  # Only the test can be wrong after this.
        reply["next_test"] = dict(file=A, change=change, to=to, why="Only this moves")
        return self.review(reply)

    def test_C3_a_blank_start_supports_no_test(self):
        for n, field in enumerate(folders.FIELDS):
            for blank in ("", "   "):
                words = [*FLASK[A]]
                words[n] = blank
                for to in ("Something new", "none"):
                    with self.subTest(field=field, blank=blank, to=to):
                        with self.assertRaisesRegex(ValueError, rf"(?i)\b{field}\b"):
                            self.propose(field, to, a=tuple(words))

    def test_C3_from_none_to_none_is_no_test(self):
        for n, field in enumerate(folders.FIELDS):
            words = [*FLASK[A]]
            words[n] = "none"
            for to in ("none", "None", " NONE "):
                with self.subTest(field=field, to=to), self.assertRaises(ValueError):
                    self.propose(field, to, a=tuple(words))

    def test_C3_signs_nobody_sees_are_no_change(self):
        for to in (
            "See the flask\u200b",
            f"See{JOINER} the flask",
            "\ufeffSee the flask",
        ):
            with self.subTest(to), self.assertRaises(ValueError):
                self.propose("button", to)

    def test_C3_the_same_words_with_other_spaces_are_no_change(self):
        """Control. So is another way to write the same letter."""
        for to in (
            "See the flask",
            " See  the flask ",
            "See\u00a0the flask",
            "See the\nflask",
        ):
            with self.subTest(to), self.assertRaises(ValueError):
                self.propose("button", to)
        name = "Très chaud"
        words = (name, *FLASK[A][1:])
        for form in ("NFD", "NFC"):
            with self.subTest(form), self.assertRaises(ValueError):
                self.propose("headline", unicodedata.normalize(form, name), a=words)

    def test_C3_from_none_to_a_real_button(self):
        """Control. A known absence is a fine start, and so is the way back."""
        found = self.propose("button", "Hold the flask", a=(*FLASK[A][:2], "none"))
        self.assertIn("Hold the flask", visible(found["answer"]))
        self.propose("button", "none")

    def test_C3_a_real_change_of_known_words(self):
        """Control."""
        found = self.propose("headline", "Nine hours of hot tea.")
        self.assertEqual(found["assessment"]["next_test"]["change"], "headline")

    def test_C3_no_supported_test_yet_is_an_honest_answer(self):
        self.put(a=(*FLASK[A][:2], ""))
        reply = self.reply(self.packet()) | dict(next_test=None)
        try:
            found = self.review(reply)
        except ValueError as problem:
            self.fail(f"An honest null was refused: {problem}")
        self.assertIsNone(found["assessment"]["next_test"])
        said = visible(found["answer"])
        self.assertRegex(said, NO_TEST)
        self.assertNotRegex(said, r"(?i)start from|change only")

    def test_C3_the_request_says_that_null_is_allowed(self):
        self.put()
        job = self.packet()
        allowed = " ".join(f"{k}: {v}" for k, v in job["allowed"].items())
        said = f"{job['instructions']} {allowed}"
        self.assertRegex(said, r"(?i)(test[^.]*\bnull\b|\bnull\b[^.]*test)")


CLAIM = "This ad wins on conversion rate"
READER = r"(?i)\bassistant\b|\breader\b"
OPEN = (
    r"(?i)\bunchecked\b|\bunverified\b|\bnot (been |yet )?(checked|verified)\b"
    r"|n[’']t (been |yet )?(check|checked|verify|verified)\b|\bno (results|numbers)\b"
)


class C4(Folder):
    def swapped(self):
        """a.png and c.png have the same words. Only the picture file is another one."""
        self.put(c=FLASK[A])
        (self.folder / C).write_bytes(
            folders.png(
                folders.card("Now $19. Iced coffee", shape="cup", hue="#7A2D76")
            )
        )
        return self.packet()

    def test_C4_a_swapped_picture_is_no_certified_single_change(self):
        job = self.swapped()
        pair = self.pair(job, A, C)
        self.assertEqual(pair["changed"], ["picture"])
        self.assertIsNot(pair["one_change"], True)
        for name, said in (
            ("files", job["answer"]),
            ("read", self.review(self.reply(job))["answer"]),
        ):
            with self.subTest(name):
                self.assertNotRegex(
                    visible(said), r"(?i)only one thing changed|can be a clean test"
                )

    def test_C4_a_swapped_picture_is_a_named_difference(self):
        """Control."""
        said = visible(self.swapped()["answer"])
        line = next(row for row in said.split("\n") if A in row and C in row)
        self.assertRegex(line, r"(?i)picture")

    def test_C4_one_changed_text_is_still_one_change(self):
        """Control."""
        for n, field in enumerate(folders.FIELDS):
            with self.subTest(field):
                words = [*FLASK[A]]
                words[n] = "Other words here"
                self.put(c=tuple(words))
                shutil.copyfile(self.folder / A, self.folder / C)
                pair = self.pair(self.packet(), A, C)
                self.assertEqual((pair["changed"], pair["one_change"]), ([field], True))

    def test_C4_a_test_of_the_picture_is_not_sold_as_one_change(self):
        reply = self.reply(self.swapped())
        reply["next_test"] = dict(
            file=A, change="picture", to="A steaming cup", why="It shows heat"
        )
        said = visible(self.review(reply)["answer"])
        self.assertNotRegex(said, r"(?i)only the picture\b(?! file)")

    def reasons(self, text):
        """The fields where a reader says why, or describes the look."""

        def why(reply):
            for pair in reply["pairs"]:
                pair["why"] = text

        def opening(reply):
            for ad in reply["ads"]:
                ad["opening"] = text

        def test_why(reply):
            reply["next_test"]["why"] = text

        return dict(why=why, opening=opening, next_test_why=test_why)

    def readings(self, text):
        """The fields that hold what a reader sees or suggests."""

        def promise(reply):
            for ad in reply["ads"]:
                ad["promise"] = text

        def detail(reply):
            for ad in reply["ads"]:
                ad["evidence"] = dict(part=1, detail=text)

        def to(reply):
            reply["next_test"]["to"] = text

        return dict(promise=promise, detail=detail, next_test_to=to)

    def saved_answer(self, change):
        """The same review twice: the reply, and the file that --output makes."""
        self.put()
        reply = self.reply(self.packet())
        change(reply)
        out = self.home / f"answer-{len([*self.home.iterdir()])}.md"
        found = self.review(reply, "--output", out)
        self.assertEqual(out.read_text("utf8").strip(), found["answer"].strip())
        return found, out.read_text("utf8")

    def test_C4_a_reason_never_enters_the_checked_answer(self):
        for text in (CLAIM, "Best cost per booking of the three, by far"):
            for name, change in self.reasons(text).items():
                with self.subTest(field=name, text=text):
                    found, markdown = self.saved_answer(change)
                    self.assertNotIn(text, visible(found["answer"]))
                    self.assertNotIn(text, visible(markdown))

    def test_C4_a_claim_in_a_reading_is_marked_as_unchecked_where_it_stands(self):
        """An observation may stay in the answer if its own line or heading says whose
        it is and that nobody checked it. A note at the end is too far away."""
        for name, change in self.readings(CLAIM).items():
            with self.subTest(name):
                found, markdown = self.saved_answer(change)
                for said in (found["answer"], markdown):
                    heading = ""
                    for line in visible(said).split("\n"):
                        heading = line if re.match(r"\*\*|#", line) else heading
                        if CLAIM in line:
                            self.assertRegex(f"{heading} {line}", READER)
                            self.assertRegex(f"{heading} {line}", OPEN)

    def test_C4_what_a_reader_wrote_stays_available_apart(self):
        """Control. It is kept as an interpretation, in full."""
        for name, change in {**self.reasons(CLAIM), **self.readings(CLAIM)}.items():
            with self.subTest(name):
                found, _ = self.saved_answer(change)
                self.assertEqual(found["source"], "Assistant interpretation")
                self.assertIn(CLAIM, json.dumps(found["assessment"]))

    def test_C4_the_words_of_an_ad_are_shown_even_if_they_brag(self):
        """Control. It is the ad that says so, and the quote is exact."""
        for words in ("Winner keeps tea hot.", "The best flask we ever made."):
            with self.subTest(words):
                self.accepted("headline", words, words)


class C5Folder(Folder):
    def test_C5_every_pair_of_three_four_and_five_files(self):
        """Control."""
        for names, pairs in (((C, A, B), 3), ((B, D, A, C), 6), ((E, C, A, B, D), 10)):
            with self.subTest(len(names)):
                self.put(*names)
                job = self.sound(self.packet())
                found = self.review(self.reply(job))
                self.assertEqual(
                    (len(job["pairs"]), len(found["pairs"])), (pairs, pairs)
                )
                self.assertEqual(len(found["assessment"]["pairs"]), pairs)

    def test_C5_a_reading_that_leaves_out_a_pair_or_an_ad(self):
        """Control."""
        self.put(A, B, C, D)
        for key in ("pairs", "ads"):
            with self.subTest(key):
                reply = self.reply(self.packet())
                reply[key].pop()
                self.not_accepted(reply)

    def test_C5_files_that_changed_since_the_reading(self):
        """Control."""

        def picture():
            (self.folder / B).write_bytes(PNG[D])

        def words():
            self.table(
                [(A, "New words", *FLASK[A][1:]), *((n, *FLASK[n]) for n in (B, C))]
            )

        def order():
            self.table([(n, *FLASK[n]) for n in (C, B, A)])

        for change in (picture, words, order):
            with self.subTest(change.__name__):
                self.put()
                reply = self.reply(self.packet())
                self.review(reply)
                change()
                self.assertRegex(self.not_accepted(reply), r"(?i)changed")

    def test_C5_without_permission_nothing_is_compared(self):
        """Control."""
        self.put()
        self.refused(call=lambda: self.run_kit(self.folder))
        rows = [(n, *FLASK[n], "no" if n == B else "yes") for n in (A, B, C)]
        self.table(rows, columns=(*folders.COLUMNS, "permission"))
        self.refused("Row 3", B, "permission")

    def test_C5_the_answer_never_goes_into_the_folder(self):
        """Control. The ads stay as they are."""
        self.put()
        reply = self.save(self.reply(self.packet()))
        (self.folder / "sub").mkdir()
        for place in (self.folder / "answer.md", self.folder / "sub/answer.md"):
            with self.subTest(place.name):
                self.refused(
                    call=lambda: self.packet("--review", reply, "--output", place)
                )
                self.assertFalse(place.exists())

    def test_C5_a_card_that_is_not_there(self):
        """Control."""
        self.put()
        for part in (0, 2, "1"):
            with self.subTest(part):
                reply = self.reply(self.packet())
                reply["ads"][1]["evidence"] = dict(part=part, detail="A cup on a table")
                self.not_accepted(reply)

    def test_C5_a_copy_under_another_name(self):
        """Control. A reading can't call the same file and words two promises."""
        self.put(A, B, C, D, d=FLASK[B])
        shutil.copyfile(self.folder / B, self.folder / D)
        job = self.packet()
        self.assertEqual([sorted(names) for names in job["same_file"]], [[B, D]])
        self.assertEqual(self.pair(job, B, D)["changed"], [])
        self.assertIsNot(self.pair(job, B, D)["one_change"], True)
        self.not_accepted(self.reply(job, same=((A, C),)))
        found = self.review(self.reply(job, same=((A, C), (B, D))))
        self.assertRegex(visible(found["answer"]), rf"(?i)same picture file.*{B}.*{D}")

    def test_C5_a_reader_who_sees_another_layout_than_the_kit(self):
        """Control. Both answers stay visible."""
        self.put()
        reply = self.reply(self.packet())
        for pair in reply["pairs"]:
            pair["layout"] = "different"
        self.assertRegex(
            visible(self.review(reply)["answer"]), r"(?i)layout check says otherwise"
        )


class C5Saved(Saved):
    def test_C5_saved_ads_that_changed_since_the_reading(self):
        """Control."""
        self.load(("One pot, four cups.", "It pours without a drip."))
        path = self.answer_for(self.job(), dict(field="text", quote="without a drip"))
        words = ("compare-ads", "ad-002", "ad-001", "--review", path)
        self.run_kit(*words)
        with (
            self.subTest("another order"),
            self.assertRaisesRegex(ValueError, "changed"),
        ):
            self.run_kit("compare-ads", "ad-001", "ad-002", "--review", path)
        with (
            self.subTest("another file"),
            self.assertRaisesRegex(ValueError, "changed"),
        ):
            part = self.job()["left"]["parts"][0]["file"]
            made.picture(self.workspace / "ads/media" / part, 9)
            self.run_kit(*words)

    def test_C5_a_card_that_is_not_there_for_saved_ads(self):
        """Control. A quote belongs to its own card."""
        self.load((LONG_HAUL, "Two cards.", "Blue ink inside.", "Refill it at home."))
        good = dict(field="card", part=2, quote="Refill it at home")
        self.review(good)
        for wrong in (
            dict(good, part=1),
            dict(good, part=3),
            dict(part=3, detail="A pen"),
        ):
            with self.subTest(wrong), self.assertRaises(ValueError):
                self.review(wrong)

    def test_C5_a_saved_ad_without_permission(self):
        """Control."""
        made.write(self.ads, [made.ad(1), made.ad(2, Permission="no")], made.days(1))
        self.confirm()
        with self.assertRaisesRegex(ValueError, "(?i)permission"):
            self.job()


class C5Shortlist(new_case.Base):
    """Six ads fit, and three of them come first."""

    def setUp(self):
        super().setUp()
        ads = [made.ad(n) for n in range(1, 7)]
        made.write(self.ads, ads, [d for n in range(1, 7) for d in made.days(n)])
        self.confirm()
        self.write_labels({f"ad-{n:03d}": self.axes() for n in range(1, 7)})
        new_case.Case.new(self)
        self.result = new_case.Case.answer(self)

    def test_C5_a_direct_reading_that_conflicts_with_the_labels(self):
        """Control. Nobody wins, and both answers stay visible."""
        job = self.run_kit("compare-ads", "new-001", "ad-002")
        reply = dict(code=job["code"], promise="different", template="unclear")
        reply |= dict(left=dict(field="headline", quote="Bring a friend"))
        reply |= dict(
            right=dict(field="headline", quote="Headline 2"), why="Another gain"
        )
        path = self.home / "review.json"
        path.write_text(json.dumps(reply), encoding="utf8")
        found = self.run_kit("compare-ads", "new-001", "ad-002", "--review", path)
        self.assertEqual((found["decision"], found["conflict"]), ("unclear", True))
        self.assertEqual(found["assessment"]["promise"], "different")
        self.assertEqual(found["tag_message"], "same")

    def test_C5_the_shortlist_is_three_and_the_rest_is_counted(self):
        """Control."""
        self.assertEqual(len(self.result["direct_review"]), 3)
        self.assertEqual(self.result["compared"]["loaded"], 6)
        self.assertEqual(self.result["more_like_these"], 3)

    def test_C5_the_shortlist_says_that_it_is_not_every_ad(self):
        """The step to run it needs the limit too, or three readings pass for six."""
        said = f"{self.result['then']} {' '.join(self.result['notes'])}"
        self.assertIn("direct_review", said)
        self.assertRegex(
            said,
            r"(?i)\b(3|three) of (the |your |these |those )?(6|six)\b"
            r"|\b(3|three) (more|others?)\b|\bother (3|three)\b|\bnot every\b"
            r"|\b(not|n[’']t|nobody|unread)\b[^.]*\bread\b|\bstill unread\b",
        )
