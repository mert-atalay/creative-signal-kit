"""Briefs keep a real difference, and no label decides that. Cases D1 and D2.

The pottery studio and its first-visit brief come from test_next_briefs.py. Everything
is fictional.
"""

import json
import re
import unicodedata

import ads_folder as made
import new_case
import repair_browser
import test_folder_compare as folders
import test_next_briefs as briefs
from src.creative_signal import pair_review

FIVE = "Make a bowl in five minutes."
FIRING = "Your first firing is included."
CARDS = "Four cards: the door, the coat hook, the apron and the wheel."
QUESTION = "One card asks: do I need to know anything? Then the wheel."
CHANGES = "Only the opening card. It asks the question that beginners send us."
KEEPS = "The photo of the wheel, the promise and the button."
DONE = r"(?i)\b(it|this|brief)([’']s| is) (done|made|finished)\b|\balready (done|made|ran)\b"


class Case(briefs.Briefs):
    """The studio with two ads about clay. Only the helpers are of use here."""

    def setUp(self):
        super().setUp()
        self.tag()

    def path(self):
        return self.workspace / "ads/briefs.json"

    def on_disk(self):
        return json.loads(self.path().read_text("utf8"))["briefs"]

    def keep(self, *some):
        """Save them. A refusal is a finding here and no crash."""
        try:
            return self.save(*some)
        except ValueError as problem:
            self.fail("A useful brief was refused: " + " ".join(str(problem).split()))

    def repeat(self, *some):
        """The kit refuses these, and nothing on the disk moves."""
        before = self.path().read_bytes() if self.path().exists() else None
        with self.assertRaises(ValueError) as caught:
            self.save(*some)
        after = self.path().read_bytes() if self.path().exists() else None
        self.assertEqual(after, before)
        return str(caught.exception)

    def fresh(self):
        """Forget what an earlier try has saved."""
        self.path().unlink(missing_ok=True)

    def nobody_says_done(self, text):
        for said in folders.sentences(text):
            if re.search(DONE, said):
                self.assertRegex(said, folders.SAID, "Labels alone finished a brief")

    def beside(self, brief, *names):
        self.assertEqual(brief["kind"], "variation")
        said = " ".join(brief["beside"])
        for name in names:
            self.assertIn(name, said)

    def like_ad(self, **changes):
        """The same labels as both ads that ran, with a promise of its own."""
        look = dict(picture_type="photo", visual_format="still_scene", format="static")
        same = dict(question="choose_clay", angle="comparison", **look)
        return self.brief(**{**same, "title": "Clay for a first bowl", **changes})


for _name in [n for n in vars(briefs.Briefs) if n.startswith("test_")]:
    setattr(Case, _name, None)  # They run in their own file.


