"""Follow a fictional comparison from the supplied copy to what a reader sees."""

import new_case
import test_folder_compare as folders
import test_new_ad_decision as decision
import test_repair_compare as pairs

CLIPS = (("You can", "You can’\u2060t join."), ("It won", "It won'\u200bt fade."))
COLLISIONS = (
    ("refunds are available", "No, refunds are available.", "No refunds are available."),
    ("Seats available", "Seats available 🟢.", "Seats available 🔴."),
)


class Folder(pairs.Folder):
    def test_C1_hidden_break_inside_a_contraction(self):
        for quote, text in CLIPS:
            for place in ("evidence", "terms"):
                with self.subTest(text=text, place=place):
                    self.assertIsNone(self.outcome("text", quote, text, place))

    def test_C2_context_must_distinguish_both_originals(self):
        for quote, first, second in COLLISIONS:
            for words in (first + " " + second, second + " " + first):
                for place in ("evidence", "terms"):
                    with self.subTest(text=words, place=place):
                        self.assertIsNone(self.outcome("text", quote, words, place))

    def test_C2_complete_evidence_remains_usable(self):
        for _, first, second in COLLISIONS:
            self.accepted("text", second, second)
            self.accepted("text", first, first, place="terms")

    def change(self, before, after):
        self.put(a=("Skywatch", "Learn the night sky", before))
        reply = self.reply(self.packet())
        reply["next_test"].update(change="button", to=after)
        return self.review(reply)

    def test_C3_no_invisible_change_or_unknown_baseline(self):
        for before, after in (
            ("none", "\u200b"), ("none", "none\u2060"),
            ("none", "\ufeff\u200b"), ("\u2060", "Reserve"),
        ):
            with self.subTest(before=before, after=after):
                with self.assertRaisesRegex(ValueError, r"(?i)button|next_test"):
                    self.change(before, after)

    def test_C3_new_visible_button_after_explicit_absence(self):
        self.assertIn("Reserve", self.change("none", "Reserve")["answer"])


class Workspace(pairs.Saved):
    def test_C1_clipped_quote_from_a_card(self):
        self.load(("Night hike", "Before you go", CLIPS[0][1], CLIPS[1][1]))
        for part, (quote, _) in enumerate(CLIPS, 1):
            with self.subTest(part=part):
                self.assertIsNone(self.outcome(dict(field="card", part=part, quote=quote)))

    def test_C2_ambiguous_fragment_after_reopening_saved_ads(self):
        self.load(*[("Bookings", f"{second} {first}") for _, first, second in COLLISIONS])
        for n, (quote, _, _) in enumerate(COLLISIONS, 2):
            with self.subTest(quote=quote):
                self.assertIsNone(self.outcome(dict(field="text", quote=quote), n))

    def test_C2_exact_sentence_does_select_the_correct_occurrence(self):
        _, first, second = COLLISIONS[0]
        self.load(("Bookings", f"{first} {second}"))
        result = self.review(dict(field="text", quote=second))
        self.assertEqual(result["evidence_in_ad"]["left"]["sentence"], second)


class Artwork(new_case.Case):
    def test_C4_no_single_variable_claim_for_changed_artwork(self):
        path = self.home / "pack.png"
        folders.card("Bonus kit USD 49", shape="cup").save(path)
        result = self.run_kit(
            "check-ad", path, "--headline", decision.HEAD, "--text", decision.TEXT,
            *decision.BUTTON, "--permission", "yes", "--testing", "picture",
        )
        for report in (result, self.run_kit("check-ad", result["ad"])):
            with self.subTest(report=report["answer"]):
                checks = decision.checks(report)
                self.assertEqual(checks["Words"][1], "same")
                self.assertEqual(checks["Picture"][1], "new")
                advice = " ".join((report["answer"], checks["As a test"][0],
                                   report["decision"]["next"]))
                self.assertNotRegex(advice, r"(?i)only that differs|run both to the same")
                self.assertRegex(advice, r"(?i)check|unknown|unclear|may|could|verify")

    def test_C4_real_copy_change_with_identical_artwork(self):
        report = self.new("door", *decision.BUTTON, "--testing", "headline",
                          headline="Your workshop starts here.", text=decision.TEXT)
        self.assertIn("headline", decision.checks(report)["As a test"][0].lower())
