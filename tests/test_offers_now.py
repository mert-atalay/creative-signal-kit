"""An offer only counts on its own if the reader can get it now. All fictional.

“Free trial” stands in “No free trial available” word for word. So the labeller gives the
whole sentence and says if the offer holds now, and a doubtful one waits for a person.
tests/cases/quote_context.json has the sentences, in several languages.
"""

import json
import unicodedata
from unittest import TestCase

import ads_folder as made
import codes
import new_case as fresh
import test_many_ads as many
import test_new_ad_answer as answer
from full_reading import amount, fill, looked_at, other_lines
from src.creative_signal import ad_groups, new_ads, quotes
from src.creative_signal.assistant_labels import _complete
from src.creative_signal.contracts import ROOT
from src.creative_signal.vision_audit import audit_unit
from src.creative_signal.workspace import load_workspace

CASES = json.loads((ROOT / "tests/cases/quote_context.json").read_text("utf8"))
CASES = CASES["sentences"]
WAITS = {"offer_type": "offer_needs_check"}
FREE = "Your first class is free."
TENTH = "Your tenth class is free too."
NO = "No free trial in July."
POST = f"{FREE} {TENTH} Bring a friend."
TICKET = r"ad-\d{3}(-v\d+)?:offer_type=[a-z_]+:[0-9a-f]{12}"
Studio = answer.Twins.__base__


def more(case, *, loaded=False):
    """Terms supplied by the reader for the numbered and two-sentence cases."""
    if case == "A2-both-ways":
        return dict(condition="No free trial for one person.")
    if case == "number":
        # The period in "No. 5" belongs to the studio name. Give the real
        # non-offer lines explicitly so the generic fixture cannot split it.
        other = ["Learn more"] if loaded else ["Book now", "The post"]
        return dict(
            amounts=[amount("context", "5", "words")],
            not_terms=["Kiln Leaf", "Book a wheel today.", *other],
        )
    terms = {
        "A2-amount": [("price", "$4.99")],
        "A2-percent": [("saving", "1.5%")],
        "A2-time": [("context", "5:30")],
        "price": [("price", "$4.99")],
        "price-ends": [("price", "$25")],
        "digit-after-shout": [("quantity", "5 classes")],
        "de-price": [("price", "49,90 €"), ("quantity", "1.200 Punkte")],
        "tr-price": [("price", "1.250,50 TL")],
    }
    return dict(
        amounts=[amount(role, text, "words") for role, text in terms.get(case, ())]
    )


def flat(text):
    """One kind of space, and a letter with its accents as one sign."""
    return " ".join(unicodedata.normalize("NFC", text or "").split())


def offer(**changes):
    """The label of an offer that counts. `drop` names the fields to leave out."""
    tag = dict(
        value="trial",
        confidence=0.9,
        evidence_ids=["words"],
        offers_now="yes",
        condition=None,
        full_sentence=FREE,
        source_kind="text",
        amounts=[],
    )
    for key in changes.pop("drop", ()):
        del tag[key]
    return tag | changes


NEW = ("offers_now", "condition", "full_sentence", "source_kind", "amounts")
# “No offer” is about the whole ad, so it names every place where somebody looked.
EVERYWHERE = ["words", "headline", "platform_cta", "pixels"]
LOADED = ["words", "title", "button", "look"]


def nothing(**changes):
    return offer(value="none", drop=NEW, evidence_ids=EVERYWHERE) | changes


class Sentences(TestCase):
    def around(self, quote, text):
        return flat(quotes.sentence_around(quote, text))

    def test_the_whole_sentence_is_found_in_every_language(self):
        for case, text, piece, sentence in CASES:
            with self.subTest(case):
                self.assertEqual(self.around(piece, text), flat(sentence))

    def test_a_quote_over_several_sentences_gives_all_of_them(self):
        for quote, sentence in (
            (f"{FREE} {TENTH}", f"{FREE} {TENTH}"),
            ("class is free. Your tenth", f"{FREE} {TENTH}"),
            (POST, POST),
        ):
            with self.subTest(quote):
                self.assertEqual(self.around(quote, POST), sentence)

    def test_words_in_several_places_give_each_sentence_in_order(self):
        """So nobody misses the one that says no."""
        text = "Free class in May. Bring a friend. No free class in June. Come by."
        found = self.around("free class", text)
        self.assertEqual(found, "Free class in May. No free class in June.")
        lines = "Free class\nBring a friend\nNo free class in June"
        found = self.around("free class", lines)
        self.assertEqual(found, "Free class No free class in June")

    def test_case_marks_and_spaces_do_not_matter(self):
        text = "Ask for the “First Class” ticket. It’s free."
        for quote in ("first class", '"FIRST  CLASS"', "«first class»"):
            with self.subTest(quote):
                sentence = "Ask for the “First Class” ticket."
                self.assertEqual(self.around(quote, text), sentence)
        self.assertEqual(self.around("it's free", text), "It’s free.")

    def test_words_that_are_not_there_give_nothing(self):
        for quote, text in (
            ("free delivery", POST),
            ("clas", POST),  # Half a word is another word.
            ("free class", POST),  # Both words are there, but not in a row.
            ("free class", ""),
            ("", POST),
        ):
            with self.subTest(quote, text=text[:5]):
                self.assertIsNone(quotes.sentence_around(quote, text))


def ad_with(tag, *, post=POST, headline="Kiln Leaf", cta="Book now", **how):
    """One ad with one label, in the form that the audit reads."""
    time = dict(start_ms=None, end_ms=None)
    evidence = [
        dict(id="words", source="primary", note="The post", part=None, box=None, **time)
    ]
    for source in ("headline", "platform_cta"):
        evidence.append(evidence[0] | dict(id=source, source=source))
    for source in ("pixels", "ocr"):
        spot = dict(id=source, source=source, part=1, box=[0, 0, 1, 1])
        evidence.append(evidence[0] | spot)
    evidence[0]["note"] = how.get("note", "The post")
    evidence[-1]["note"] = how.get("sign", "The post")
    if how.get("quoted"):
        for row, text in zip(evidence, (post, headline, cta)):
            row["note"] = f"“{text}”"
    if tag and tag.get("offers_now") and "not_terms" not in tag:
        words = (post, headline, cta, evidence[-1]["note"])
        tag = tag | dict(not_terms=other_lines(tag, words))
    unit = dict(
        completeness="full",
        copy=dict(headline=headline, primary=post, cta=cta),
        parts=[dict(part=1, media="image", duration_ms=None)],
        format="static",
        vision=dict(
            inspection=how.get("looked", looked_at([dict(media="image")])),
            source=how.get("by", "model"),
            prompt_version=how.get("version", "assistant-v4"),
            evidence=evidence,
            axes=how.get("axes") or dict(offer_type=tag),
            segments=[],
        ),
    )
    return unit