class D1(Case):
    def two(self):
        return (
            self.brief(title="Five minutes", message=FIVE),
            self.brief(title="The first firing", message=FIRING),
        )

    def test_D1_two_promises_with_the_same_labels_in_one_file(self):
        done = self.keep(*self.two())
        self.assertEqual(done["added"], ["brief-001", "brief-002"])
        saved = self.on_disk()
        self.assertEqual([b["message"] for b in saved], [FIVE, FIRING])
        self.beside(saved[1], "brief-001")

    def test_D1_two_promises_saved_one_after_the_other(self):
        for n, brief in enumerate(self.two(), 1):
            self.assertEqual(self.keep(brief)["added"], [f"brief-{n:03d}"])
        self.keep(self.brief(title="Aprons", message="We lend you an apron."))
        saved = self.on_disk()
        self.beside(saved[1], "brief-001")
        self.beside(saved[2], "brief-001", "brief-002")

    def test_D1_a_planned_question_hook_next_to_the_demonstration(self):
        """The promise stays. The opening really changes, and so does the hook."""
        first = self.brief(message=FIVE)
        other = dict(title="The same, as a question", hook="question", show=QUESTION)
        planned = self.brief(message=FIVE, **other)
        for name, save in (("one file", 1), ("two files", 2)):
            with self.subTest(name):
                self.fresh()
                if save == 1:
                    self.keep(first, planned)
                else:
                    self.keep(first)
                    self.keep(planned)
                saved = self.on_disk()
                self.assertEqual([b["show"] for b in saved], [CARDS, QUESTION])
                self.assertEqual(
                    [b["hook"] for b in saved], ["demonstration", "question"]
                )
                self.beside(saved[1], "brief-001")

    def test_D1_another_promise_with_the_labels_of_an_ad_that_ran(self):
        self.keep(self.like_ad(message="We pick the clay for you, so just come."))
        (brief,) = self.on_disk()
        self.beside(brief, "ad-001")

    def test_D1_what_changes_and_what_stays_is_kept(self):
        self.keep(self.brief(message=FIVE, changes=CHANGES, keeps=KEEPS))
        (brief,) = self.on_disk()
        self.assertEqual((brief["changes"], brief["keeps"]), (CHANGES, KEEPS))
        (listed,) = self.run_kit("next-briefs")["briefs"]
        self.assertEqual((listed["changes"], listed["keeps"]), (CHANGES, KEEPS))

    def test_D1_those_two_lines_have_their_own_limits(self):
        for key in ("changes", "keeps"):
            for text in ("x" * 301, "Two\nlines", 7):
                with self.subTest(key=key, text=str(text)[:9]):
                    said = self.repeat(self.brief(**{key: text}))
                    self.assertIn(key, said)
                    self.assertNotIn("doesn’t know", said)

    def test_D1_the_request_tells_the_assistant_about_them(self):
        job = self.run_kit("next-briefs")
        said = json.dumps([job["write"], job["rules"]], ensure_ascii=False)
        for key in ("changes", "keeps"):
            with self.subTest(key):
                self.assertRegex(
                    said, rf"\b{key}\b\W*:|\bin {key}\b|\b{key} and\b|and {key}\b"
                )

    def test_D1_the_next_request_shows_what_a_saved_brief_is_about(self):
        self.keep(self.brief(message=FIVE))
        (listed,) = self.run_kit("next-briefs")["briefs"]
        wanted = dict(id="brief-001", status="suggested", message=FIVE, show=CARDS)
        wanted |= dict(hook="demonstration", question="first_visit", kind="new_reason")
        for key, value in wanted.items():
            with self.subTest(key):
                self.assertEqual(listed.get(key), value)
        path = self.workspace / "ads/to-brief.json"
        self.assertEqual(json.loads(path.read_text("utf8"))["briefs"], [listed])

    def test_D1_reopened_page_shows_promise_opening_and_what_moves(self):
        self.keep(
            self.brief(message=FIVE),
            self.brief(
                title="The same, as a question",
                message=FIVE,
                show=QUESTION,
                hook="question",
                changes=CHANGES,
                keeps=KEEPS,
            ),
        )
        self.run_kit("next-briefs", "--choose", "brief-002")
        said = repair_browser.read(self.workspace / "ads/index.html", "briefs")[
            "briefs"
        ]
        for words in (FIVE, CARDS, QUESTION, CHANGES, KEEPS, "Question"):
            with self.subTest(words):
                self.assertIn(words, said)
        second = said[: said.index("brief-001")]  # What they chose comes first.
        self.assertIn("brief-002", second)
        second = second[: second.index("brief-002")]  # The chips over the title.
        self.assertNotRegex(second, r"New look for a reason|New reason to care")

    def test_D1_labels_alone_never_finish_a_brief(self):
        """Another ad gets the same six labels. Nobody says it is the ad of this brief."""
        look = dict(picture_type="photo", visual_format="still_scene", format="static")
        self.keep(self.brief(message=FIVE, **look))
        rows = [made.ad(1), made.ad(2), made.ad(3, Headline="A tour of the kiln.")]
        made.write(self.ads, rows, made.days(1) + made.days(2) + made.days(3))
        self.confirm()
        self.tag(need="first_visit", angle="how_it_works", asset_type="photo")
        groups = self.run_kit("next-briefs")["groups"]["Customer questions"]
        (group,) = [one for one in groups if one["id"] == "first_visit"]
        self.assertEqual(group["which"], ["ad-003"])
        (brief,) = self.data()["briefs"]
        self.assertEqual(brief["status"], "suggested")
        self.nobody_says_done(json.dumps(brief, ensure_ascii=False))
        page = repair_browser.read(self.workspace / "ads/index.html", "briefs")[
            "briefs"
        ]
        self.nobody_says_done(page)

    def test_D1_the_labels_of_an_ad_never_finish_a_brief_written_later(self):
        """The same the other way round: the ad ran first."""
        self.keep(self.like_ad(message="We pick the clay for you, so just come."))
        (brief,) = self.data()["briefs"]
        self.nobody_says_done(json.dumps(brief, ensure_ascii=False))

    def test_D1_a_brief_with_a_reason_of_its_own_keeps_its_kind(self):
        """Control."""
        self.keep(
            self.brief(),
            self.like_ad(
                title="Clay on film", picture_type="walkthrough", format="video"
            ),
            self.like_ad(
                title="Clay for less", angle="objection", message="No clay to buy."
            ),
        )
        kinds = [brief["kind"] for brief in self.on_disk()]
        self.assertEqual(kinds, ["new_reason", "new_look", "angle_variation"])


