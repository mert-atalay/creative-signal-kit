"""Plays at two moments of a video are two counts, not one group of people. Case D3.

Meta counts plays at 3 seconds, a quarter, half, three quarters and the end. Someone who
jumps ahead counts too, and in a short clip half comes before the third second. So no
share, no usual share and no advice may come from the two. All numbers are made up.
"""

import hashlib
import json
import re
from unittest.mock import patch

import ads_folder as made
import new_case
import repair_browser
import test_next_briefs as briefs
from page_numbers import view_of
from src.creative_signal.ad_folder import FILMS
from test_folder_compare import SAID, sentences

HEAD = (*made.RESULTS, *FILMS)
NAMES = ("three_seconds", "quarter", "half", "three_quarters", "end")
# Each set: how long the clips are, impressions a day, and the plays of each ad.
SHORT = (4_000, 1000, [[100, 300, 200, 100, 50]])
JUMPED = (14_000, 1000, [[100, 300, 100, 90, 50], *[[100, 300, 140, 90, 50]] * 3])
# Own numbers: nothing here is impossible. It still says nothing about who left.
LIKELY = (
    31_000,
    5000,
    [[2000, 1500, 700, 300, 90], *[[2000, 1900, 1500, 900, 400]] * 4],
)
SETS = {"four seconds": SHORT, "above all of them": JUMPED, "a likely gap": LIKELY}

GROUP = (
    r"(?i)\bof (those|these|them|the people)\b[^.]{0,60}\b(middle|half|halfway|end|3 seconds|3-second)"
    r"|\b(middle|half|halfway|end)\b[^.]{0,40}\bof (those|these|them)\b(?! five points)"
    r"|\bgot to the (middle|end)\b|\bwho watched 3 seconds\b"
)
LEFT = r"(?i)and then they leave|cut what|say the main point earlier|\bstayed\b|dropped off"