class Audit(TestCase):
    def counts(self, tag, **ad):
        found = audit_unit(ad_with(tag, **ad), 0.8)
        self.assertEqual(found["axis_issues"], {})
        self.assertEqual(found["eligible_axes"], {"offer_type": tag["value"]})

    def waits(self, tag, **ad):
        found = audit_unit(ad_with(tag, **ad), 0.8)
        self.assertEqual(found["axis_issues"], WAITS)
        self.assertEqual(found["eligible_axes"], {})

    def test_an_offer_with_everything_counts(self):
        """The control for every reason to wait below."""
        self.counts(offer())

    def test_each_reason_to_wait_is_enough_on_its_own(self):
        dots = "Your first class is free"
        for name, tag, ad in (
            ("it says no", offer(offers_now="no"), {}),
            ("it isn't clear", offer(offers_now="unclear"), {}),
            ("nobody said if", offer(drop=["offers_now"]), {}),
            ("no sentence", offer(full_sentence=None), {}),
            ("sentence left out", offer(drop=["full_sentence"]), {}),
            ("an empty sentence", offer(full_sentence=" "), {}),
            ("only marks", offer(full_sentence="!"), dict(post="Free class! !")),
            ("three dots", offer(full_sentence=dots + "..."), {}),
            ("one sign of dots", offer(full_sentence=dots + "…"), {}),
            (
                "the ad has the dots too",
                offer(full_sentence=dots + "…"),
                dict(post=f"{dots}… Come by."),
            ),
            ("nobody said where", offer(drop=["source_kind"]), {}),
        ):
            with self.subTest(name):
                self.waits(tag, **ad)

    def test_a_label_from_before_waits(self):
        for version in ("evidence-v4", "assistant-v3", "chat-v1"):
            with self.subTest(version):
                self.waits(offer(drop=NEW), version=version)

    def test_whole_sentences_of_the_ad_count(self):
        for said, ad in (
            (FREE, {}),
            (TENTH, {}),
            ("YOUR FIRST  CLASS\nis free.", {}),
            (FREE, dict(headline=FREE, post="Come by.")),
            ('Your "first" class is free.', dict(post="Your “first” class is free.")),
            ("Free for new guests", dict(post="Free for new guests\nNot in July")),
        ):
            with self.subTest(said):
                source = "headline" if ad.get("headline") == said else "words"
                self.counts(offer(full_sentence=said, evidence_ids=[source]), **ad)
                self.counts(
                    offer(
                        full_sentence=said,
                        source_kind="both",
                        evidence_ids=[source, "ocr"],
                    ),
                    **ad,
                )
                self.waits(
                    offer(
                        full_sentence=said, source_kind="both", evidence_ids=[source]
                    ),
                    **ad,
                )

    def test_two_sentences_copied_as_one_offer_wait(self):
        """Nobody can tell which one is the offer, and the other one can limit it."""
        for said in (f"{FREE} {TENTH}", POST):
            with self.subTest(said):
                self.waits(offer(full_sentence=said))
        self.counts(offer(full_sentence=f"{FREE} {TENTH}", condition=TENTH))

    def test_anything_less_than_a_whole_sentence_waits(self):
        for said, ad in (
            ("first class is free.", {}),
            ("Your first class", {}),
            (f"{FREE} Your tenth class", {}),
            (f"{FREE} Bring a friend.", {}),  # Both are whole, but not in a row.
            (f"{TENTH} {FREE}", {}),
            ("Your second class is free.", {}),
            ("Free trial", dict(post="Free trial\nnot in July")),  # It goes on.
            (FREE, dict(headline="Your first class", post="is free.")),
            (FREE, dict(post="Come by.", cta=FREE)),  # A button is no proof.
        ):
            with self.subTest(said, **ad):
                self.waits(offer(full_sentence=said), **ad)
                self.waits(offer(full_sentence=said, source_kind="both"), **ad)

    def test_a_condition_has_to_stand_in_the_words(self):
        for condition, ad in (
            ("bring a friend", {}),
            ("Only in Harbour.", dict(headline="Only in Harbour.")),
            ("Book in July", dict(cta="Book in July")),
        ):
            with self.subTest(condition):
                self.waits(offer(condition="for new guests"), **ad)
                self.counts(offer(condition=condition), **ad)

    def test_a_condition_can_stand_in_the_picture_for_the_other_kinds(self):
        """Control: the kit can't read a picture."""
        self.waits(offer(condition="for new guests", source_kind="both"))
        both = offer(
            condition="for new guests",
            source_kind="both",
            evidence_ids=["words", "ocr"],
        )
        self.waits(both)  # A second anchor on its own cannot verify the condition.
        supported = ad_with(both)
        supported["vision"]["evidence"][-1]["note"] = (
            "Your first class is free. For new guests."
        )
        self.assertEqual(
            audit_unit(supported, 0.8)["eligible_axes"]["offer_type"], "trial"
        )
        tag = offer(condition="for new guests", source_kind="image")
        self.waits(tag | dict(evidence_ids=["ocr"]))
        sign = "“Your first class is free. For new guests.”"
        self.counts(tag | dict(evidence_ids=["ocr"]), sign=sign)

    def test_an_offer_in_the_picture_has_to_point_there(self):
        tag = offer(source_kind="image", full_sentence="Free class today")
        for ids in (["ocr"], ["words", "ocr"]):
            with self.subTest(ids):
                sign = "“Free class today!”"
                self.counts(tag | dict(evidence_ids=ids), sign=sign)
                # A place without its words proves none of them.
                self.waits(tag | dict(evidence_ids=ids))
        self.waits(tag | dict(evidence_ids=["pixels"]))
        for ids in (["words"], ["headline"], ["words", "platform_cta"]):
            with self.subTest(ids):
                self.waits(tag | dict(evidence_ids=ids))
        seen = tag | dict(evidence_ids=["ocr"])
        for name, change in (
            ("it says no", dict(offers_now="no")),
            ("it isn't clear", dict(offers_now="unclear")),
            ("no sentence", dict(full_sentence=None)),
            ("cut off", dict(full_sentence="Free class…")),
        ):
            with self.subTest(name):
                self.waits(seen | change)

    def test_a_person_needs_the_same(self):
        """Who labels an ad says nothing about a term that is missing."""
        bare = offer(drop=NEW)
        self.counts(offer(), by="human")
        self.waits(bare, by="human")
        self.waits(offer(offers_now="no"), by="human")
        self.waits(bare, by="model")
        # Anybody can write this into a note.
        self.waits(bare, note="A person picked this.")

    def test_the_checks_from_before_stay(self):
        """Control: a good sentence makes no weak label strong."""
        for name, tag in (
            ("unsure", offer(confidence=0.79)),
            ("no evidence", offer(evidence_ids=[])),
            ("only the button", offer(evidence_ids=["platform_cta"])),
        ):
            with self.subTest(name):
                found = audit_unit(ad_with(tag), 0.8)
                self.assertEqual(found["eligible_axes"], {})
        tag = offer(confidence=0.79)
        found = audit_unit(ad_with(tag), 0.8)
        self.assertEqual(found["axis_issues"], {"offer_type": "low_confidence"})

    def test_none_is_no_offer_and_any_other_value_is_one(self):
        self.counts(nothing(), quoted=True)
        for value in ("unclear", "inapplicable"):
            tag = dict(value=value, confidence=None, evidence_ids=[])
            found = audit_unit(ad_with(tag), 0.8)
            self.assertEqual(found["axis_issues"], {"offer_type": value})
        for value in ("price_reduction", "gift", "availability", "other"):
            with self.subTest(value):
                self.waits(offer(value=value, drop=NEW))

    def test_the_labeller_decides_and_no_word_does(self):
        """Yes, no and unclear mean the same around every sentence and language."""
        for case, text, piece, sentence in CASES:
            with self.subTest(case):
                whole = offer(full_sentence=sentence, ending="complete", **more(case))
                self.counts(whole, post=text)
                self.waits(offer(full_sentence=piece), post=text)
                for now in ("no", "unclear"):
                    self.waits(offer(full_sentence=sentence, offers_now=now), post=text)


