"""The made-up pottery studio in a folder of its own, to change and load again."""

import csv
import hashlib
import io
import json
import shutil
from contextlib import redirect_stderr
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import kit
from page_numbers import data_of, view_of
from src.creative_signal.contracts import ROOT
from src.creative_signal.intake import mp4
from src.creative_signal.onboard import onboard

EXAMPLE = ROOT / "examples/many-ads"
BOOKINGS = "Results (Class bookings, 7-day click)"
SPEND = "Amount spent (USD)"
DOOR, APRON, HOUR, WHEEL, SEAT, MUG, SHELF = 1, 2, 3, 4, 5, 7, 11


def of(row, n):
    """If a row of a file is about this ad."""
    return row["Ad ID"] == f"99000000000{n:03d}"


# What ffprobe says about the one video of the example. test_pottery_video checks it.
FILM = dict(
    width=432,
    height=540,
    sha256="d2df35626577649345fc5178c03c506d5c7f78e774b57324dcd698ea7660784f",
    dhash64=None,
    duration_ms=12000,
)


# An empty box at the end. It makes another file of the same film.
SAVED_AGAIN = b"\0\0\0\x08free"


def film(path):
    """The example's own video needs no ffprobe here. Any other one does."""
    data = path.read_bytes()
    digest = lambda some: hashlib.sha256(some).hexdigest()
    if digest(data.removesuffix(SAVED_AGAIN)) == FILM["sha256"]:
        return FILM | dict(sha256=digest(data))
    return mp4(path)


class Studio(TestCase):
    def setUp(self):
        if not shutil.which("ffprobe"):
            reader = patch("src.creative_signal.ad_store.mp4", film)
            reader.start()
            self.addCleanup(reader.stop)
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.workspace, self.ads = self.home / "pottery", self.home / "pottery-ads"
        shutil.copytree(EXAMPLE / "my-ads", self.ads)
        onboard(self.workspace, json.loads((EXAMPLE / "studio.json").read_text("utf8")))

    def run_kit(self, *words):
        args = ["--workspace", str(self.workspace), *map(str, words)]
        with redirect_stderr(io.StringIO()):
            return kit.execute(kit.parser().parse_args(args))

    def rows(self, name):
        with (self.ads / name).open(encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))

    def write(self, name, rows):
        with (self.ads / name).open("w", encoding="utf8", newline="") as file:
            out = csv.DictWriter(file, list(rows[0]), lineterminator="\n")
            out.writeheader()
            out.writerows(rows)

    def edit(self, name, change):
        """Change the rows of a file. `change` can also return other rows."""
        rows = self.rows(name)
        self.write(name, change(rows) or rows)

    def results(self, change, where=lambda row: True):
        """Change the results on some days. `change` takes one row."""

        def every(rows):
            for row in filter(where, rows):
                change(row)

        self.edit("results.csv", every)

    def multiply(self, *ads, results=1, spend=1):
        """These ads get so many times the results and the spend on each day.

        The same for both keeps what a result costs and gives a clear answer about it.
        """

        def more(row):
            if row[BOOKINGS]:
                row[BOOKINGS] = str(results * int(row[BOOKINGS]))
            if row[SPEND]:
                row[SPEND] = str(spend * Decimal(row[SPEND]))

        self.results(more, lambda row: any(of(row, n) for n in ads))

    def load(self, on="2026-11-02", *more):
        """Bring the folder in, as a person does after they read the preview."""
        words = ["add-ads", self.ads, "--read-on", on, *more]
        self.preview = self.run_kit(*words)
        return self.run_kit(*words, "--confirm", self.preview["confirmation"])

    def label(self, labels=EXAMPLE / "labels.json"):
        self.run_kit("save-topics", EXAMPLE / "topics.json")
        self.run_kit("save-labels", "--with", "assistant")
        words = ("--labels", labels, "--assistant", "example")
        return self.run_kit("save-labels", *words)

    def ask(self, *words):
        self.answer = self.run_kit("ask-ads", *words)
        return self.answer

    def page(self):
        return (self.workspace / "ads/index.html").read_text(encoding="utf8")

    def data(self):
        return data_of(self.page())

    def view(self, **choice):
        """What the page shows for a choice of days and ads."""
        return view_of(self.page(), **choice)

    def record(self, n):
        path = self.workspace / f"ads/records/ad-{n:03d}.json"
        return json.loads(path.read_text(encoding="utf8"))