class D2(Case):
    def test_D2_a_copy_with_only_another_title_is_a_repeat(self):
        """Control."""
        first, again = self.brief(message=FIVE), self.brief(message=FIVE, title="Fresh")
        self.assertIn("Brief 1", self.repeat(first, again))
        self.keep(first)
        self.assertIn("brief-001", self.repeat(again))

    def test_D2_a_copy_with_other_reasons_is_a_repeat(self):
        """Control."""
        self.keep(self.brief(message=FIVE))
        more = dict(title="Fresh", why="A survey says so.", if_it_fails="Drop it.")
        more |= dict(check=[], based_on=["ad-002"], evidence="research")
        self.assertIn("brief-001", self.repeat(self.brief(message=FIVE, **more)))

    def test_D2_a_copy_with_other_labels_is_a_repeat(self):
        """The same words and the same picture under a new label are nothing new."""
        first = self.brief(message=FIVE)
        for label in (
            dict(hook="question"),
            dict(question="choose_clay"),
            dict(angle="objection"),
            dict(audience=self.other),
            dict(visual_format="still_scene"),
        ):
            with self.subTest(label):
                self.fresh()
                again = self.brief(message=FIVE, title="Fresh", **label)
                self.assertIn("Brief 1", self.repeat(first, again))
        self.fresh()
        self.keep(first)
        again = self.brief(
            message=FIVE, title="Fresh", angle="objection", hook="number"
        )
        self.assertIn("brief-001", self.repeat(again))

    def test_D2_a_copy_in_another_spelling_is_a_repeat(self):
        promise = "You’ll make a bowl à deux."
        for name, text in (
            ("spaces", "You’ll  make a bowl à deux. "),
            ("capitals", "You’ll make a BOWL à deux."),
            ("apostrophe", "You'll make a bowl à deux."),
            ("letters in two signs", unicodedata.normalize("NFD", promise)),
        ):
            with self.subTest(name):
                self.fresh()
                again = self.brief(message=text, title="Fresh", angle="objection")
                self.assertIn(
                    "Brief 1", self.repeat(self.brief(message=promise), again)
                )

    def test_D2_a_dropped_brief_can_come_back(self):
        """Control. After that it counts again."""
        self.keep(self.brief(message=FIVE))
        self.run_kit("next-briefs", "--drop", "brief-001")
        again = self.brief(message=FIVE, title="Once more")
        self.assertEqual(self.keep(again)["added"], ["brief-002"])
        self.assertIn("brief-002", self.repeat(self.brief(message=FIVE)))
        self.assertEqual(
            [b["status"] for b in self.on_disk()], ["dropped", "suggested"]
        )

    def test_D2_one_bad_brief_saves_none(self):
        """Control. The good ones aren't half saved either."""
        self.keep(self.brief(message=FIVE))
        good = self.brief(
            title="Mess is fine", angle="objection", message="Mess is fine."
        )
        for name, bad in (
            ("a label that isn’t there", self.brief(question="nope", title="B")),
            ("no promise", self.brief(message=" ", title="B")),
            ("a repeat", self.brief(message=FIVE, title="B")),
        ):
            with self.subTest(name):
                self.assertIn("Brief 2", self.repeat(good, bad))
                self.assertEqual(len(self.on_disk()), 1)
        self.assertEqual(self.keep(good)["added"], ["brief-002"])

    def test_D2_an_unclear_label_gives_neither_a_veto_nor_something_new(self):
        """The reason of both ads isn't clear, so the kit can't tell. It says beside whom."""
        rows = [made.ad(n, Headline=f"Another headline {n}") for n in (1, 2)]
        made.write(self.ads, rows, made.days(1) + made.days(2))
        self.confirm()
        self.tag(sure=0.3)
        self.keep(self.like_ad(angle="benefit", message="We pick the clay for you."))
        (brief,) = self.on_disk()
        self.beside(brief, "ad-001")

    def test_D2_ads_without_labels_are_named_as_a_gap(self):
        """Control."""
        rows = [made.ad(1), made.ad(2), made.ad(3)]
        made.write(self.ads, rows, made.days(1) + made.days(2) + made.days(3))
        self.confirm()
        done = self.keep(self.brief(message=FIVE))
        self.assertIn("ad-003", done["notes"][0])
        self.assertEqual(self.on_disk()[0]["looked_at"], dict(ads=3, clear=2))

    def test_D2_the_assistant_reads_that_a_label_proves_nothing(self):
        """Control."""
        said = " ".join(self.run_kit("next-briefs")["rules"])
        self.assertRegex(
            said, r"(?i)label[^.]*\b(cannot|can[’']t|never)\b[^.]*(prove|show)"
        )