class Signs(TestCase):
    """The signs around a sentence belong to it. A few ways to write it don't matter."""

    def issues(self, said, post, headline="Kiln Leaf"):
        source = "headline" if said == headline else "words"
        found = [
            audit_unit(
                ad_with(
                    offer(
                        full_sentence=said,
                        source_kind=kind,
                        evidence_ids=[source, "ocr"] if kind == "both" else [source],
                    ),
                    post=post,
                    headline=headline,
                ),
                0.8,
            )["axis_issues"]
            for kind in ("text", "both")
        ]
        self.assertEqual(found[0], found[1])
        return found[0]

    def test_a_sign_that_the_label_leaves_out_or_changes_waits(self):
        for post, said in (
            ("❌ Free trial\n✅ Small classes", "Free trial"),
            ("❌ Free trial\n✅ Small classes", "✅ Free trial"),
            ("Free trial? Not here.", "Free trial."),
            ("Free trial? Not here.", "Free trial"),
            ("Free trial… Book now.", "Free trial"),
            ("Free trial... Book now.", "Free trial."),
            ("Free trial* for new guests.", "Free trial for new guests."),
            ("Free trial (sold out).", "Free trial sold out."),
        ):
            with self.subTest(said, post=post):
                self.assertEqual(self.issues(said, post), WAITS)
                # The same words in the headline are no better.
                self.assertEqual(self.issues(said, "Come by.", post), WAITS)

    def test_the_same_sentence_with_its_signs_counts(self):
        """Control: with the right signs, the labeller decides."""
        for post, said in (
            ("✅ Free trial\n✅ Small classes", "✅ Free trial"),
            ("New here? Free trial! Book now.", "Free trial!"),
        ):
            with self.subTest(said):
                self.assertEqual(self.issues(said, post), {})

    def test_other_ways_to_write_the_same_sentence_count(self):
        clay = "Clay {} coffee: your first class is free."
        for post, said in (
            (clay.format("&amp;"), clay.format("&")),
            (clay.format("&"), clay.format("&amp;")),
            (FREE, FREE.rstrip(".")),
            (f"{FREE} Bring a friend.", FREE.rstrip(".")),
            (f"{FREE.rstrip('.')}\nBring a friend", FREE),
            (f"{FREE}\nBring a friend", "YOUR  first class is FREE"),
            ("Your “first” class is free.", "Your 'first' class is free."),
        ):
            with self.subTest(said, post=post):
                self.assertEqual(self.issues(said, post), {})

    def test_a_sign_that_says_nothing_can_be_on_one_side_only(self):
        for name, one, other in (
            ("zero-width space", "Your\u200b first class is free.", FREE),
            ("the same in a word", "Your first cl\u200bass is free.", FREE),
            ("word joiner", "Your first\u2060 class is free.", FREE),
            ("variation selector", "❤\ufe0f Free trial", "❤ Free trial"),
            ("party popper", "🎉 Free trial", "Free trial"),
            ("bullet", "• Free trial", "Free trial"),
            ("dash", "Free trial – for new guests.", "Free trial - for new guests."),
            ("loud", "Free trial!", "Free trial"),
            ("loud or a dot", "Free trial!", "Free trial."),
        ):
            for ad, said in ((one, other), (other, one)):
                with self.subTest(name, ad=ad):
                    self.assertEqual(self.issues(said, f"{ad}\nSmall classes"), {})

    def test_a_sign_that_can_turn_the_offer_is_never_left_out(self):
        """Control: a person reads it, on whichever side it stands."""
        for one, other in (
            ("❌ Free trial", "Free trial"),
            ("❌ Free trial", "✅ Free trial"),
            ("🚫 Free trial", "Free trial"),
            ("🚫\ufe0f Free trial", "🎉 Free trial"),
            ("Free trial?", "Free trial!"),
            ("Free trial*", "Free trial"),
            ("Free trial (sold out)", "Free trial sold out"),
            ("Free trial…", "Free trial!"),
        ):
            for ad, said in ((one, other), (other, one)):
                with self.subTest(said, ad=ad):
                    self.assertEqual(self.issues(said, f"{ad}\nSmall classes"), WAITS)

    def test_a_condition_can_have_an_and_sign(self):
        """The files of an ad can write it as &amp;, and nobody sees that."""
        for ad, condition in (
            ("Clay &amp; coffee only", "clay & coffee"),
            ("Clay & coffee only", "clay &amp; coffee"),
        ):
            for where in ("headline", "cta"):
                with self.subTest(condition, where=where):
                    unit = ad_with(offer(condition=condition), **{where: ad})
                    self.assertEqual(audit_unit(unit, 0.8)["axis_issues"], {})
        # Control: another word is another condition.
        unit = ad_with(offer(condition="clay & tea"), headline="Clay &amp; coffee only")
        self.assertEqual(audit_unit(unit, 0.8)["axis_issues"], WAITS)

    def test_the_same_words_in_the_other_field_have_to_be_read_too(self):
        """The headline alone sounds fine, and the post text says no."""
        no = "There is no free trial in December."
        for headline, post in (
            ("Free trial", f"Come by on Saturday. {no}"),
            (f"Come by. {no}", "Free trial\nSmall classes"),
        ):
            with self.subTest(headline):
                self.assertEqual(self.issues("Free trial", post, headline), WAITS)

    def test_one_sentence_or_one_place_can_count(self):
        """Control: nothing else in the ad can say something different."""
        saturday = "Get your free trial on Saturday."
        for headline, post, said in (
            ("Free trial.", "Free trial. Small classes.", "Free trial."),
            ("Free trial", f"Come by. {saturday}", saturday),
            (saturday, "Come by for a free trial.", saturday),
        ):
            with self.subTest(said, headline=headline):
                self.assertEqual(self.issues(said, post, headline), {})


