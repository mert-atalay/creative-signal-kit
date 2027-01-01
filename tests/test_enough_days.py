"""How many days have the result that counts now. A few are too short. All fictional."""

from pottery import APRON, BOOKINGS, SPEND, Studio, of
from src.creative_signal import ad_status as status
from src.creative_signal import brief_finish
from src.creative_signal.ad_import import load as saved

HOUR = 3  # The ad First hour.
SALES = "Results (Sales, 7-day click)"
WEEK = [f"2026-10-{day}" for day in range(25, 32)] + ["2026-11-01"]


class Grouped(Studio):
    """Ten ads, and the five with a dear result lead to another page."""

    CHEAP, DEAR = (2, 3, 4, 6, 7), (8, 9, 10, 11, 12)

    def put(self, days, on):
        rows = [
            self.row[n] | {"Day": day, SPEND: "100.00", BOOKINGS: count}
            for some, count in ((self.CHEAP, "10"), (self.DEAR, "4"))
            for n in some
            for day in days
        ]
        self.write("results.csv", rows)
        self.load(on)
        return {r["name"]: r["status"]["name"] for r in self.view()["pages"]["page"]}

    def test_a_group_needs_more_than_a_week_too(self):
        every = (*self.CHEAP, *self.DEAR)

        def links(rows):
            rows = [row for row in rows if any(of(row, n) for n in every)]
            for row in rows:
                page = "cheap" if any(of(row, n) for n in self.CHEAP) else "dear"
                row["Link"] = f"https://kiln.example/{page}"
            return rows

        self.edit("ads.csv", links)
        rows = self.rows("results.csv")
        self.row = {n: next(r for r in rows if of(r, n)) for n in every}
        early = dict.fromkeys(("/cheap", "/dear"), "Too early to say")
        self.assertEqual(self.put(WEEK[:7], "2026-11-01"), early)
        found = self.put(WEEK, "2026-11-02")
        self.assertEqual(found, {"/cheap": "Worth a test", "/dear": "Often costs more"})


