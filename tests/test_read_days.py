"""Every day on which a file was read stays known, also if the same file comes again.

Somebody can load an export, a second one, and then the first one again. A day they
correct later must not jump over any of those. All fictional.
"""

import json
import random

from pottery import SPEND
from src.creative_signal.ad_folder import read_folder
from test_import_order import Alone

SEEDS = (3, 11, 29, 47, 101)
STEPS = 30


class Exports(Alone):
    """One ad with one day of results. An export differs in its headline and spend."""

    def setUp(self):
        super().setUp()
        self.run_kit("load-ads", "--route", "files")

    def export(self, headline, spend="10.00"):
        """Put this export in the folder. Returns the code of each of its two files."""
        ad, day = self.first
        self.write("ads.csv", [ad | {"Headline": headline}])
        self.write("results.csv", [day | {SPEND: spend}])
        return read_folder(self.ads).digests

    def look(self, day, *words):
        """Load what is in the folder, as read on this day."""
        words = ("add-ads", self.ads, "--read-on", day, *words)
        code = self.run_kit(*words)["confirmation"]
        self.run_kit(*words, "--confirm", code)

    def correct(self, day):
        """Say that these files, which came in before, were read on another day."""
        step = self.run_kit("load-ads", "--read-on", day)
        if step["step"] != "nothing_new":
            self.run_kit("load-ads", "--confirm", step["confirmation"])
        return step

    def everything(self):
        """Every file of the workspace, and what the folder remembers."""
        paths = [p for p in self.workspace.rglob("*") if p.is_file()]
        paths.append(self.ads / "source.json")
        return {str(path): path.read_bytes() for path in paths}

    def settings(self):
        return json.loads((self.workspace / "ads/settings.json").read_text("utf8"))

    def history(self):
        return self.settings().get("read_history", {})

    def refused(self, day):
        """The kit says no before it changes anything, also what the page shows."""
        before = self.everything()
        with self.assertRaisesRegex(ValueError, "read on|loaded"):
            self.correct(day)
        self.assertEqual(self.everything(), before)

    def versions(self):
        return [v["headline"] for v in self.record(1)["versions"]]


class Again(Exports):
    """Export A on 10 November, B on 12 November, and A again on 15 November."""

    def setUp(self):
        super().setUp()
        self.a = self.export("Workshop A", "10.00")
        self.look("2026-11-10")
        self.b = self.export("Workshop B", "12.00")
        self.look("2026-11-12")
        self.export("Workshop A", "10.00")
        self.look("2026-11-15")
        self.export("Workshop B", "12.00")

    def test_a_day_before_the_first_time_of_the_other_file_is_refused(self):
        self.refused("2026-11-08")
        self.assertEqual(self.versions(), ["Workshop A", "Workshop B", "Workshop A"])
        self.assertEqual(self.ask("ad", "--ad", "ad-001")["ad"]["spend"], "USD 10.00")

    def test_the_same_day_as_the_other_file_is_refused_too(self):
        self.refused("2026-11-10")

    def test_a_day_after_the_last_time_of_the_other_file_is_refused(self):
        self.refused("2026-11-16")

    def test_a_day_that_passes_nothing_is_taken(self):
        for day in ("2026-11-11", "2026-11-14"):
            with self.subTest(day):
                step = self.correct(day)
                self.assertIn(f"now count as read on {day}", " ".join(step["check"]))
                self.assertEqual(len(self.versions()), 3)
                self.assertEqual(self.spend(), "10.00")
                self.assertEqual(self.settings()["read"][self.b["ads"]], day)

    def test_the_history_has_every_day_of_each_file(self):
        history = self.history()
        for name in ("ads", "results"):
            with self.subTest(name):
                self.assertEqual(
                    history.get(self.a[name]), ["2026-11-10", "2026-11-15"]
                )
                self.assertEqual(history.get(self.b[name]), ["2026-11-12"])
                self.assertEqual(self.settings()["read"][self.a[name]], "2026-11-15")

    def test_a_correction_takes_the_place_of_the_wrong_day(self):
        self.correct("2026-11-11")
        history = self.history()
        self.assertEqual(history.get(self.b["ads"]), ["2026-11-11"])
        self.assertEqual(history.get(self.b["results"]), ["2026-11-11"])
        self.assertEqual(history.get(self.a["ads"]), ["2026-11-10", "2026-11-15"])


class Often(Exports):
    def test_days_in_any_order_are_kept_once_and_sorted(self):
        file = self.export("Workshop A")
        for day in ("2026-11-12", "2026-11-05", "2026-11-12", "2026-11-09"):
            self.look(day)
        days = ["2026-11-05", "2026-11-09", "2026-11-12"]
        self.assertEqual(self.history(), {file["ads"]: days, file["results"]: days})
        self.assertEqual(set(self.settings()["read"].values()), {"2026-11-12"})

    def test_results_that_come_back_next_to_the_same_list_of_ads(self):
        """Only the numbers differ here. The list of ads is one file all the time."""
        for spend, day in (("10.00", "10"), ("12.00", "12"), ("10.00", "15")):
            self.export("Workshop A", spend)
            self.look(f"2026-11-{day}")
        self.export("Workshop A", "12.00")
        self.refused("2026-11-08")