class NoWordLists(TestCase):
    def test_a_word_around_a_quote_holds_no_other_label(self):
        tag = dict(value="offer", confidence=0.95, evidence_ids=["words"])
        for note in ("“free trial”", "free trial", "“No free trial in July”"):
            with self.subTest(note):
                axes = dict(messaging_theme=tag, need=tag, angle=tag)
                unit = ad_with(None, axes=axes, note=note, post=NO)
                found = audit_unit(unit, 0.8)
                self.assertEqual(found["axis_issues"], {})
                self.assertEqual(found["eligible_axes"], dict.fromkeys(axes, "offer"))

    def test_the_lists_are_gone(self):
        from src.creative_signal import vision_audit

        self.assertFalse(hasattr(quotes, "turned"))
        self.assertFalse(hasattr(vision_audit, "half_quoted"))
        self.assertFalse(hasattr(ad_groups, "context"))
        for name in ("vision_audit", "assistant_labels", "ad_groups"):
            text = (ROOT / f"src/creative_signal/{name}.py").read_text("utf8")
            self.assertNotIn("needs_context", text, name)


class NewAdWords(Studio):
    """What stays, and what goes, for the labels of a new ad."""

    def about(self, headline, note):
        name = self.new(headline=headline)["ad"]
        labels = self.of_gift()
        labels["evidence"][0]["note"] = note
        return self.reply(labels, name)

    def test_a_part_of_a_sentence_is_a_quote_again(self):
        for note in ("“free trial” is an offer", "“No free trial available” says no"):
            with self.subTest(note):
                done = self.about("No free trial available.", note)
                self.assertNotEqual(done["answer"], "One step left")

    def test_a_draft_requests_the_same_offer_evidence_as_a_loaded_ad(self):
        """The draft and loaded routes compare the same offer fields."""
        asked = self.new(headline=FREE)
        self.assertTrue(asked["to_label"])
        for name in ("offer_type", *NEW):
            self.assertIn(name, json.dumps(asked["write"]))

    def test_invented_words_are_still_refused(self):
        for note in ("“free delivery”", "“40% off”"):
            with self.subTest(note), self.assertRaises(ValueError):
                self.about("No free trial available.", note)


class Loaded(TestCase):
    """Loaded ads with these post texts, and the labels of an assistant."""

    run_kit, confirm, data = (
        getattr(many.Command, name) for name in ("run_kit", "confirm", "data")
    )
    posts = (POST, POST, NO)
    headline = "Kiln Leaf"
    files = "ad-{}.png"

    def setUp(self):
        many.Command.setUp(self)
        self.write(*self.posts)
        self.confirm()

    def write(self, *posts):
        words = dict(Headline=self.headline)
        rows = [
            made.ad(n, **words, Files=self.files.format(n), **{"Post text": text})
            for n, text in enumerate(posts, 1)
        ]
        days = [day for n in range(1, len(posts) + 1) for day in made.days(n, 2)]
        made.write(self.ads, rows, days)

    def save(self, tags, note=None, *, look=None, axes=None, more=()):
        """Save one offer per ad. A refusal here is a failure and not an error."""
        spot = dict(id="look", source="pixels", part=1, box=[0, 0, 1, 1], note="A sign")
        said = dict(id="words", source="primary")
        # A note without other words quotes the sentence that the label gives.
        words = lambda tag: f"“{(tag or {}).get('full_sentence') or 'class is free'}”"
        labels = {
            name: dict(
                evidence=[
                    said | dict(note=note or words(tag)),
                    spot | (look or {}),
                    *more,
                ],
                axes=dict(axes or {}, **({"offer_type": tag} if tag else {})),
            )
            for name, tag in tags.items()
        }
        path = codes.add(self.workspace, self.home / "labels.json", labels)
        words = ("--labels", path, "--assistant", "claude", "--replace")
        try:
            self.done = self.run_kit("save-labels", *words)
        except ValueError as problem:
            self.fail(f"The kit refused these labels: {problem}")
        return self.done

    def rest(self):
        """What a label needs next to the post and the picture to be about all of it."""
        return [
            dict(id="title", source="headline", note=f"“{self.headline}”"),
            dict(id="button", source="platform_cta", note="“Learn more”"),
        ]

    def label(self, name="ad-001", key="offer_type"):
        """What My ads shows about it, also if a person can't settle it."""
        ad = next(ad for ad in self.data()["ads"] if ad["ad"] == name)
        return next(row for row in ad["labels"] if row["key"] == key)

    def open(self, name="ad-001"):
        """It needs better evidence. So nobody is asked, and a yes is refused."""
        label = self.label(name)
        self.assertEqual((label["state"], label["needs_evidence"]), ("check", True))
        self.assertNotIn(name, self.rows())
        self.refused(f"{name}:offer_type={label['answer']}")
        return label

    def rows(self, rows=None):
        """The offers that wait, by their ad version."""
        rows = self.data()["check"] if rows is None else rows
        found = {}
        for row in rows:
            if ":offer_type=" in row.get("answer", ""):
                self.assertEqual(len(row["ads"]), 1, row)
                self.assertNotIn(row["ads"][0], found)
                found[row["ads"][0]] = row
        return found

    def ticket(self, name="ad-001"):
        """The answer that says yes to the offer of one ad."""
        rows = self.rows()
        self.assertIn(name, rows, "This offer should wait for a person")
        return rows[name]["answer"]

    def agree(self, *answers):
        return self.run_kit("save-labels", "--agree", *answers)

    def refused(self, *answers):
        """Nothing at all is saved after a refusal."""
        files = sorted((self.workspace / "ads/records").glob("*.json"))
        before = [path.read_bytes() for path in files]
        with self.assertRaises(ValueError):
            self.agree(*answers)
        self.assertEqual([path.read_bytes() for path in files], before)

    def state(self, name, key="offer_type"):
        ad = next(ad for ad in self.data()["ads"] if ad["ad"] == name)
        return next(row["state"] for row in ad["labels"] if row["key"] == key)

    def change_words(self, text, name="ad-001"):
        """The same version gets other words, through to-fix.csv."""
        head = ["Ad", "Version", "Post text"]
        made.table(self.ads / "to-fix.csv", head, [[name, 1, text]])
        self.confirm()


