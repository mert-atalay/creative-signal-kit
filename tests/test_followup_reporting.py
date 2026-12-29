"""A punctuation change may matter. Partial playback data remains usable."""

import test_repair_briefs as ideas
import test_repair_video as films


class Proposals(ideas.Case):
    def test_D1_distinguish_opposites_and_visible_products(self):
        for left, right in (
            ("No, refunds are available.", "No refunds are available."),
            ("Free rentals ⛸️", "Free rentals 🎿"),
            ("Dinner included ✅", "Dinner included ❌"),
        ):
            for together in (True, False):
                with self.subTest(left=left, together=together):
                    self.fresh()
                    first = self.brief(message=left)
                    second = self.brief(message=right, title="Rental options")
                    if together:
                        self.keep(first, second)
                    else:
                        self.keep(first)
                        self.keep(second)
                    self.assertEqual([b["message"] for b in self.on_disk()], [left, right])

    def test_D2_space_at_amount_unit_does_not_make_a_new_proposal(self):
        for left, right in (("20%", "20 %"), ("$20", "$ 20"), ("15%", "15\u00a0%")):
            with self.subTest(left=left, right=right):
                self.fresh()
                first = self.brief(message=f"Save {left} today.")
                second = self.brief(message=f"Save {right} today.", title="This weekend")
                self.repeat(first, second)
                self.keep(first)
                self.repeat(second)

    def test_D2_real_amount_change_survives_and_title_only_repeat_does_not(self):
        first = self.brief(message="Save 20% today.")
        self.keep(first, self.brief(message="Save 25% today.", title="Studio club"))
        self.repeat(dict(first, title="Another idea"))
        self.assertEqual(len(self.on_disk()), 2)


class Playback(films.Films):
    def check_plays(self, days, expected):
        self.load(14_000, 1000, [days])
        names = ("shown", *films.NAMES)
        coverage = {
            key: [f"2026-10-{n:02d}" for n, values in enumerate(days, 1)
                  if i == 0 or values[i - 1] is not None]
            for i, key in enumerate(names)
        }
        lose = self.ask("lose")
        detail = self.ask("ad", "--ad", "ad-001")
        page = films.view_of(self.page.read_text("utf8"))["steps"]["ad-001"]
        for surface, row in (("lose", (lose.get("watched") or [{}])[0]),
                             ("ad", detail.get("watched") or {})):
            with self.subTest(surface=surface):
                self.assertEqual([row.get(k) for k in names], expected)
                for k in names:
                    self.assertEqual(row.get("days", {}).get(k), coverage[k])
        with self.subTest(surface="page"):
            self.assertEqual(page["watched"], expected)
            self.assertEqual(page.get("watched_days"), list(coverage.values()))
        self.no_group(lose)
        self.no_group(detail)
        stop = next(s for s in page["steps"] if s["key"] == "stop")
        self.assertEqual((stop["got"], stop["base"]),
                         (expected[1], 1000 * len(coverage["three_seconds"])))

    def test_D3_partial_second_day(self):
        self.check_plays([[100, 90, 80, 70, 60], [300, None, 200, None, None]],
                         [2000, 400, 90, 280, 70, 60])

    def test_D3_disjoint_days(self):
        self.check_plays([[100, None, None, None, None], [None, None, 200, None, None]],
                         [2000, 100, None, 200, None, None])

    def test_D3_nonconsecutive_zero_and_absent_counts(self):
        self.check_plays([[30, 0, None, None, 0], [None, 50, 45, None, None],
                          [70, None, 60, None, 20]], [3000, 100, 50, 105, None, 20])

    def test_D3_complete_days_keep_totals(self):
        self.load(14_000, 1000, [[[100, 90, 80, 70, 60], [300, 220, 200, 170, 140]]])
        row = self.ask("lose")["watched"][0]
        expected = [2000, 400, 310, 280, 240, 200]
        self.assertEqual([row[k] for k in ("shown", *films.NAMES)], expected)
        page = films.view_of(self.page.read_text("utf8"))
        self.assertEqual(page["steps"]["ad-001"]["watched"], expected)