class FromBefore(Exports):
    """A workspace from before the kit kept every day only has the last one."""

    def setUp(self):
        super().setUp()
        self.a = self.export("Workshop A", "10.00")
        self.look("2026-11-10")
        self.b = self.export("Workshop B", "12.00")
        self.look("2026-11-12")
        self.forget()

    def forget(self):
        """Leave the settings as an older kit wrote them."""
        path = self.workspace / "ads/settings.json"
        settings = self.settings()
        settings.pop("read_history", None)
        path.write_text(json.dumps(settings), encoding="utf8")

    def back(self, *, before=True):
        """A comes in again on the 15th, before or after the upgrade. Then B waits."""
        self.export("Workshop A", "10.00")
        self.look("2026-11-15")
        if before:
            self.forget()
        self.export("Workshop B", "12.00")

    def test_it_opens_and_loads_as_before(self):
        self.assertEqual(self.ask("ad", "--ad", "ad-001")["ad"]["spend"], "USD 12.00")
        look = self.run_kit("add-ads", self.ads, "--read-on", "2026-11-12")
        self.assertTrue(look["nothing_new"])
        self.correct("2026-11-11")
        self.assertEqual(self.versions(), ["Workshop A", "Workshop B"])

    def test_a_simple_correction_is_taken(self):
        """Control: with two files that came in once, nothing is in between."""
        for day in ("2026-11-13", "2026-11-11"):
            with self.subTest(day):
                self.correct(day)
                self.assertEqual(self.settings()["read"][self.b["ads"]], day)
                self.assertEqual(self.versions(), ["Workshop A", "Workshop B"])
                self.assertEqual(self.spend(), "12.00")
                self.forget()

    def test_a_simple_correction_past_the_other_file_is_refused(self):
        """Control: the last day of each file is enough to know this."""
        self.refused("2026-11-08")

    def test_a_day_before_the_first_time_of_the_other_file_is_refused(self):
        """The settings only have the 15th for A. It was there on the 10th too."""
        self.back()
        self.assertEqual(self.versions(), ["Workshop A", "Workshop B", "Workshop A"])
        for day in ("2026-11-08", "2026-11-10"):
            with self.subTest(day):
                self.refused(day)

    def test_a_file_that_came_back_after_the_upgrade_is_refused_too(self):
        """Control: from then on the kit keeps every day."""
        self.back(before=False)
        self.refused("2026-11-08")

    def test_a_day_that_passes_nothing_is_still_taken(self):
        """Control: the same as in a new workspace."""
        self.back()
        self.correct("2026-11-11")
        self.assertEqual(self.settings()["read"][self.b["ads"]], "2026-11-11")
        self.assertEqual(self.versions(), ["Workshop A", "Workshop B", "Workshop A"])
        self.assertEqual(self.spend(), "10.00")

    def test_the_next_load_keeps_the_days_it_knows(self):
        self.export("Workshop A", "10.00")
        self.look("2026-11-15")
        history = self.history()
        for name in ("ads", "results"):
            with self.subTest(name):
                self.assertEqual(
                    history.get(self.a[name]), ["2026-11-10", "2026-11-15"]
                )
                self.assertEqual(history.get(self.b[name]), ["2026-11-12"])


class Model:
    """What the days should be, worked out without the kit."""

    def __init__(self):
        self.days = {}

    def look(self, name, day):
        self.days.setdefault(name, set()).add(day)

    def correct(self, name, day):
        """If the last day of this file can become another one. None: not settled here."""
        last = max(self.days[name])
        if day == last:
            return True
        first, end = sorted((last, day))
        others = {d for n, days in self.days.items() if n != name for d in days}
        if any(first <= d <= end for d in others):
            return False
        own = self.days[name] - {last}
        if any(first <= d <= end for d in own):
            return None  # It only passes itself.
        self.days[name] = own | {day}
        return True


class AnyOrder(Exports):
    """Loads, the same files again and corrections, mixed by chance. Always the same."""

    def play(self, seed):
        """Go through the steps, and stop at the first one where the kit differs."""
        chance, model, files = random.Random(seed), Model(), {}
        done, counts = [], dict(refused=0, moved=0, again=0)
        for _ in range(STEPS):
            name = chance.choice("ABCD")
            day = f"2026-11-{chance.randint(2, 28):02d}"
            files[name] = self.export(f"Workshop {name}", f"1{'ABCD'.index(name)}.00")
            if name not in model.days or chance.random() < 0.4:
                counts["again"] += name in model.days
                done.append(f"{name} read on {day}")
                self.look(day)
                model.look(name, day)
            else:
                allowed = model.correct(name, day)
                if allowed is None:
                    continue
                done.append(f"{name} to {day} {'' if allowed else 'refused'}".strip())
                counts["moved" if allowed else "refused"] += 1
                before = self.everything()
                try:
                    self.correct(day)
                    taken = True
                except ValueError:
                    taken = False
                self.assertEqual(taken, allowed, "; ".join(done))
                if not taken:
                    self.assertEqual(self.everything(), before, "; ".join(done))
            yield files, model, done
        # Without all three, the steps of this seed would prove little.
        self.assertTrue(all(counts.values()), counts)

    def test_a_correction_is_taken_or_leaves_every_file_alone(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                self.setUp()
                for _ in self.play(seed):
                    pass

    def test_no_day_is_lost_except_by_a_correction(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                self.setUp()
                for files, model, done in self.play(seed):
                    days = {
                        code: sorted(model.days[name])
                        for name, codes in files.items()
                        for code in codes.values()
                    }
                    self.assertEqual(self.history(), days, "; ".join(done))
                    last = {code: found[-1] for code, found in days.items()}
                    self.assertEqual(self.settings()["read"], last, "; ".join(done))