class Saving(Loaded):
    posts = (POST,)

    def kept(self):
        path = self.workspace / "ads/records/ad-001.json"
        vision = json.loads(path.read_text("utf8"))["versions"][0]["vision"]
        return vision["axes"]["offer_type"]

    def test_the_new_fields_are_saved_as_given(self):
        for tag in (
            offer(condition="Bring a friend"),
            offer(offers_now="unclear", full_sentence=None),
            offer(drop=["condition", "source_kind"]),
        ):
            with self.subTest(tag):
                self.save({"ad-001": tag})
                # The other lines of the ad come with it since 1.7.0.
                kept = {k: v for k, v in self.kept().items() if k != "not_terms"}
                self.assertEqual(kept, tag)

    def test_labels_from_before_are_still_valid(self):
        self.save({"ad-001": offer(drop=NEW)})
        self.assertEqual(self.kept()["value"], "trial")
        self.assertEqual(self.state("ad-001"), "check")

    def test_other_fields_and_other_labels_with_these_are_refused(self):
        """Control: only one label takes these fields, and only these values."""
        plain = dict(value="comparison", confidence=0.9, evidence_ids=["words"])
        note = [dict(id="words", source="primary", note="“class is free”")]
        for axes in (
            dict(offer_type=offer(why="It is free")),
            dict(offer_type=offer(offers_now="maybe")),
            dict(offer_type=offer(source_kind="video")),
            dict(offer_type=offer(full_sentence=7)),
            *(dict(angle=plain | {key: offer()[key]}) for key in NEW),
        ):
            path = self.home / "wrong.json"
            codes.add(self.workspace, path, {"ad-001": dict(evidence=note, axes=axes)})
            words = ("--labels", path, "--assistant", "claude")
            with self.subTest(axes), self.assertRaisesRegex(ValueError, "Nothing was"):
                self.run_kit("save-labels", *words)

    def test_the_list_explains_the_new_fields(self):
        self.run_kit("save-labels", "--with", "assistant")
        listed = json.loads((self.workspace / "ads/to-label.json").read_text("utf8"))
        (example,) = listed["write"].values()
        self.assertLessEqual({*NEW}, {*example["axes"].get("offer_type", {})})
        for name in (*NEW, "220"):
            self.assertIn(name, listed["next"])


class Asking(Loaded):
    def test_each_ad_and_sentence_is_a_question_of_its_own(self):
        no = offer(offers_now="unclear")
        done = self.save(
            {"ad-001": no, "ad-002": no, "ad-003": no | dict(full_sentence=NO)}
        )
        for name, rows in (("page", self.rows()), ("reply", self.rows(done["ask"]))):
            with self.subTest(name):
                self.assertEqual([*rows], ["ad-001", "ad-002", "ad-003"])
                for ad, row in rows.items():
                    self.assertRegex(row["answer"], f"^{TICKET}$")
                    self.assertTrue(row["answer"].startswith(f"{ad}:offer_type=trial:"))
                    self.assertEqual(row["sentence"], NO if ad == "ad-003" else FREE)
                    self.assertTrue(row["why"])
        for row in self.rows(done["ask"]).values():
            self.assertIn(f"save-labels --agree {row['answer']}", row["if_yes"])
        # A yes is about the words and the pictures of that ad, so no two are the same.
        signs = {self.ticket(f"ad-00{n}")[-12:] for n in (1, 2, 3)}
        self.assertEqual(len(signs), 3)

    def test_an_offer_that_is_only_unsure_gets_its_own_question_too(self):
        unsure = offer(confidence=0.5)
        self.save({"ad-001": unsure, "ad-002": unsure})
        self.assertEqual([*self.rows()], ["ad-001", "ad-002"])
        self.assertEqual(self.rows()["ad-001"]["sentence"], FREE)
        self.agree(self.ticket())
        self.assertEqual(self.state("ad-001"), "sure")
        self.assertEqual([*self.rows()], ["ad-002"])

    def test_the_reason_says_what_is_doubtful(self):
        says = []
        for tag in (
            offer(offers_now="unclear"),
            offer(confidence=0.5),
            offer(full_sentence="class is free"),
        ):
            self.save({"ad-001": tag})
            says.append(self.label().get("why"))
        self.assertTrue(all(says))
        self.assertEqual(len({*says}), 3, says)

    def test_the_reason_names_the_field_that_is_missing(self):
        """It says yes, so nobody should read that it doesn't say if."""
        says = []
        for gone in ("source_kind", "offers_now"):
            self.save({"ad-001": offer(drop=[gone])})
            says.append(self.open()["why"])
        where, whether = says
        self.assertRegex(where, r"(?i)\bwhere\b")
        self.assertNotRegex(where, r"(?i)\bif the ad\b")
        self.assertRegex(whether, r"(?i)\bif the ad\b")

    def test_each_version_of_an_ad_has_its_own_question(self):
        self.write(f"{TENTH} Come by.", POST, NO)
        self.confirm()
        no = offer(offers_now="unclear")
        self.save({"ad-001": no, "ad-001-v2": no | dict(full_sentence=TENTH)})
        rows = self.rows()
        self.assertEqual({*rows}, {"ad-001", "ad-001-v2"})
        self.assertEqual(rows["ad-001"]["sentence"], FREE)
        self.assertEqual(rows["ad-001-v2"]["sentence"], TENTH)

    def test_other_labels_and_none_keep_one_box(self):
        angle = dict(value="comparison", confidence=0.3, evidence_ids=["words"])
        none = nothing(confidence=0.3, evidence_ids=LOADED)
        names, more = ["ad-001", "ad-002"], self.rest()
        done = self.save(
            dict.fromkeys(names, none), f"“{POST}”", axes=dict(angle=angle), more=more
        )
        for name, rows in (("page", self.data()["check"]), ("reply", done["ask"])):
            with self.subTest(name):
                found = {row.get("answer"): row["ads"] for row in rows}
                boxes = {"angle=comparison": names, "offer_type=none": names}
                self.assertEqual(found, boxes)
        done = self.agree("angle=comparison", "offer_type=none")
        self.assertEqual(done["ask"], [])
        self.assertEqual(self.state("ad-002", "angle"), "sure")

    def test_the_sentence_is_the_best_one_that_the_kit_has(self):
        """The ad's own, then the label's, then the quote in the note, then the note."""
        gone = offer(source_kind="image", evidence_ids=["look"], full_sentence=None)
        for name, tag, note, sentence in (
            ("the ad's own", offer(full_sentence="First class"), "A sign", FREE),
            ("from a quote", offer(drop=NEW), "“first class” is the offer", FREE),
            ("the label's", offer(full_sentence="Free clay today"), "A", None),
            ("the quote's", gone, "The sign says “Free clay”", "Free clay"),
            ("the note", gone, "A sign with a present", "A sign with a present"),
        ):
            with self.subTest(name):
                self.save({"ad-001": tag}, note, look=dict(note=note))
                # Each of them misses something, so it is shown and can't be confirmed.
                sentence = sentence or tag["full_sentence"]
                self.assertEqual(self.open()["sentence"], sentence)

    def test_the_page_can_copy_the_command(self):
        page = (self.workspace / "ads/index.html").read_text("utf8")
        self.assertTrue("Copy command" in page, "No button for the command")


