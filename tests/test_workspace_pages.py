"""The pages in a workspace: where to start, a brief for the designer, what comes next."""

import io
import json
import shlex
from contextlib import chdir, redirect_stderr
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

import ads_folder
import kit
from src.creative_signal import campaign, ledger
from src.creative_signal.assistant_labels import code_of
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard
from src.creative_signal.pages import workspace_pages
from src.creative_signal.workspace import load_workspace
from src.creative_signal.workspace_html import render_workspace

PAGES = ["index.html", "brief.html", "campaign.html", "import.html"]
ART = [ROOT / f"examples/board/art/frame-{n}.webp" for n in (0, 4)]


def results(*names, days=14):
    """Up to two weeks of made-up daily results for one or two ads of the studio."""
    head, *rows = (ROOT / "examples/board/delivery.csv").read_text().splitlines()
    out = [head]
    for old, new in zip(("field", "detail"), names):
        out += [
            row.replace(f",{old},", f",{new},").replace("demo,", "kilnleaf,")
            for row in rows
            if f",{old}," in row
        ][:days]
    return "\n".join(out) + "\n"


class Page(HTMLParser):
    """Collect the links, the commands and the words a person sees."""

    def __init__(self, text):
        super().__init__()
        self.links, self.commands, self.words = [], [], []
        self.inside = []
        self.feed(text)
        self.text = " ".join(" ".join(self.words).split())

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "title", "code"):
            self.inside.append(tag)
        if tag == "a":
            self.links.append([dict(attrs)["href"], ""])
            self.inside.append(tag)

    def handle_endtag(self, tag):
        if tag in self.inside:
            self.inside.remove(tag)

    def handle_data(self, data):
        if {"style", "script", "title"} & set(self.inside):
            return
        self.words.append(data)
        if "code" in self.inside:
            self.commands.append(data)
        if "a" in self.inside:
            self.links[-1][1] += data


