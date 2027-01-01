"""The labelled pottery studio with one new ad, built once and copied for each test.

Loading and labelling takes longer than most of these tests. My ads is only built where a
test looks at the page, and with the kit's own code.
"""

import json
import shutil
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pottery
import test_new_ad_answer as answers
from PIL import Image
from src.creative_signal import ad_import

GIFT = answers.GIFT
MUG, VASE, BOWL = "ad-007", "ad-008", "ad-009"
MUG_WORDS = (
    "A mug wants stoneware.",
    "It holds its shape while you learn to pull a handle.",
)
build = ad_import.refresh


class _Ready(answers.Cards):
    """Borrowed for its set-up. It has no test of its own."""

    def runTest(self):
        pass


@cache
def ready():
    """Twelve labelled ads that ran, and new-001, a gift ad that nobody has read yet."""
    made = _Ready()
    made.setUp()
    try:
        made.gift()
        keep = TemporaryDirectory()
        shutil.copytree(made.home, keep.name, dirs_exist_ok=True)
        return keep
    finally:
        made.doCleanups()


class Draft(pottery.Studio):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        shutil.copytree(ready().name, self.home, dirs_exist_ok=True)
        self.workspace, self.ads = self.home / "pottery", self.home / "pottery-ads"
        for where, what in (
            ("src.creative_signal.ad_store.mp4", pottery.film),
            ("src.creative_signal.ad_import.refresh", lambda *_, **__: None),
        ):
            quiet = patch(where, what)
            quiet.start()
            self.addCleanup(quiet.stop)

    # The workspace

    def page_data(self):
        """My ads, built by the kit as it is now."""
        build(self.workspace)
        return self.data()

    def card(self, ident="new-001"):
        rows = self.page_data()["fresh"]
        return next(row for row in rows if row["id"] == ident)

    def kept(self, ident="new-001"):
        path = self.workspace / f"ads/new/{ident}.json"
        return json.loads(path.read_text("utf8"))

    def reload(self, name="ads.csv", change=None):
        """Change the folder of the ads that ran, and bring it in again."""
        self.edit(name, change)
        with patch("src.creative_signal.ad_import.refresh", build):
            return self.load("2026-11-03")

    def one_ad(self, n, **changes):
        """Other words, another file or a no for one ad that ran."""

        def every(rows):
            for row in rows:
                if pottery.of(row, n):
                    row.update({key.replace("_", " "): v for key, v in changes.items()})

        return self.reload(change=every)

    # New ads

    def check(self, ident="new-001", *more):
        return self.run_kit("check-ad", ident, *more)

    def different(self, ident="new-001"):
        """The six answers as the assistant gets them."""
        return self.check(ident)["different"]

    def kind(self, ident="new-001"):
        return self.different(ident)["kind"]

    def add(self, file, headline=GIFT, text="none", *more, permission="yes"):
        words = ("--headline", headline, "--text", text, "--permission", permission)
        return self.run_kit("check-ad", file, *words, *more)["ad"]

    def answered(self, ident):
        """The answer on a new ad as My ads has it. It needs no labels."""
        from src.creative_signal import new_ads

        desk = new_ads._Desk(self.workspace)
        return desk.today(desk.drafts.one(ident))["answer"]

    def loaded(self, name):
        """The picture of an ad that ran, such as mug.png."""
        return self.ads / "media" / name

    def plain(self, name, color, size=(540, 675)):
        path = self.home / name
        Image.new("RGB", size, color).save(path)
        return path

    # Readings

    def _save(self, name, value):
        path = self.home / name
        path.write_text(json.dumps(value), encoding="utf8")
        return path

    def _seen(self, form, side, **more):
        point = form["write"][side]
        video = {k: 1000 if k == "end_ms" else 0 for k in point if k.endswith("_ms")}
        return dict(part=1, **more, **video)

    def whole(self, left, right, promise, template, *more, why="Made up", remember=True):
        """Read both whole ads and save that."""
        form = self.run_kit("compare-ads", left, right)
        reply = dict(code=form["code"], promise=promise, template=template, why=why)
        for side in ("left", "right"):
            film = form[side]["parts"][0]["media"] == "video"
            times = dict(start_ms=0, end_ms=1000) if film else {}
            reply[side] = dict(part=1, detail=f"What is on the {side}", **times)
        self.reply = self._save("whole.json", reply)
        words = ("compare-ads", left, right, "--review", self.reply, *more)
        return self.run_kit(*words, *(["--remember"] if remember else []))

    def first(self, left, right, visual, promise, *more, sound=(), remember=True):
        """One filled form for the two openings. `more` holds a second reader's."""
        form = self.run_kit("compare-ads", left, right, "--opening-only", *sound)
        one = lambda look, gain: dict(
            code=form["code"],
            visual=look,
            promise=gain,
            left=self._seen(form, "left", detail="Clay on a wheel", gain="A day out"),
            right=self._seen(form, "right", detail="A mug", gain="A good mug"),
        )
        reply = one(visual, promise)
        if more:
            reply = [dict(first=reply, second=one(*more))]
        self.opened = self._save("openings.json", reply)
        words = ("compare-ads", left, right, "--openings", self.opened, *sound)
        return self.run_kit(*words, *(["--remember"] if remember else []))

    def rows_saved(self):
        import sqlite3

        path = self.workspace / "ads/openings.sqlite"
        if not path.exists():
            return []
        con = sqlite3.connect(path)
        try:
            return con.execute("SELECT * FROM readings ORDER BY seq").fetchall()
        finally:
            con.close()