class TwoFields(Loaded):
    """The headline and the post text say something different about one offer."""

    headline = "Free trial"
    posts = ("Come by on Saturday. There is no free trial in December.",)

    def read(self, condition):
        """The headline has the offer. The label isn't sure, and gives the other line."""
        tag = offer(
            full_sentence="Free trial",
            offers_now="unclear",
            ending="complete",
            condition=condition,
            evidence_ids=["title"],
        )
        return self.save({"ad-001": tag}, more=self.rest())

    def test_a_person_reads_the_sentences_of_both(self):
        self.read(None)
        label = self.open()  # Nobody said what the other sentence means for it.
        self.assertIn("There is no free trial in December.", label["why"])
        done = self.read("There is no free trial in December.")
        for name, rows in (("page", self.rows()), ("reply", self.rows(done["ask"]))):
            with self.subTest(name):
                self.assertIn("ad-001", rows)
                sentence = rows["ad-001"]["sentence"]
                self.assertTrue(sentence.startswith("Free trial"), sentence)
                self.assertIn("There is no free trial in December.", sentence)
                self.assertNotIn("Saturday", sentence)
        self.agree(self.ticket())
        self.assertEqual(self.state("ad-001"), "sure")

    def test_a_yes_ends_when_only_the_other_field_changes(self):
        """Control: the yes was about both sentences."""
        self.read("There is no free trial in December.")
        old = self.ticket()
        self.change_words("Come by on Saturday. There is no free trial in May.")
        self.read("There is no free trial in May.")
        self.assertNotEqual(self.ticket(), old)
        self.refused(old)


class LookAlikes(Loaded):
    """One picture and the same words, with other labels. An offer is never in there."""

    posts = (POST, POST)

    def write(self, *posts):
        super().write(*posts)
        for n, sign in enumerate(("#FF0000", "#00FF00"), 1):
            fresh.scene(self.ads / f"media/ad-{n}.png", "door", sign=sign)

    def two(self, other):
        """A trial in the first ad, and another label in the second. Hooks differ too."""
        for name, tag, hook in (
            ("ad-001", offer(), "question"),
            ("ad-002", other, "result_first"),
        ):
            hook = dict(value=hook, confidence=0.9, evidence_ids=["words"])
            self.save(
                {name: tag}, f"“{POST}”", axes=dict(hook_tactic=hook), more=self.rest()
            )
            self.assertEqual(self.state(name), "sure")

    def shown(self, name, key="offer_type"):
        ad = next(ad for ad in self.data()["ads"] if ad["ad"] == name)
        return next(row for row in ad["labels"] if row["key"] == key)

    def settled(self, **choices):
        """What an older kit saved for the first ad, before the pages are built again."""
        path = self.workspace / "ads/records/ad-001.json"
        record = json.loads(path.read_text("utf8"))
        record["versions"][0]["settled"] = choices
        path.write_text(json.dumps(record), encoding="utf8")
        self.run_kit("minimum-spend", "10")

    def test_only_the_other_labels_are_asked_about(self):
        for other in (offer(value="gift"), nothing(evidence_ids=LOADED)):
            with self.subTest(other["value"]):
                self.two(other)
                rows = [row["key"] for row in self.data()["unlike"]]
                self.assertEqual(rows, ["hook_tactic"])
                asked = [row["label"] for row in self.done["look_alikes"]]
                self.assertEqual(asked, ["Hooks"])

    def test_nobody_can_settle_an_offer_that_way(self):
        path = self.workspace / "ads/records/ad-001.json"
        for value in ("trial", "gift", "keep"):
            self.two(offer(value="gift"))
            before = path.read_bytes()
            with self.subTest(value):
                with self.assertRaises(ValueError):
                    self.run_kit("save-labels", "--same", f"ad-001:offer_type={value}")
                self.assertEqual(path.read_bytes(), before)

    def test_other_labels_can_still_be_settled(self):
        """Control: only offers left the look-alikes."""
        self.two(offer(value="gift"))
        self.run_kit("save-labels", "--same", "ad-001:hook_tactic=question")
        self.assertEqual(self.shown("ad-002", "hook_tactic")["value"], "question")

    def test_a_choice_of_an_older_kit_changes_no_offer(self):
        self.two(offer(value="gift"))
        hook = ["question", "story"]
        for chosen in ("none", "gift"):
            with self.subTest(chosen):
                self.settled(offer_type=["trial", chosen], hook_tactic=hook)
                # The choice for the other label stays.
                self.assertEqual(self.shown("ad-001", "hook_tactic")["value"], "story")
                label = self.shown("ad-001")
                self.assertEqual((label["value"], label["state"]), ("trial", "sure"))
                self.assertFalse(label.get("chosen"))

    def test_a_choice_of_an_older_kit_makes_no_offer(self):
        """It would count without a sentence, and nobody asked if it holds now."""
        self.save({"ad-001": offer(value="none", drop=NEW)})
        self.settled(offer_type=["none", "trial"])
        self.assertEqual(self.shown("ad-001")["value"], "none")