class Case(TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.work = self.tmp / "studio"
        self.answers = read(ROOT / "examples/brand-session.json")
        self.answers.pop("start_with", None)

    def build(self, **answers):
        """Set up the fictional studio. An answer of None is one nobody gave."""
        answers = {**self.answers, **answers}
        onboard(self.work, {k: v for k, v in answers.items() if v is not None})
        return self.page()

    def page(self, name="index.html"):
        return Page((self.work / name).read_text(encoding="utf8"))

    def call(self, *argv):
        return kit.execute(
            kit.parser().parse_args(["--workspace", str(self.work), *map(str, argv)])
        )

    def edit(self, name, change):
        path = self.work / name
        data = read(path)
        change(data)
        path.write_text(json.dumps(data), encoding="utf8")


class WorkspacePages(Case):
    def test_the_first_button_follows_the_answer(self):
        page = self.build(start_with="new_ad")
        self.assertEqual(
            page.links[:2],
            [
                ["brief.html", "Open the brief for your new ad →"],
                ["campaign.html", "Or compare two ads you already ran"],
            ],
        )
        self.assertEqual(read(self.work / "workspace.json")["start_with"], "new_ad")
        self.edit("workspace.json", lambda w: w.update(start_with="compare_ads"))
        self.call("pages")
        self.assertEqual(
            self.page().links[:2],
            [
                ["campaign.html", "Compare two ads you already ran →"],
                ["brief.html", "Or brief a new ad"],
            ],
        )

    def test_without_an_answer_both_ways_are_offered(self):
        page = self.build()
        self.assertNotIn("start_with", read(self.work / "workspace.json"))
        self.assertEqual(
            page.links[:2],
            [
                ["brief.html", "Brief a new ad →"],
                ["campaign.html", "Compare two ads you already ran →"],
            ],
        )

    def test_another_answer_is_refused(self):
        with self.assertRaisesRegex(ValueError, "new_ad or compare_ads"):
            self.build(start_with="both")
        self.assertFalse(self.work.exists())

    def test_every_link_opens_from_the_start(self):
        for start in ("new_ad", "compare_ads", None):
            with self.subTest(start=start):
                self.work = self.tmp / f"start-{start}"
                self.build(start_with=start)
                for name in PAGES:
                    for href, _ in self.page(name).links:
                        if href.startswith("https://github.com/mert-atalay/"):
                            continue
                        self.assertTrue((self.work / href).is_file(), (name, href))

    def test_the_links_in_a_copy_kept_elsewhere_still_work(self):
        self.build(start_with="new_ad")
        copy = self.tmp / "reports" / "settings.html"
        self.call("status", "--html", copy)
        form = self.tmp / "forms" / "deep" / "two-ads.html"
        self.call("campaign-form", "--output", form)
        for file, link in (
            (copy, "../studio/brief.html"),
            (form, "../../studio/import.html"),
        ):
            page = Page(file.read_text(encoding="utf8"))
            local = [href for href, _ in page.links if not href.startswith("https:")]
            self.assertIn(link, local)
            for href in local:
                self.assertTrue((file.parent / href).is_file(), href)

    def test_a_folder_name_with_spaces_and_signs_works_everywhere(self):
        self.work = self.tmp / "Tom & Ana"
        page = self.build(start_with="new_ad")
        self.assertEqual(
            {Path(shlex.split(command)[3]) for command in page.commands},
            {self.work.resolve()},
        )
        raw = (self.work / "index.html").read_text(encoding="utf8")
        self.assertIn("Tom &amp; Ana", raw)
        self.assertNotIn("Tom & Ana", raw)
        copy = self.tmp / "reports" / "settings.html"
        self.call("status", "--html", copy)
        links = [href for href, _ in Page(copy.read_text(encoding="utf8")).links]
        self.assertIn("../Tom%20%26%20Ana/brief.html", links)

    def test_every_command_on_the_page_is_real_and_complete(self):
        self.work = self.tmp / "my studio"
        page = self.build(start_with="new_ad")
        self.assertGreater(len(page.commands), 3)
        for command in page.commands:
            words = shlex.split(command)
            self.assertEqual(words[:3], ["python", "kit.py", "--workspace"])
            self.assertEqual(Path(words[3]), self.work.resolve())
            kit.parser().parse_args(words[2:])

    def run_the_page(self, start, *files):
        """Type each command of the page in order, with files at the names it shows."""
        page = self.build(start_with=start)
        self.edit(
            "brief.json",
            lambda b: b["copy"].update(
                headline="Start here.", primary="Find the door."
            ),
        )
        (self.tmp / "private").mkdir()
        for name, source in files:
            Image.open(source).save(self.tmp / "private" / name)
        ran = []
        with chdir(self.tmp), patch("builtins.input", return_value="n"):
            for command in page.commands:
                words = shlex.split(command)[2:]
                if words[2] == "add-ads":  # Another way in. Only look, save nothing.
                    ads_folder.write(words[3], [ads_folder.ad(1)], ads_folder.days(1))
                if words[2] == "first-campaign":
                    self.download_the_form(Path(words[3]))
                if words[2] == "match":
                    names = [u["revision_id"] for u in read(Path(words[3]))["units"]]
                    Path(words[4]).write_text(results(*names), encoding="utf8")
                    code = kit.execute(kit.parser().parse_args(words))["confirmation"]
                    words += ["--confirm", code]
                kit.execute(kit.parser().parse_args(words))
                ran.append(words[2])
        self.assertIn("learning/index.html", [href for href, _ in self.page().links])
        return ran

    def download_the_form(self, target):
        """What the two-ad form hands over for two ads without labels."""
        brand, tax, _, brief, _ = load_workspace(self.work)
        ads = [
            dict(
                revision=name,
                concept=name,
                digest=sha256(Path("private", file).read_bytes()).hexdigest(),
                headline="Start here.",
                primary="Find the door.",
                cta=brand["allowed_ctas"][0],
                rights=True,
                reviewed=False,
                need=None,
                hook=None,
                confidence=None,
                evidence="headline",
            )
            for name, file in (("one", "a.png"), ("two", "b.png"))
        ]
        plan = dict(
            schema=campaign.VERSION,
            settings=campaign._settings(brand, tax, brief),
            locale="en",
            ads=ads,
        )
        target.write_text(json.dumps(plan), encoding="utf8")

    def test_the_commands_for_a_new_ad_work_in_their_order(self):
        self.assertEqual(
            self.run_the_page("new_ad", ("new-ad.png", ART[0])),
            ["first-ad", "save-labels", "match", "pages"],
        )
        self.assertIn("0 of 1 ads have labels", self.page().text)

    def test_the_commands_for_two_ads_work_in_their_order(self):
        self.assertEqual(
            self.run_the_page("compare_ads", ("a.png", ART[0]), ("b.png", ART[1])),
            ["first-campaign", "add-ads", "save-labels", "match", "pages"],
        )
        self.assertIn("0 of 2 ads have labels", self.page().text)

    def test_the_sample_form_says_it_is_a_sample(self):
        """The front page links to it, and it takes real pictures."""
        file = ROOT / "examples/campaign.html"
        sample = Page(file.read_text(encoding="utf8"))
        self.assertIn("This is a sample with a made-up brand.", sample.text)
        self.assertIn(["start.html", "set up your brand"], sample.links)
        self.build()
        self.assertNotIn("sample", self.page("campaign.html").text)

    def test_the_first_commands_say_what_to_type_with_uv(self):
        """The README installs the kit with uv, where `python kit.py` finds no packages."""
        self.build(start_with="compare_ads")
        pages = [self.work / name for name in ("index.html", "campaign.html")]
        pages += [ROOT / "examples" / name for name in ("start.html", "portfolio.html")]
        for file in pages:
            with self.subTest(file.name):
                self.assertIn(
                    "type uv run --locked kit.py in place of python kit.py",
                    Page(file.read_text(encoding="utf8")).text,
                )
        for name in ("README.md", "docs/onboarding.md", "docs/first-campaign.md"):
            with self.subTest(name):
                self.assertIn(
                    "type `uv run --locked kit.py` in place of `python kit.py`",
                    (ROOT / name).read_text(encoding="utf8"),
                )

    def test_labelling_is_a_step_with_its_ways_and_what_each_needs(self):
        text = self.build(start_with="compare_ads").text
        self.assertIn("Label what each ad shows", text)
        for words in (
            "without labels you can only compare numbers",
            "An AI chat",
            "No API key",
            "By hand",
            "Your assistant",
            "Gemini",
            "documented image rights",
            "your approval to upload",
            "20 ads at a time",
        ):
            self.assertIn(words, text)

    def test_the_steps_keep_the_labels(self):
        """The form saves its labels in the download. An assistant saves a new file."""
        for start in ("new_ad", "compare_ads", None):
            self.work = self.tmp / f"start-{start}"
            page = self.build(start_with=start)
            command = next(c for c in page.commands if " match " in c)
            draft = shlex.split(command)[5]
            with self.subTest(start=start):
                self.assertEqual(page.text.count("before you download"), 2)
                self.assertIn(f"in place of {draft}", page.text)
                self.assertIn("The first run saves nothing.", page.text)
                self.assertIn("run it again with --confirm", page.text)

    def test_each_way_says_how_many_ads_it_takes_and_what_leaves(self):
        text = self.build(start_with="new_ad").text
        # The form needs a pair. One new ad goes to an assistant or Gemini.
        self.assertNotIn("one or two ads", text)
        self.assertIn("An AI chat For two ads", text)
        self.assertIn("By hand For two ads", text)
        self.assertIn("Your assistant For one ad or many", text)
        self.assertIn(
            "The picture, the ad’s words and your lists of audiences, needs and themes "
            "go to that company.",
            text,
        )
        self.assertIn("The pictures and words go to that company.", text)

    def two_drafts(self):
        """Two ads added with `prepare`, without labels."""
        batch = None
        for n, picture in enumerate(ART):
            brief = self.tmp / f"brief-{n}.json"
            data = read(self.work / "brief.json")
            data.update(revision_id=f"ad-{n}", execution_id=f"ad-{n}")
            data["copy"].update(headline="Start here.", primary="Find the entrance.")
            data["checks"]["rights"] = "documented"
            brief.write_text(json.dumps(data), encoding="utf8")
            out = self.tmp / f"batch-{n}.json"
            more = ["--append", batch] if batch else []
            self.call("prepare", brief, "--media", picture, *more, "--output", out)
            batch = out
        return batch

    def label(self, batch, *names):
        """What an assistant saves for these ads, and the reply it gets."""
        units = {u["revision_id"]: u for u in read(batch)["units"]}
        nothing = {"evidence": [], "axes": {}, "segments": [{"tags": {}}]}
        labels = {n: dict(nothing, code=code_of(units[n])) for n in names}
        saved, answer = self.tmp / "labelled.json", self.tmp / "labels.json"
        answer.write_text(json.dumps(labels), encoding="utf8")
        return self.call(
            *("save-labels", batch, "--media", *ART, "--labels", answer),
            *("--assistant", "claude", "--output", saved),
        )

    def test_the_commands_after_labelling_a_draft_lead_to_the_board(self):
        """A board leaves drafts out, so a draft goes through match first."""
        self.build(start_with="compare_ads")
        report = self.label(self.two_drafts(), "ad-0", "ad-1")
        saved, daily = self.tmp / "labelled.json", self.tmp / "delivery.csv"
        daily.write_text(results("ad-0", "ad-1"), encoding="utf8")
        (self.tmp / "private").mkdir()
        ran = []
        with chdir(self.tmp):
            for command in report["see_them"].values():
                words = shlex.split(command)
                self.assertEqual(words[:3], ["python", "kit.py", "--workspace"])
                self.assertEqual(Path(words[3]), self.work.resolve())
                self.assertIn(saved.resolve(), map(Path, words))
                at = words.index("PICTURES")
                words[at : at + 1] = map(str, ART)
                words = [str(daily) if w == "RESULTS.csv" else w for w in words[2:]]
                reply = kit.execute(kit.parser().parse_args(words))
                if "confirmation" in reply:
                    words += ["--confirm", reply["confirmation"]]
                    kit.execute(kit.parser().parse_args(words))
                ran.append(words[2])
        self.assertEqual(ran, ["portfolio", "match"])
        for name in ("ads.html", "result/board.html"):
            text = (self.tmp / "private" / name).read_text(encoding="utf8")
            self.assertIn("assistant-claude", text)
        self.assertIn("2 of 2 ads have labels", self.page().text)

    def match(self, batch, rows, out, *more, ago=0):
        """Look first, then confirm. `ago` is how many seconds earlier it happened."""
        daily = self.tmp / f"{out}.csv"
        daily.write_text(rows, encoding="utf8")
        stamp = datetime.now(timezone.utc) - timedelta(seconds=ago)
        stamp = stamp.isoformat(timespec="seconds").replace("+00:00", "Z")
        words = ("match", batch, daily, "--output", self.tmp / out, *more)
        if "--status" not in more:
            words += ("--status", "active")
        with patch("src.creative_signal.first_run.now", return_value=stamp):
            code = self.call(*words)["confirmation"]
            return self.call(*words, "--confirm", code)

    def days(self):
        """The reported days of each ad in the history."""
        brand, tax, *_ = load_workspace(self.work)
        today = datetime.now(timezone.utc).date().isoformat()
        ads = ledger.snapshot(
            self.work / "learning/history.sqlite",
            "kilnleaf",
            today,
            brand=brand,
            tax=tax,
        )["revisions"]
        return {
            ad["revision_id"]: [scope["totals"]["days"] for scope in ad["scopes"]]
            for ad in ads
        }

    def test_later_results_take_the_third_step_again(self):
        """A file in the inbox is refused without a list of every ad. A match brings it."""
        page = self.build(start_with="compare_ads")
        self.assertIn("For later results, do step 3 again", page.text)
        self.assertIn("Days you already added count once.", page.text)
        self.assertNotIn("inbox", page.text)
        self.assertFalse([c for c in page.commands if "learn sync" in c])
        checklist = (self.work / "checklist.txt").read_text(encoding="utf8")
        self.assertNotIn("inbox", checklist)
        self.assertIn("step 3 in index.html", checklist)
        batch = self.two_drafts()
        self.match(batch, results("ad-0", "ad-1", days=7), "first", ago=5)
        self.assertEqual(self.days(), {"ad-0": [7], "ad-1": [7]})
        self.assertIn("do step 3 again", self.page().text)
        self.assertNotIn("inbox", self.page().text)
        self.match(batch, results("ad-0", "ad-1"), "second")
        self.assertEqual(self.days(), {"ad-0": [14], "ad-1": [14]})

    def test_with_a_verified_list_of_ads_later_results_go_into_the_inbox(self):
        self.build(start_with="compare_ads")
        batch = self.two_drafts()
        self.match(batch, results("ad-0", "ad-1", days=7), "first", ago=5)
        verify = ("verify-inventory", self.tmp / "first/verified-batch.json")
        verify += ("--captured-at", "now")
        verify += ("--output", self.work / "learning/inventory.json")
        self.call(*verify, "--confirm", self.call(*verify)["confirmation"])
        for inbox in (self.work / "learning/inbox", self.tmp / "my exports"):
            inbox.mkdir(exist_ok=True)
            if inbox.name == "my exports":
                self.call("learn", "init", "--inbox", inbox)
            self.call("pages")
            page = self.page()
            with self.subTest(inbox.name):
                self.assertNotIn("do step 3 again", page.text)
                self.assertIn(
                    f"put the new file in {inbox.resolve().as_posix()} and run this",
                    page.text,
                )
                command = next(c for c in page.commands if "learn sync" in c)
                (inbox / "later.csv").write_text(
                    results("ad-0", "ad-1"), encoding="utf8"
                )
                reply = kit.execute(kit.parser().parse_args(shlex.split(command)[2:]))
                self.assertTrue(reply["valid"])
                self.assertEqual(self.days(), {"ad-0": [14], "ad-1": [14]})

    def test_ads_that_ended_get_their_own_status(self):
        """Two ads that already ran have often ended, and the command says active."""
        text = self.build(start_with="compare_ads").text
        self.assertIn("If the ads have ended, type recent in place of active", text)

    def test_a_picture_of_an_ad_without_results_is_named_at_the_first_look(self):
        self.build(start_with="compare_ads")
        batch, daily = self.two_drafts(), self.tmp / "one.csv"
        daily.write_text(results("ad-0"), encoding="utf8")
        words = ("match", batch, daily, "--status", "active", "--previews", *ART)
        with self.assertRaisesRegex(
            ValueError,
            "Picture 2: ad-1 isn't on this page. The board shows complete ads that ran"
            " and have results.",
        ):
            self.call(*words, "--output", self.tmp / "out")
        self.assertFalse((self.tmp / "out").exists())
        words = (*words[:-1], "--output", self.tmp / "out")
        self.call(*words, "--confirm", self.call(*words)["confirmation"])
        self.assertTrue((self.tmp / "out/board.html").is_file())

    def test_more_ideas_can_be_added_until_there_are_results(self):
        """The page asks for them, so an empty history can't stand in the way."""
        few = dict(audiences=["first_time_visitors"], themes=["studio_orientation"])
        self.build(start_with="compare_ads", **few)
        batch = self.two_drafts()
        self.call("portfolio", batch, "--output", self.tmp / "before.html")
        self.call("learn", "sync")
        self.edit("brand.json", lambda b: b["audiences"].append("returning_visitors"))
        self.edit("brand.json", lambda b: b["themes"].append("evening_classes"))
        self.call("portfolio", batch, "--output", self.tmp / "after.html")
        self.assertTrue(self.call("learn", "sync")["valid"])
        self.match(batch, results("ad-0", "ad-1"), "out")
        self.edit("brand.json", lambda b: b["themes"].append("gift_vouchers"))
        with self.assertRaisesRegex(ValueError, "history-upgrades"):
            self.call("learn", "sync")

    def test_a_board_of_drafts_says_to_match_them_first(self):
        """The page only says that some spend is left out."""
        self.build(start_with="compare_ads")
        batch, daily = self.two_drafts(), self.tmp / "daily.csv"
        daily.write_text(results("ad-0", "ad-1"), encoding="utf8")
        reply = self.call("board", batch, daily, "--output", self.tmp / "board.html")
        self.assertIn("Run match", reply["next"])
        self.match(batch, results("ad-0", "ad-1"), "out")
        matched = self.tmp / "out/verified-batch.json"
        reply = self.call("board", matched, daily, "--output", self.tmp / "full.html")
        self.assertNotIn("next", reply)

    def test_matching_says_how_many_ads_have_labels(self):
        """Before anything is saved, so nobody leaves their labels behind."""
        self.build(start_with="compare_ads")
        batch, daily = self.two_drafts(), self.tmp / "delivery.csv"
        daily.write_text(results("ad-0", "ad-1"), encoding="utf8")
        last = ("--status", "recent", "--output", self.tmp / "first")
        plain = self.call("match", batch, daily, *last)
        self.assertRegex(plain["labels"], "^0 of 2 ads have labels. Without labels")
        done = self.call(
            "match", batch, daily, *last, "--confirm", plain["confirmation"]
        )
        self.assertEqual(done["labels"], plain["labels"])
        self.assertIn("0 of 2 ads have labels", self.page().text)
        # Labels can still come later. Match the labelled file into a new folder.
        self.label(batch, "ad-0", "ad-1")
        last = ("--status", "recent", "--output", self.tmp / "second")
        saved = self.tmp / "labelled.json"
        again = self.call("match", saved, daily, *last)
        self.assertEqual(again["labels"], "2 of 2 ads have labels.")
        self.call("match", saved, daily, *last, "--confirm", again["confirmation"])
        self.assertIn("2 of 2 ads have labels", self.page().text)

    def test_the_page_counts_labels_once_there_are_results(self):
        self.build(start_with="compare_ads")
        self.call("pages")
        self.assertNotIn("ads have labels", self.page().text)
        self.label(self.two_drafts(), "ad-0")
        saved, daily = self.tmp / "labelled.json", self.tmp / "delivery.csv"
        daily.write_text(results("ad-0", "ad-1"), encoding="utf8")
        match = ("match", saved, daily, "--status", "recent")
        match += ("--output", self.tmp / "out")
        code = self.call(*match)["confirmation"]
        self.call(*match, "--confirm", code)
        page = self.page()
        self.assertIn("1 of 2 ads have labels", page.text)
        self.assertIn("learning/index.html", [href for href, _ in page.links])
        self.assertTrue((self.work / "learning/index.html").is_file())
        # A new question pauses the history. The pages still build, without a count.
        self.edit("brand.json", lambda b: b["needs"].update(parking="Where do I park?"))
        self.call("pages")
        self.assertNotIn("ads have labels", self.page().text)

    def test_it_says_when_there_is_nothing_to_compare_yet(self):
        few = (
            "Only one audience and one theme. Add more before your first results. After "
            "that, it takes a new workspace."
        )
        colours = "Add your brand colours. Drafts are black and white until then."
        page = self.build()
        self.assertNotIn("Add more before your first results.", page.text)
        self.assertNotIn(colours, page.text)
        self.work = self.tmp / "small"
        page = self.build(
            audiences=["first_time_visitors"], themes=["studio_orientation"], palette=[]
        )
        self.assertIn(few, page.text)
        self.assertIn(colours, page.text)

    def test_pages_are_rebuilt_in_place_after_a_change(self):
        self.build(start_with="new_ad")
        before = {p.name: p.read_bytes() for p in self.work.glob("*.*")}
        self.edit(
            "brief.json",
            lambda b: b["copy"].update(headline="Your first class starts here."),
        )
        result = self.call("pages")
        self.assertEqual(result["rebuilt"], PAGES)
        self.assertFalse(result["network"])
        self.assertIn("Your first class starts here.", self.page("brief.html").text)
        for name, data in before.items():
            if name not in ("brief.json", *PAGES):
                self.assertEqual((self.work / name).read_bytes(), data)

    def test_a_workspace_from_before_gets_the_new_pages(self):
        self.build()
        for name in ("brief.html", "import.html"):
            (self.work / name).unlink()
        self.call("pages")
        self.assertTrue(all((self.work / name).is_file() for name in PAGES))

    def test_a_copy_of_a_page_brings_the_others_up_to_date(self):
        """Its links lead back to the workspace, so the pages there have to exist."""
        self.build()
        for name, words in (
            ("status", ("status", "--html")),
            ("form", ("campaign-form", "--output")),
        ):
            for page in ("brief.html", "import.html"):
                (self.work / page).unlink()
            self.edit("brief.json", lambda b: b["copy"].update(headline=f"See {name}."))
            self.call(*words, self.tmp / f"{name}.html")
            with self.subTest(name):
                self.assertTrue((self.work / "import.html").is_file())
                self.assertIn(f"See {name}.", self.page("brief.html").text)

    def heard(self, *words):
        """What a command says to the person, next to its reply."""
        with redirect_stderr(io.StringIO()) as said:
            self.call(*words)
        return said.getvalue()

    def test_a_page_somebody_else_made_or_changed_is_kept(self):
        """Only `pages` promises new pages. No command may cost anyone their own."""
        changed = b"<p>My note</p>"
        for name, words in (
            ("pages", ("pages",)),
            ("status", ("status", "--html", self.tmp / "status.html")),
            ("form", ("campaign-form", "--output", self.tmp / "form.html")),
            ("sync", ("learn", "sync")),
        ):
            self.work = self.tmp / f"studio with {name}"
            self.build()
            fresh = {page: (self.work / page).read_bytes() for page in PAGES}
            own = {
                "index.html": fresh["index.html"] + changed,
                "brief.html": b"<h1>My own brief</h1>",
                "import.html": "<p>Café</p>".encode("cp1252"),
            }
            for page, data in own.items():
                (self.work / page).write_bytes(data)
            kept = self.work / "earlier-pages"
            with self.subTest(name):
                said = self.heard(*words)
                self.assertEqual({p.name: p.read_bytes() for p in kept.iterdir()}, own)
                self.assertIn("Kilnleaf Studio", self.page("brief.html").text)
                self.assertNotIn(changed, (self.work / "index.html").read_bytes())
                self.assertEqual(len(said.splitlines()), len(own))
                for page in own:
                    path = (kept / page).resolve().as_posix()
                    self.assertIn(
                        f"{page} is new. Your earlier page is in {path}\n", said
                    )
                # The kit knows its own pages, so nothing is kept twice.
                self.assertEqual(self.heard("pages"), "")
                self.assertEqual(len(list(kept.iterdir())), len(own))
                (self.work / "brief.html").write_bytes(b"<h1>Another one</h1>")
                self.assertIn("brief-2.html", self.heard("pages"))
                self.assertEqual(
                    (kept / "brief-2.html").read_bytes(), b"<h1>Another one</h1>"
                )

    def test_the_kits_own_pages_leave_no_copies(self):
        """A headline can hold a line break, and Windows writes its own."""
        self.build()
        for headline in ("One\r\ntwo", "Three\rfour"):
            self.edit("brief.json", lambda b: b["copy"].update(headline=headline))
            self.call("pages")
            for name in PAGES:
                page = self.work / name
                page.write_bytes(page.read_bytes().replace(b"\n", b"\r\n"))
            self.call("pages")
        self.assertFalse((self.work / "earlier-pages").exists())

    def test_a_folder_name_cannot_become_code(self):
        self.build()
        settings = load_workspace(self.work)
        pages = workspace_pages(self.tmp / "<b>bold", *settings)
        for name in ("index.html", "campaign.html"):
            with self.subTest(name):
                self.assertIn("&lt;b&gt;bold", pages[name])
                self.assertNotIn("<b>bold", pages[name])
        page = render_workspace("studio", *settings, base='"><b>bold/')
        self.assertIn("&quot;&gt;&lt;b&gt;bold/brief.html", page)
        self.assertNotIn("<b>bold", page)

    def test_a_missing_history_file_does_not_stop_the_pages(self):
        """Learn sync says what is wrong. The start page has nothing to do with it."""
        self.build()
        binding = self.work / "learning/settings.json"
        binding.parent.mkdir(exist_ok=True)
        gone = json.dumps({"inventory": str(self.tmp / "gone.json")})
        for n, text in enumerate((gone, "{broken")):
            binding.write_text(text, encoding="utf8")
            with self.subTest(text):
                self.call("pages")
                self.call("status", "--html", self.tmp / f"start-{n}.html")
                self.call("campaign-form", "--output", self.tmp / f"form-{n}.html")
                self.assertIn("do step 3 again", self.page().text)
                with self.assertRaises(ValueError):
                    self.call("learn", "sync")

    def test_a_linked_page_is_refused_and_its_file_left_alone(self):
        self.build()
        page, notes = self.work / "brief.html", self.tmp / "notes.html"
        notes.write_text("<h1>My notes</h1>", encoding="utf8")
        page.unlink()
        try:
            page.symlink_to(notes)
        except OSError:
            self.skipTest("This computer doesn't allow symbolic links")
        with self.assertRaisesRegex(
            ValueError, "brief.html has to be an ordinary file"
        ):
            self.call("pages")
        self.assertTrue(page.is_symlink())
        self.assertEqual(notes.read_text(encoding="utf8"), "<h1>My notes</h1>")

    def test_the_example_pages_are_current(self):
        answers = read(ROOT / "examples/brand-session.json")
        onboard(self.work, answers)
        settings = load_workspace(self.work)
        pages = workspace_pages(ROOT / "private/my-brand", *settings)
        brand, tax, _, brief, _ = settings
        pages["campaign.html"] = campaign.campaign_form(brand, tax, brief, sample=True)
        for name, example in (
            ("index.html", "workspace.html"),
            ("brief.html", "brief.html"),
            ("campaign.html", "campaign.html"),
        ):
            self.assertEqual(
                (ROOT / "examples" / example).read_text(encoding="utf8"), pages[name]
            )


class DesignerBrief(Case):
    """Hand this page to a person who has never seen the kit."""

    def test_it_has_what_a_designer_needs(self):
        self.build(
            start_with="new_ad",
            audience_labels={"first_time_visitors": "People on their first visit"},
        )
        text = self.page("brief.html").text
        for words in (
            "Kilnleaf Studio",
            "Beginner pottery classes",
            "People on their first visit",
            "What happens when I arrive for my first class?",
            "Show the path from the entrance to the first workbench.",
            self.answers["hypothesis"],
            "Portrait, 1080 × 1350 pixels",
            "43 pixels from the left",
            "54 from the top",
            "Explore classes",
            "harbour.kilnleaf.example",
            "Name the tool in the shot.",
            "Here’s where your first class begins.",
            "master in a day",
            "Use a wide shot of the entrance before the close-up.",
            "#763F2D",
            "Show the correct entrance for this studio.",
            "Inquiries",
            "Get people to look closer",
            "Write the headline and the text above the ad.",
            "Confirm the correct logo.",
        ):
            self.assertIn(words, text)
        self.assertEqual(text.count("To write"), 2)

    def test_each_side_of_the_safe_area_has_its_own_distance(self):
        self.build(placement="vertical")
        self.assertIn(
            "It starts 65 pixels from the left, 307 from the top, 108 from the right"
            " and 442 from the bottom.",
            self.page("brief.html").text,
        )

    def test_it_keeps_private_notes_and_codes_out(self):
        self.build(start_with="new_ad", primary_metric="outbound_ctr_pct")
        raw = unescape((self.work / "brief.html").read_text(encoding="utf8"))
        for note in self.answers["references"]:
            self.assertNotIn(note["note"], raw)
        text = self.page("brief.html").text
        self.assertIn("Outbound click-through rate", text)
        self.assertNotIn("[Replace", text)
        self.assertNotRegex(text, r"[a-z]_[a-z]")

    def test_it_says_what_is_not_decided_yet(self):
        self.build(palette=[], audience=None, theme=None, message=None, visual_rules=[])
        text = self.page("brief.html").text
        self.assertIn("Audience Not chosen yet", text)
        self.assertIn("Message Not chosen yet", text)
        self.assertIn("No colours yet", text)
        self.assertIn("No approved claims yet", text)
        self.assertIn("Select the audience for this brief.", text)

    def test_a_new_ad_never_leads_to_a_form_for_ads_that_ran(self):
        """From setup to the brief: one link, and nothing on it asks for past ads."""
        start = self.build(start_with="new_ad").links[0][0]
        page = self.page(start)
        self.assertNotRegex(page.text, r"(?i)\b(ran|csv|past ads?)\b")
        self.assertNotIn("campaign.html", [href for href, _ in page.links])
        self.assertNotIn("<form", (self.work / start).read_text(encoding="utf8"))

    def test_only_approved_wording_is_promised(self):
        self.build(start_with="new_ad")
        promise = "Your first class includes all tools."
        self.edit(
            "brand.json",
            lambda b: b.update(
                claims={
                    "tools": dict(
                        text=promise,
                        evidence_ref="course-sheet",
                        expires="2099-12-31",
                        locations=["harbour"],
                    )
                }
            ),
        )
        self.edit("brief.json", lambda b: b["copy"].update(claim_refs=["tools"]))
        self.call("pages")
        self.assertNotIn(promise, self.page("brief.html").text)
        self.edit("brief.json", lambda b: b["checks"].update(claim_review="confirmed"))
        self.call("pages")
        self.assertIn(promise, self.page("brief.html").text)
        self.assertNotIn("No approved claims yet", self.page("brief.html").text)

    def test_text_from_the_answers_cannot_become_code(self):
        bad = "<img src=x onerror=alert(1)>"
        texts = ("brand_name", "product", "decision", "message", "hypothesis")
        lists = ("voice", "voice_examples", "visual_rules", "manual_checks")
        self.build(
            **{key: bad for key in texts},
            **{key: [bad] for key in lists},
            needs={"first_visit": bad, "choose_clay": bad + "?"},
            allowed_ctas=[bad],
            forbidden_terms=["<img src=y>"],
            audience_labels={"first_time_visitors": bad},
            theme_labels={"studio_orientation": bad},
            start_with="new_ad",
        )
        for name in ("index.html", "brief.html"):
            raw = (self.work / name).read_text(encoding="utf8")
            self.assertGreater(raw.count("&lt;img src=x"), 8)
            self.assertNotIn("<img", raw)
            self.assertNotRegex(raw, r"\sstyle=")

    def test_the_words_show_up_once_they_are_written(self):
        self.build(start_with="new_ad")
        self.edit("brief.json", lambda b: b["copy"].update(headline="Come on in."))
        self.call("pages")
        text = self.page("brief.html").text
        self.assertIn("Come on in.", text)
        self.assertEqual(text.count("To write"), 1)