SPEND = "31.07"  # A week of it is 217.49.
KEYS = ("labels", "vision", "axes", "sums", "spend", "results", "performance", "agreed")
KEYS += ("comparisons", "message", "decision", "status", "score", "confidence")


class Blind(new_case.Case):
    """D2: the first reading knows no earlier label, score or result."""

    def blind(self, said, *more):
        text = said if isinstance(said, str) else json.dumps(said, ensure_ascii=False)
        for key in KEYS:
            self.assertNotIn(f'"{key}":', text)
        words = (
            "first_visit",
            "how_it_works",
            "still_scene",
            "choose_clay",
            "31.07",
            "217.49",
        )
        for word in (*words, *more):
            self.assertNotIn(word, text)

    def test_D2_what_check_ad_hands_over_is_blind(self):
        """Control."""
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, spend=SPEND))
        self.confirm()
        self.new()
        result = self.answer()
        self.assertTrue(result["direct_review"])
        for command in result["direct_review"]:
            with self.subTest(command.split()[-1]):
                job = self.run_kit("compare-ads", *command.split()[-2:])
                self.blind(job, "Made-up ad", result["answer"], result["because"])

    def test_D2_new_labels_and_results_change_nothing_in_the_packet(self):
        """Control."""
        self.new()
        self.answer()
        packet = lambda: self.run_kit("compare-ads", "new-001", "ad-001")
        before = packet()
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, 9, spend=SPEND))
        self.confirm()
        self.answer(angle="benefit", need="first_visit")
        self.assertEqual(packet(), before)

    def test_D2_the_packet_itself_is_blind(self):
        """Control. Even if the caller hands over everything it knows."""
        part = dict(file="a.png", media="image", sha256="a" * 64, note="A door")
        ad = dict(
            id="ad-001", name="Made-up ad 1", headline="Hi", text="Come", button="Go"
        )
        ad |= dict(format="static", parts=[part], sums=dict(spend=SPEND), score=9)
        ad |= dict(labels=dict(need=dict(value="first_visit")), vision=dict(axes={}))
        self.blind(
            pair_review.packet(ad, dict(ad, id="ad-002")), "Made-up ad", "A door"
        )


class BlindFolder(folders.Folder):
    def test_D2_the_folder_packet_has_no_labels_scores_or_results(self):
        """Control."""
        self.put()
        said = json.dumps(self.packet())
        for key in KEYS:
            self.assertNotIn(f'"{key}":', said)

    def test_D2_the_folder_packet_gives_no_worked_answer(self):
        """The shape names real files. It may not say what the answer about them is."""
        self.put()
        write = self.packet()["write"]
        for pair in write["pairs"]:
            for key in ("product", "promise", "layout", "execution"):
                with self.subTest(key):
                    self.assertNotIn(pair[key], ("same", "different", "unclear"))