class Agreeing(Loaded):
    def setUp(self):
        super().setUp()
        self.no = offer(offers_now="unclear")

    def test_a_yes_counts_for_one_ad_only(self):
        self.save({"ad-001": self.no, "ad-002": self.no})
        ticket = self.ticket()
        done = self.agree(ticket)
        self.assertEqual([*self.rows(done["ask"])], ["ad-002"])
        self.assertEqual(self.state("ad-001"), "sure")
        self.assertEqual(self.state("ad-002"), "check")
        self.refused(ticket)  # It has its answer, so it doesn't wait now.
        # It stays when the same ads come in again.
        self.confirm()
        self.assertEqual([*self.rows()], ["ad-002"])

    def test_two_answers_at_once_count_for_both(self):
        self.save({"ad-001": self.no, "ad-002": self.no})
        self.agree(self.ticket("ad-001"), self.ticket("ad-002"))
        self.assertEqual(self.data()["check"], [])

    def test_only_an_answer_that_waits_now_is_taken(self):
        self.save({"ad-001": self.no, "ad-003": self.no | dict(full_sentence=NO)})
        good, other = self.ticket(), self.ticket("ad-003")
        for name, wrong in (
            ("the old short form", "offer_type=trial"),
            ("without the sentence", good[:-13]),
            ("another sentence", good[:-12] + other[-12:]),
            ("made-up signs", good[:-12] + "0" * 12),
            ("another value", good.replace("=trial:", "=gift:")),
            ("an ad without this offer", good.replace("ad-001", "ad-002")),
            ("an ad with another sentence", good.replace("ad-001", "ad-003")),
            ("an ad that isn't there", good.replace("ad-001", "ad-009")),
            ("without the ad", good.removeprefix("ad-001:")),
        ):
            with self.subTest(name):
                self.refused(wrong)
                # A good answer next to it isn't saved either.
                self.refused(good, wrong)
        self.assertEqual({*self.rows()}, {"ad-001", "ad-003"})

    def test_a_yes_ends_when_the_words_change(self):
        self.save({"ad-001": self.no})
        old = self.ticket()
        self.agree(old)
        self.change_words(f"{TENTH} Come by.")
        self.refused(old)
        self.save({"ad-001": self.no | dict(full_sentence=TENTH)})
        self.assertNotEqual(self.ticket(), old)
        self.refused(old)

    def test_an_open_answer_is_stale_after_the_words_change(self):
        self.save({"ad-001": self.no})
        old = self.ticket()
        self.change_words(f"{NO} Come by.")
        self.refused(old)
        self.save({"ad-001": self.no | dict(full_sentence=NO)})
        self.refused(old)
        self.agree(self.ticket())

    def test_labels_with_another_sentence_need_a_new_yes(self):
        self.save({"ad-001": self.no})
        old = self.ticket()
        self.agree(old)
        self.save({"ad-001": self.no | dict(full_sentence=TENTH)})
        self.assertEqual(self.rows()["ad-001"]["sentence"], TENTH)
        self.refused(old)

    def test_labels_with_another_offer_need_a_new_yes(self):
        self.save({"ad-001": self.no})
        old = self.ticket()
        self.agree(old)
        self.save({"ad-001": self.no | dict(value="gift")})
        self.assertIn(":offer_type=gift:", self.ticket())
        self.refused(old)

    def test_the_same_sentence_again_keeps_the_yes(self):
        """A file with several ads, and only one of them has a yes."""
        both = {"ad-001": self.no, "ad-002": self.no}
        self.save(both)
        self.agree(self.ticket())
        for tag in (self.no, self.no | dict(confidence=0.4)):
            with self.subTest(tag):
                self.save(dict.fromkeys(both, tag))
                self.assertEqual([*self.rows()], ["ad-002"])
                self.assertEqual(self.state("ad-001"), "sure")
        # Changed in 1.7.0: another note is other evidence, so it's another question.
        self.save(both, "“first class” again")
        self.assertEqual([*self.rows()], ["ad-001", "ad-002"])
        part = self.no | dict(full_sentence="first class is free")
        self.save(dict.fromkeys(both, part))
        self.open()

    def test_a_yes_of_an_older_kit_does_not_count_for_an_offer(self):
        angle = dict(value="comparison", confidence=0.3, evidence_ids=["words"])
        self.save({"ad-001": self.no}, axes=dict(angle=angle))
        path = self.workspace / "ads/records/ad-001.json"
        record = json.loads(path.read_text("utf8"))
        yes = {"offer_type": "trial", "angle": "comparison"}
        record["versions"][0]["agreed"] = yes
        path.write_text(json.dumps(record), encoding="utf8")
        self.run_kit("minimum-spend", "10")  # It builds the pages again.
        self.assertEqual(self.state("ad-001"), "check")
        self.assertEqual(self.state("ad-001", "angle"), "sure")
        self.agree(self.ticket())
        self.assertEqual(self.state("ad-001"), "sure")
        self.assertEqual(self.state("ad-001", "angle"), "sure")


class Pictures(Loaded):
    """An offer that stands only in the picture has no sentence in the ad's words."""

    posts = ("Come by on Friday.",)
    files = "one.png|two.png"

    def see(self, sentence="Free clay today", **look):
        """Label the offer in the picture, and give the answer that waits."""
        spot = dict(part=1, box=[0.1, 0.2, 0.5, 0.6], source="ocr")
        spot |= dict(note=f"“{sentence}”" if sentence else "A red sign")
        tag = offer(
            offers_now="unclear",
            source_kind="image",
            full_sentence=sentence,
            evidence_ids=["look"],
            ending="complete",
        )
        self.save({"ad-001": tag}, "“Come by”", look=spot | look)
        return self.ticket() if sentence else self.open()

    def test_another_place_in_the_picture_is_another_answer(self):
        first = self.see()
        self.assertEqual(self.see(), first)
        self.assertEqual(self.see(box=[0.101, 0.199, 0.5, 0.604]), first)
        found = {first, self.see(box=[0.2, 0.2, 0.5, 0.6]), self.see(part=2)}
        found.add(self.see("Free glaze today"))
        self.assertEqual(len(found), 4)

    def test_without_a_sentence_the_note_counts(self):
        first = self.see(None)
        self.assertEqual(first["sentence"], "A red sign")
        self.assertEqual(self.see(None)["answer"], first["answer"])
        blue = self.see(None, note="A blue sign")
        self.assertNotEqual(blue["answer"], first["answer"])

    def test_a_yes_ends_with_another_place(self):
        first = self.see()
        self.agree(first)
        self.assertEqual(self.rows(), {})
        second = self.see(box=[0.5, 0.5, 0.9, 0.9])
        self.assertNotEqual(second, first)
        self.refused(first)