class Films(new_case.Base):
    """Ads with a video, a day of numbers for each, and one picture ad with labels."""

    def load(self, ms, seen, plays, clicks=None):
        """`plays` holds the five counts of each ad, or a list of them for more days."""
        ads, rows, media = [], [], self.ads / "media"
        media.mkdir(parents=True, exist_ok=True)
        for n, counts in enumerate(plays, 1):
            ads.append(
                made.ad(
                    n,
                    Files=f"film-{n}.mp4",
                    Format="video",
                    **{"Ad name": f"Wheel {n}"},
                )
            )
            (media / f"film-{n}.mp4").write_bytes(f"A made-up film {n}".encode())
            every = counts if isinstance(counts[0], list) else [counts]
            days = made.days(n, len(every), impressions=seen)
            for row, five in zip(days, every):
                row[4] = (clicks or [seen // 50] * len(plays))[n - 1]
                rows.append([*row, *("" if one is None else one for one in five)])
        n = len(plays) + 1
        ads.append(made.ad(n, **{"Ad name": "A photo"}))
        rows += [[*row, *[""] * 5] for row in made.days(n, 1)]
        made.write(self.ads, ads)
        made.table(self.ads / "results.csv", HEAD, rows)

        def reader(path):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            return dict(
                width=432, height=540, sha256=digest, dhash64=None, duration_ms=ms
            )

        length = patch("src.creative_signal.ad_store.mp4", reader)
        length.start()
        self.addCleanup(length.stop)
        self.confirm()
        self.photo = f"ad-{n:03d}"
        self.page = self.workspace / "ads/index.html"

    def each(self, test):
        """Do this with every set of numbers, each time in a workspace of its own."""
        for name, some in SETS.items():
            with self.subTest(name):
                self.setUp()
                self.load(*some)
                test(some[2])

    def ask(self, *words):
        return self.run_kit("ask-ads", *words)

    def no_group(self, found):
        """Nothing here takes the plays at one moment for a part of another one.

        A sentence that says they are no such part is fine.
        """
        if isinstance(found, (dict, list, tuple)):
            for one in found.values() if isinstance(found, dict) else found:
                self.no_group(one)
        for said in sentences(found) if isinstance(found, str) else ():
            if not re.search(SAID, said):
                self.assertNotRegex(said, GROUP)
                self.assertNotRegex(said, LEFT)

    def no_share(self, steps):
        """The step that compared the two is gone, or it holds no share any more."""
        for row in steps["steps"]:
            if row["key"] == "watch":
                self.assertIsNone(row["rate"])
                self.assertIsNone(row["usual"])
                self.assertNotIn(row["state"], ("weak", "strong", "usual"))
        self.assertNotEqual(steps["first"], "watch")


class D3(Films):
    def test_D3_ask_lose_takes_no_count_for_a_part_of_another(self):
        def test(plays):
            found = self.ask("lose")
            self.no_group(found)
            self.assertEqual(
                [row for row in found["ads"] if row["step"] == "Watch"], []
            )

        self.each(test)

    def test_D3_ask_ad_has_no_share_of_those_who_stayed(self):
        def test(plays):
            for n in range(1, min(len(plays), 2) + 1):
                found = self.ask("ad", "--ad", f"ad-{n:03d}")
                self.no_group(found)
                said = json.dumps(found, ensure_ascii=False)
                self.assertNotRegex(said, r"\b(140|200|100)(\.0+)?\s?%")
                self.assertNotIn("weakest step", found["say"])
                for step in found["steps"]:
                    if step["step"] == "Watch":
                        self.assertEqual((step["rate"], step["usual"]), (None, None))

        self.each(test)

    def test_D3_the_numbers_of_the_page_have_no_such_step(self):
        """The same rule stands in ads_numbers.js, for each choice of days."""

        def test(plays):
            view = view_of(self.page.read_text("utf8"))
            for where in ("steps", "advice"):
                for ad, steps in view[where].items():
                    if steps and ad != self.photo:
                        self.no_share(steps)

        self.each(test)

    def test_D3_a_person_reads_the_counts_and_no_share(self):
        def test(plays):
            said = repair_browser.read(self.page, "ad/ad-001")["ad/ad-001"]
            for name, count in zip(
                ("3 seconds", "A quarter", "Half", "Three quarters", "To the end"),
                plays[0],
            ):
                self.assertRegex(said, rf"{name}\s+{count:,}\b")
            self.no_group(said)
            self.assertNotRegex(said, r"\b(140|200|100)(\.0+)?\s?%")
            self.assertNotIn("Weakest step", said)

        self.each(test)

    def test_D3_no_brief_starts_from_it(self):
        """No weak step, and no goal that a new video would have to reach."""

        def test(plays):
            self.write_labels({self.photo: self.axes()})
            job = self.run_kit("next-briefs")
            self.assertEqual(
                [row for row in job["weak_steps"] if row["step"] == "watch"], []
            )
            self.assertNotIn("watch", job["choices"]["judge_by"])
            self.assertNotRegex(" ".join(job["rules"]), r"\bor watch\b|\bwatch,")
            self.no_group(job["rules"])

        self.each(test)

    def test_D3_a_brief_that_asks_for_it_gets_no_such_goal(self):
        self.load(*JUMPED)
        self.write_labels({self.photo: self.axes()})
        brief = dict(briefs.BRIEF, audience=self.audience, theme=self.theme)
        brief |= dict(format="video", judge_by="watch")
        path = self.home / "briefs.json"
        path.write_text(json.dumps(dict(briefs=[brief])), encoding="utf8")
        try:
            self.run_kit("next-briefs", "--briefs", path, "--assistant", "claude")
        except ValueError as problem:
            self.assertIn("judge_by", str(problem))
            return
        (saved,) = json.loads((self.workspace / "ads/briefs.json").read_text("utf8"))[
            "briefs"
        ]
        self.no_group(saved["finish"])
        self.assertNotRegex(saved["finish"]["good"], r"(?i)than your (other|usual)")

    def test_D3_another_weak_step_is_not_hidden_behind_it(self):
        """The clicks are weak too. That one is real, so it's the one to name."""
        ms, seen, plays = LIKELY
        self.load(ms, seen, plays, clicks=[60, 100, 100, 100, 100])
        (row,) = self.ask("lose")["ads"]
        self.assertEqual((row["ad"], row["step"]), ("ad-001", "Click"))
        self.assertEqual(
            view_of(self.page.read_text("utf8"))["advice"]["ad-001"]["first"], "click"
        )


class D3Controls(Films):
    """What was right before stays."""

    def shown(self, *, ad="ad-001"):
        """The five counts, in the answer and on the page."""
        rows = {row["ad"]: row for row in self.ask("lose")["watched"]}
        page = view_of(self.page.read_text("utf8"))["steps"][ad]["watched"]
        mine = [rows[ad][name] for name in ("shown", *NAMES)]
        self.assertEqual(mine, page)
        return mine

    def test_D3_the_counts_are_still_there(self):
        """Control. Also a count above an earlier one, and nobody caps it."""
        for name, (ms, seen, plays) in SETS.items():
            with self.subTest(name):
                self.setUp()
                self.load(ms, seen, plays)
                for n, counts in enumerate(plays, 1):
                    self.assertEqual(self.shown(ad=f"ad-{n:03d}"), [seen, *counts])

    def test_D3_a_missing_count_stays_missing(self):
        """Control. It is no zero, and the others stay."""
        counts = [100, None, 200, None, 50]
        self.load(14_000, 1000, [counts])
        self.assertEqual(self.shown(), [1000, *counts])
        said = repair_browser.read(self.page, "ad/ad-001")["ad/ad-001"]
        self.assertRegex(said, r"A quarter\s+–")
        self.assertRegex(said, r"Half\s+200\b")

    def test_D3_days_with_other_gaps_are_never_mixed(self):
        """Control. A count is of the days that have all of them, or of its own days."""
        self.load(14_000, 1000, [[[100, 90, 80, 70, 60], [300, None, 200, None, None]]])
        whole = [1000, 100, 90, 80, 70, 60]
        own = [2000, 400, 90, 280, 70, 60]
        for got, one, other in zip(self.shown(), whole, own):
            self.assertIn(got, (one, other))

    def test_D3_two_moments_from_two_days_make_no_share(self):
        """Control. One day has only the third second, the other one only half."""
        day_one, day_two = [100, None, None, None, None], [None, None, 200, None, None]
        self.load(14_000, 1000, [[day_one, day_two]] * 4)
        view = view_of(self.page.read_text("utf8"))
        for where in ("steps", "advice"):
            self.no_share(view[where]["ad-001"])
        found = self.ask("ad", "--ad", "ad-001")
        self.assertNotRegex(json.dumps(found), r"\b200(\.0+)?\s?%")
        stop = next(
            row for row in view["steps"]["ad-001"]["steps"] if row["key"] == "stop"
        )
        self.assertEqual((stop["got"], stop["base"]), (100, 1000))

    def test_D3_the_first_three_seconds_can_still_be_weak(self):
        """Control. Here both numbers are of all times it was shown."""
        ordinary = [3000, 2000, 1500, 900, 400]
        self.load(14_000, 10_000, [[1500, 1000, 750, 450, 200], *[ordinary] * 3])
        found = self.ask("lose")
        self.assertEqual(
            [(r["ad"], r["step"]) for r in found["ads"]],
            [("ad-001", "First 3 seconds")],
        )
        self.assertEqual(
            (found["ads"][0]["rate"], found["ads"][0]["usual"]), ("15.00%", "30.00%")
        )
        self.assertEqual(
            view_of(self.page.read_text("utf8"))["advice"]["ad-001"]["first"], "stop"
        )
        self.write_labels({self.photo: self.axes()})
        job = self.run_kit("next-briefs")
        self.assertEqual(job["weak_steps"], [dict(ad="ad-001", step="stop")])

    def test_D3_a_weak_click_is_still_named(self):
        """Control."""
        ordinary = [3000, 2000, 1500, 900, 400]
        self.load(14_000, 10_000, [ordinary] * 4, clicks=[80, 200, 200, 200])
        found = self.ask("ad", "--ad", "ad-001")
        self.assertIn("The weakest step is Click.", found["say"])
        steps = {row["step"]: row["rate"] for row in found["steps"]}
        self.assertEqual(
            (steps["First 3 seconds"], steps["Click"]), ("30.00%", "0.80%")
        )
        said = repair_browser.read(self.page, "ad/ad-001")["ad/ad-001"]
        self.assertRegex(said, r"Weakest step: Click")

    def test_D3_a_brief_can_still_be_judged_by_the_other_numbers(self):
        """Control."""
        self.load(*JUMPED)
        self.write_labels({self.photo: self.axes()})
        choices = self.run_kit("next-briefs")["choices"]["judge_by"]
        self.assertLessEqual({"stop", "click", "result"}, set(choices))
        brief = dict(briefs.BRIEF, audience=self.audience, theme=self.theme)
        path = self.home / "briefs.json"
        for n, step in enumerate(("stop", "click"), 1):
            words = dict(
                format="video",
                judge_by=step,
                title=f"By {step}",
                angle=("benefit", "objection")[n - 1],
            )
            words["message"] = f"Promise {n}."
            path.write_text(json.dumps(dict(briefs=[brief | words])), encoding="utf8")
            done = self.run_kit(
                "next-briefs", "--briefs", path, "--assistant", "claude"
            )
            self.assertEqual(done["added"], [f"brief-{n:03d}"])