class Measured(Studio):
    """First hour and Apron spend USD 100 a day each. Apron's results cost much less."""

    MORE, LESS = "10", "4"

    def setUp(self):
        super().setUp()
        self.edit("ads.csv", lambda rows: [r for r in rows if self.two(r)])
        rows = self.rows("results.csv")
        self.row = {
            n: next(r for r in rows if of(r, n)) | {SPEND: "100.00"}
            for n in (HOUR, APRON)
        }

    def two(self, row):
        return of(row, HOUR) or of(row, APRON)

    def put(self, days, on, name=BOOKINGS, cells=None, ads=(HOUR, APRON)):
        """Results for these days. `cells` replaces the numbers, None has no column."""
        cells = cells or {HOUR: self.LESS, APRON: self.MORE}
        rows = []
        for n in ads:
            for day in days:
                row = {k: v for k, v in self.row[n].items() if k != BOOKINGS}
                row["Day"] = day
                rows.append(row | ({name: cells[n]} if name else {}))
        self.write("results.csv", rows)
        self.load(on)

    def early(self, days=1, **window):
        """Nothing calls one of them better or worse: commands, page, groups, briefs."""
        words = [x for k, v in window.items() for x in (f"--{k}", v)]
        for question in ("more", "stop"):
            found = self.ask(question, *words)
            self.assertEqual(found["ads"], [], question)
            self.assertIn("too short to say", found["say"])
        for name in ("First hour", "Apron"):
            found = self.ask("ad", "--ad", name, *words)["ad"]
            self.assertEqual(found["status"], "Too early to say")
        choice = dict(first=window["from"], last=window["to"]) if window else {}
        view = self.view(**choice)
        self.assertEqual(view["quick"], days)
        rows = [row for page in view["pages"].values() for row in page]
        states = [row["status"] for row in rows if row["status"]]
        states += view["own"].values()
        self.assertEqual({state["key"] for state in states}, {"early"})
        self.assertEqual({state["name"] for state in states}, {"Too early to say"})
        lists = {row["key"] for row in view["moved"]["lists"]}
        self.assertFalse(lists & {"cheap", "dear"})
        if not window:
            self.assertFalse(self.proven("Apron"))

    def judged(self):
        self.assertEqual(
            [row["name"] for row in self.ask("more")["ads"]][:1], ["Apron"]
        )
        self.assertEqual(
            [row["name"] for row in self.ask("stop")["ads"]][:1], ["First hour"]
        )
        view = self.view()
        self.assertEqual(view["quick"], 0)
        own = {ad["title"]: view["own"][ad["ad"]]["key"] for ad in self.data()["ads"]}
        self.assertEqual(own, {"First hour": "costly", "Apron": "good"})
        # Two ads are no pattern, but not because of the days.
        groups = [row["status"] for page in view["pages"].values() for row in page]
        self.assertEqual({said["name"] for said in groups if said}, {"Too few ads"})
        self.assertTrue(self.proven("Apron"))

    def proven(self, name):
        """If a brief may say that this ad works well."""
        brand, _, ads, guide, settings = saved(self.workspace)
        rule = status.rule(ads, settings, status.quick_look(ads))
        ident = next(ad["ad"] for ad in ads if ad["name"] == name)
        brief = dict(evidence="own_result", based_on=[ident])
        return brief_finish.works(brief, ads, rule, brand, guide)

    def test_days_without_the_column_are_no_measured_days(self):
        self.put(WEEK[:1], "2026-10-26")
        self.early()
        self.put(WEEK[1:], "2026-11-03", name=None)
        self.early()
        # The spend of all the days still counts.
        self.assertEqual(self.ask("more")["all"]["spend"], "USD 1,600.00")
        self.assertEqual(self.ask("more")["all"]["results"], 14)

    def test_another_result_starts_over(self):
        self.put(WEEK, "2026-11-02")
        self.judged()
        self.put(WEEK[-1:], "2026-11-03", name=SALES)
        self.early()

    def test_enough_days_bring_the_answer_back(self):
        self.put(WEEK, "2026-11-02")
        self.put(WEEK[-1:], "2026-11-03", name=SALES)
        self.put(WEEK[1:], "2026-11-04", name=SALES)
        self.early(7)
        self.put(WEEK, "2026-11-05", name=SALES)
        self.judged()

    def test_empty_cells_are_no_measured_days(self):
        self.put(WEEK[:1], "2026-10-26")
        self.put(WEEK[1:], "2026-11-03", cells={HOUR: "", APRON: ""})
        for question in ("more", "stop"):
            self.assertEqual(self.ask(question)["ads"], [])
        self.assertFalse(self.proven("Apron"))

    def test_a_real_zero_is_a_measured_day(self):
        self.put(WEEK[:4], "2026-10-29")
        self.put(WEEK[4:], "2026-11-03", cells={HOUR: "0", APRON: "10"})
        self.judged()

    def test_the_chosen_days_count_for_themselves(self):
        before = [f"2026-10-{day}" for day in range(16, 25)]
        self.put(before, "2026-11-01")
        self.put(WEEK, "2026-11-02", name=None)
        self.judged()
        self.early(1, **{"from": before[-1], "to": WEEK[-1]})

    def test_one_ad_with_one_measured_day_gets_no_verdict(self):
        """The other one has enough. That says nothing about this one."""
        many = {HOUR: "10", APRON: "20"}
        self.put(WEEK, "2026-11-02", ads=[HOUR], cells=many)
        self.put(WEEK[:1], "2026-11-03", ads=[APRON], cells=many)
        self.put(WEEK[1:], "2026-11-04", name=None, ads=[APRON])
        self.assertNotIn("Apron", [row["name"] for row in self.ask("more")["ads"]])
        found = self.ask("ad", "--ad", "Apron")["ad"]
        self.assertEqual(found["status"], "Too early to say")
        self.assertIn("1 of 8 days has a number of results", found["why"])
        self.assertFalse(self.proven("Apron"))
        lists = {row["key"] for row in self.view()["moved"]["lists"]}
        self.assertNotIn("cheap", lists)

    def test_an_amount_of_their_own_still_counts(self):
        self.put(WEEK[:1], "2026-10-26", cells={HOUR: "4", APRON: "40"})
        self.put(WEEK[1:], "2026-11-03", name=None)
        self.run_kit("minimum-spend", "50")
        self.assertEqual([row["name"] for row in self.ask("more")["ads"]], ["Apron"])
        self.assertEqual(self.view()["rule"]["quick"], 0)

    def test_the_reason_says_what_is_missing(self):
        self.put(WEEK[:1], "2026-10-26")
        self.assertIn("One day is too short to say", self.ask("more")["say"])
        self.put(WEEK[1:], "2026-11-03", name=None)
        said = self.ask("more")["say"]
        self.assertIn("Only 1 of 8 days has a number of results", said)