class EveryLanguage(Loaded):
    """All the sentences at once, as the ads of one account."""

    posts = [text for _, text, _, _ in CASES]

    def test_a_piece_waits_with_its_sentence_and_the_sentence_counts(self):
        names = [f"ad-{n:03d}" for n in range(1, len(CASES) + 1)]
        self.save(
            {
                name: offer(full_sentence=piece)
                for name, (_, _, piece, _) in zip(names, CASES)
            }
        )
        self.assertEqual(self.rows(), {})  # Only the whole sentence helps, and no yes.
        shown = {ad["ad"]: ad["labels"] for ad in self.data()["ads"]}
        for name, (case, _, _, sentence) in zip(names, CASES):
            with self.subTest(case):
                (row,) = (r for r in shown[name] if r["key"] == "offer_type")
                self.assertEqual((row["state"], row["needs_evidence"]), ("check", True))
                self.assertEqual(flat(row["sentence"]), flat(sentence))
        self.save(
            {
                name: offer(
                    full_sentence=sentence, ending="complete", **more(case, loaded=True)
                )
                for name, (case, _, _, sentence) in zip(names, CASES)
            },
            # These multilingual fixtures used to cite an unrelated English offer.
            # The whole sentence is the citation in the primary field.
            note="See the full sentence in the post.",
        )
        self.assertEqual(self.rows(), {})
        self.assertEqual({self.state(name) for name in names}, {"sure"})


class NewAds(Loaded):
    """An offer on a draft uses the same evidence checks as a loaded ad."""

    posts = (POST, NO)

    def setUp(self):
        super().setUp()
        self.no = offer(offers_now="unclear")
        self.save({"ad-001": self.no, "ad-002": self.no | dict(full_sentence=NO)})
        words = ("--headline", "Kiln Leaf", "--text", POST, "--permission", "yes")
        for n in (8, 9):
            picture = made.picture(self.home / f"new-{n}.png", n)
            self.run_kit("check-ad", picture, *words)
        self.agent("new-001", self.no)

    def agent(self, name, tag):
        """What the agent sends back for one new ad."""
        brand, tax, *_ = load_workspace(self.workspace)
        unit = new_ads.unit(new_ads.Drafts(self.workspace).one(name), brand)
        note = f"“{tag['full_sentence']}”"
        said = dict(id="words", source="primary", note=note)
        labels = dict(evidence=[said], axes=dict(offer_type=tag))
        vision = _complete(fill(labels, unit), unit, tax)
        unit["vision"] = vision | dict(
            taxonomy_version=tax["version"],
            source="model",
            model_ref="made-up-agent",
            prompt_version="evidence-v6",
            observed_at="2026-11-02T10:00:00Z",
            locale="en",
        )
        self.assertTrue(new_ads.keep(self.workspace, dict(units=[unit])))

    def good(self):
        """The answer that the new ad waits for."""
        (row,) = self.run_kit("check-ad", "new-001")["ask"]
        return row["if_yes"].split("--agree ")[1]

    def file(self, name="new-001"):
        return (self.workspace / f"ads/new/{name}.json").read_text("utf8")

    def yes(self, text, name="new-001"):
        return self.run_kit("check-ad", name, "--agree", text)

    def test_draft_exposes_the_current_offer_and_keeps_a_confidence_only_correction(
        self,
    ):
        (row,) = self.run_kit("check-ad", "new-001")["ask"]
        self.assertEqual(row["label"], "Offers")
        self.assertEqual(row["sentence"], FREE)
        answer = row["if_yes"].split("--agree ")[1]
        self.yes(answer)
        self.agent("new-001", self.no | dict(confidence=0.78))
        self.assertEqual(
            json.loads(self.file())["agreed"]["offer_type"],
            answer.split("=")[1],
        )
        self.assertNotIn("ask", self.run_kit("check-ad", "new-001"))
        self.agent("new-001", self.no | dict(condition=TENTH))
        (fresh,) = self.run_kit("check-ad", "new-001")["ask"]
        self.assertNotIn(answer, fresh["if_yes"])

    def test_a_yes_names_the_new_ad_and_its_sentence(self):
        good = self.good()
        for name, wrong in (
            ("the old short form", "offer_type=trial"),
            ("a loaded ad with these words", good[:-12] + self.ticket()[-12:]),
            ("another sentence", good[:-12] + self.ticket("ad-002")[-12:]),
            ("a loaded ad", good.replace("new-001", "ad-001")),
            ("another new ad", good.replace("new-001", "new-002")),
        ):
            with self.subTest(name):
                before = self.file()
                with self.assertRaises(ValueError):
                    self.yes(wrong)
                self.assertEqual(self.file(), before)
        self.yes(good)
        self.assertIn("offer_type", json.loads(self.file())["agreed"])
        with self.assertRaises(ValueError):
            self.yes(good)  # It doesn't wait any more.
        # A yes for a new ad says nothing about a loaded one with the same words.
        self.assertIn("ad-001", self.rows())

    def test_a_refusal_names_what_waits_for_this_ad(self):
        good = self.good()
        other = self.ticket("ad-002")
        for wrong in ("offer_type=trial", good[:-12] + "0" * 12, "need=choose_clay"):
            with self.subTest(wrong):
                with self.assertRaises(ValueError) as caught:
                    self.yes(wrong)
                self.assertIn(good, str(caught.exception))
                # The loaded ads have questions of their own.
                self.assertNotIn(other, str(caught.exception))

    def test_a_yes_ends_with_other_labels(self):
        good = self.good()
        self.yes(good)
        self.agent("new-001", self.no | dict(full_sentence=TENTH))
        with self.assertRaises(ValueError):
            self.yes(good)
