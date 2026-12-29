"""Two selected fictional ads. Every external opinion is a simulated response."""

import json
from copy import deepcopy
from unittest.mock import patch

from test_folder_compare import A, B, C, D, E, FLASK, PNG, Folder, snapshot

CHOICES = ("same", "different", "unclear")
OPINION = dict(promise="same", layout="different", execution="unclear")


def vote(choices):
    answers = {}
    for name, choice in choices.items():
        probabilities = {value: float(value == choice) for value in CHOICES}
        answers[name] = dict(
            type="choice", choice=choice, confidence=1.0, probabilities=probabilities
        )
    return dict(answers=answers)


class CreativePair(Folder):
    def setUp(self):
        super().setUp()
        from tools.creative_pair import review

        self.review = review
        self.post = self.enterContext(patch("tools.creative_pair._post"))
        self.post.return_value = json.dumps(vote(OPINION)).encode()
        self.put(A, B)

    def pair(self, **options):
        return self.review(self.folder, A, B, permission=True, **options)

    def reading(self):
        return dict(
            code=self.pair()["code"],
            promise="different",
            layout="same",
            execution="different",
            left=dict(field="headline", quote=FLASK[A][0]),
            right=dict(field="text", quote=FLASK[B][1]),
            why="One keeps tea hot. The other avoids drips. The top band stays.",
        )

    def test_default_needs_permission_and_stays_local(self):
        before = snapshot(self.folder)
        with self.assertRaises(ValueError):
            self.review(self.folder, A, B)
        first = self.reading()
        self.assertTrue(first["code"])
        for assessment in (
            first,
            first | {"promise": "unclear", "layout": "unclear", "execution": "unclear"},
            first | {"left": {"part": 1, "detail": "A dark lid above a red flask."}},
        ):
            with self.subTest(assessment=assessment):
                original = deepcopy(assessment)
                self.assertEqual(
                    self.pair(assessment=assessment)["assessment"], original
                )
                self.assertEqual(assessment, original)
        self.assertEqual(snapshot(self.folder), before)
        self.post.assert_not_called()

    def test_only_the_selected_filenames_in_the_expected_order(self):
        self.put(A, B, C, D, E)
        first = self.reading()
        self.assertEqual(self.pair(assessment=first)["assessment"], first)
        for left, right in ((A, A), ("missing.png", B), ("../a.png", B), ("a", B)):
            with self.subTest(left=left, right=right), self.assertRaises(ValueError):
                self.review(self.folder, left, right, permission=True)
        for left, right in ((B, A), (C, B), (A, E)):
            with self.subTest(left=left, right=right), self.assertRaises(ValueError):
                self.review(self.folder, left, right, permission=True, assessment=first)
        self.post.assert_not_called()

    def test_invalid_or_unbound_evidence_never_becomes_a_reading(self):
        first = self.reading()
        for change in (
            dict(code="stale"),
            dict(promise="equal"),
            dict(layout="unknown"),
            dict(execution=True),
            dict(why=" "),
            dict(left=first["right"]),
            dict(right=dict(field="headline", quote=FLASK[B][1])),
            dict(left=dict(field="headline", quote="ot tea until")),
            dict(left=dict(part=2, detail="A flask in the middle.")),
            dict(right=dict(part=1, detail=" ")),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.pair(assessment=first | change)
        self.post.assert_not_called()

    def test_the_quote_cannot_clip_a_price(self):
        title = "Save $175 on a tea set."
        self.put(A, B, a=(title, FLASK[A][1], FLASK[A][2]))
        first = self.reading() | {"left": dict(field="headline", quote=title)}
        self.assertEqual(self.pair(assessment=first)["assessment"], first)
        for quote in ("Save $17", "$17", "Save $17.50"):
            with self.subTest(quote=quote), self.assertRaises(ValueError):
                self.pair(
                    assessment=first | {"left": dict(field="headline", quote=quote)}
                )
        self.post.assert_not_called()

    def test_an_old_reading_cannot_be_used_after_changing_either_source(self):
        first = self.reading()
        self.put(A, B, a=(FLASK[A][0], "The same flask in blue.", FLASK[A][2]))
        with self.assertRaises(ValueError):
            self.pair(assessment=first)
        self.put(A, B)
        (self.folder / B).write_bytes(PNG[C])
        with self.assertRaises(ValueError):
            self.pair(assessment=first)
        self.post.assert_not_called()

    def test_every_remote_route_needs_a_preview_and_exact_confirmation(self):
        first = self.reading()
        for reader in ("gemini", "decision", "judge"):
            args = {"reader": reader}
            if reader == "judge":
                args["assessment"] = first
            code = self.pair(**args)["confirm"]
            self.assertTrue(code)
            for flags in (
                dict(allow_upload=True),
                dict(confirm=code),
                dict(confirm=code + "x", allow_upload=True),
            ):
                with (
                    self.subTest(reader=reader, flags=flags),
                    self.assertRaises(ValueError),
                ):
                    self.pair(**args, **flags)
            with self.subTest(reader=reader), self.assertRaises(ValueError):
                self.review(self.folder, A, B, **args, allow_upload=True, confirm=code)
        self.post.assert_not_called()

    def test_upload_confirmation_is_specific_to_reader_sources_and_assessment(self):
        first = self.reading()
        decision = self.pair(reader="decision")["confirm"]
        judge = self.pair(reader="judge", assessment=first)["confirm"]
        with self.assertRaises(ValueError):
            self.pair(reader="gemini", allow_upload=True, confirm=decision)
        with self.assertRaises(ValueError):
            self.pair(
                reader="judge",
                allow_upload=True,
                confirm=judge,
                assessment=first | {"layout": "unclear"},
            )
        self.put(A, B, a=(FLASK[A][0], FLASK[A][1], "More about the lid"))
        with self.assertRaises(ValueError):
            self.pair(reader="decision", allow_upload=True, confirm=decision)
        self.put(A, B)
        (self.folder / A).write_bytes(PNG[D])
        with self.assertRaises(ValueError):
            self.pair(reader="decision", allow_upload=True, confirm=decision)
        self.post.assert_not_called()

    def test_judgment_cannot_replace_the_first_readers_evidence(self):
        self.put(A, B, C)
        before = snapshot(self.folder)
        first = self.reading()
        for bad in (None, first | {"code": "stale"}, first | {"why": ""}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.pair(reader="judge", assessment=bad)
        kept = deepcopy(first)
        args = dict(reader="judge", assessment=first)
        code = self.pair(**args)["confirm"]
        self.post.assert_not_called()
        result = self.pair(**args, allow_upload=True, confirm=code)
        self.post.assert_called_once()
        self.assertEqual(result["opinion"], OPINION)
        self.assertEqual(result["assessment"], kept)
        self.assertEqual(first, kept)
        self.assertEqual(snapshot(self.folder), before)

    def test_independent_decision_can_abstain_and_only_sees_the_selected_pair(self):
        self.put(A, B, C)
        before = snapshot(self.folder)
        code = self.pair(reader="decision")["confirm"]
        self.post.assert_not_called()
        result = self.pair(reader="decision", allow_upload=True, confirm=code)
        self.post.assert_called_once()
        reader, body = self.post.call_args.args
        self.assertEqual(reader, "decision")
        payload = body if isinstance(body, dict) else json.loads(body)
        self.assertEqual(set(payload["questions"]), set(OPINION))
        for question in payload["questions"].values():
            self.assertEqual(set(question["criteria"]), set(CHOICES))
        sent = json.dumps(payload)
        for name in (A, B):
            self.assertIn(FLASK[name][0], sent)
        self.assertNotIn(FLASK[C][0], sent)
        self.assertNotIn(str(self.folder), sent)
        self.assertEqual(result["opinion"], OPINION)
        self.assertEqual(snapshot(self.folder), before)

    def test_invalid_decisions_are_not_retried_or_completed_by_guessing(self):
        code = self.pair(reader="decision")["confirm"]
        incomplete = vote(OPINION)
        del incomplete["answers"]["layout"]
        inconsistent = vote(OPINION)
        inconsistent["answers"]["promise"]["confidence"] = 0.1
        for invalid in (incomplete, inconsistent, {"error": "unavailable"}):
            self.post.reset_mock()
            self.post.return_value = json.dumps(invalid).encode()
            with self.subTest(reply=invalid), self.assertRaises(ValueError):
                self.pair(reader="decision", allow_upload=True, confirm=code)
            self.post.assert_called_once()
