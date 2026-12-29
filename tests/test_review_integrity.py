"""Portable reviews on fictional, local sources."""

import io
import json
import shutil
import unicodedata
import unittest
from contextlib import redirect_stderr
from copy import deepcopy
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from pathlib import Path

import ads_folder as made
from test_ad_store import Case
from src.creative_signal import message_review as mr
from src.creative_signal.ad_import import load, refresh


def sample():
    return dict(
        text="İstanbul. Café near the lake.",
        headline="Rent a kayak",
        button="Rent a kayak",
        format="image",
        permission="documented",
        complete=True,
        media=["a" * 64],
    )


def answer():
    return dict(
        reviewed="full",
        programs=[],
        audience=["local_search", "text", "Café near the lake."],
        theme=["location", "text", "İstanbul."],
        invitation=["program", "headline", "Rent a kayak"],
        timing=["not_seen", "", ""],
        incentive=["not_seen", "", ""],
    )


def read_votes(ad, votes=None, cfg=None):
    plan = mr.prepare({"paddle": ad}, cfg)
    return mr.compare(
        plan,
        [
            dict(reader=f"r{i}", binding=plan["binding"], answers={"paddle": v})
            for i, v in enumerate(votes or [answer(), answer()])
        ],
    )["paddle"]


class SignalIntegrity(unittest.TestCase):
    def test_specific_title_can_match_a_button(self):
        card = read_votes(sample())
        self.assertEqual(card["fields"]["invitation"]["status"], "agreement")
        self.assertEqual(
            card["fields"]["invitation"]["evidence"][0]["source"], "headline"
        )

    def test_generic_cta_is_never_a_service_or_funding(self):
        for cue in (
            "Learn more",
            "Daha fazla bilgi",
            "Más información",
            "Más informacio\u0301n",
        ):
            ad = dict(sample(), button="", headline=cue)
            vote = dict(
                answer(),
                invitation=["applications", "headline", cue],
                incentive=["funding", "headline", cue],
            )
            result = read_votes(ad, [vote, vote])
            for key in ("invitation", "incentive"):
                self.assertEqual(result["fields"][key]["status"], "review")

    def test_only_information_buttons_can_be_inquiry(self):
        profile = dict(
            mr.DEFAULT, actions={"inquiry": ["En savoir plus"], "other": ["Achetez"]}
        )
        for cue, ok in [
            ("Apply Now", False),
            ("Learn More", True),
            ("Rent a kayak", False),
            ("En savoir plus", True),
            ("Achetez", False),
        ]:
            vote = dict(answer(), invitation=["inquiry", "button", cue])
            row = read_votes(dict(sample(), button=cue), [vote, vote], profile)
            self.assertEqual(
                row["fields"]["invitation"]["status"], "agreement" if ok else "review"
            )
        with self.assertRaises(ValueError):
            mr.vocabulary(dict(mr.DEFAULT, actions={"inquiry": ["Apply Now"]}))

    def test_normalized_match_cites_original_bytes_and_offset(self):
        for source, quote in (("NFC", "NFD"), ("NFD", "NFC")):
            ad = dict(sample(), text=unicodedata.normalize(source, sample()["text"]))
            excerpt = unicodedata.normalize(quote, "Café near the lake.")
            vote = dict(answer(), audience=["local_search", "text", excerpt])
            cite = read_votes(ad, [vote])["fields"]["audience"]["evidence"][0]
            self.assertEqual(cite["offset"], ad["text"].index("Caf"))
            self.assertEqual(cite["quote"], ad["text"][cite["offset"] :])
        # Canonically equivalent duplicates are ambiguous.
        ad = dict(sample(), text="İstanbul. I\u0307stanbul.")
        self.assertEqual(read_votes(ad)["fields"]["theme"]["status"], "review")

    def test_absence_needs_complete_parts_and_sound_for_each_reader(self):
        video = dict(sample(), format="video")
        verified = dict(answer(), inspection={"parts": [1], "audio": [1]})
        for item in (
            answer(),
            dict(answer(), inspection={"parts": [1], "audio": []}),
            dict(verified, reviewed="partial"),
        ):
            row = read_votes(video, [verified, item])
            self.assertFalse(row["complete"])
            self.assertTrue(row["coverage_gaps"])
            self.assertEqual(row["fields"]["timing"]["status"], "unknown")
            self.assertEqual(row["fields"]["invitation"]["status"], "agreement")
        self.assertEqual(
            read_votes(video, [verified, verified])["fields"]["timing"]["status"],
            "not_seen",
        )
        carousel = dict(sample(), format="carousel", media=["a" * 64, "b" * 64])
        missing = dict(answer(), inspection={"parts": [1], "audio": []})
        self.assertFalse(read_votes(carousel, [missing, missing])["complete"])
        item = dict(answer(), inspection={"parts": [1, 2], "audio": []})
        self.assertTrue(read_votes(carousel, [item, item])["complete"])
        self.assertFalse(
            read_votes(dict(carousel, video_parts=[2]), [item, item])["complete"]
        )
        self.assertFalse(read_votes(dict(sample(), complete=False))["complete"])

    def test_nonexistent_and_unchecked_parts(self):
        ad = dict(sample(), format="carousel", media=["a" * 64, "b" * 64])
        for source in ("visual:2", "speech:1", "art:3"):
            vote = dict(
                answer(),
                theme=["access", source, "Harbour"],
                inspection={"parts": [1], "audio": []},
            )
            self.assertEqual(
                read_votes(ad, [vote])["fields"]["theme"]["status"], "review"
            )

    def test_cited_products_and_disagreement(self):
        cfg = dict(mr.DEFAULT, programs={"paddle": "Paddle", "park": "Park"})
        vote = dict(answer(), programs=[["paddle", "headline", "Rent a kayak"]])
        first = read_votes(sample(), [vote], cfg)
        self.assertEqual(first["products_status"], "single")
        self.assertEqual(first["product_evidence"][0]["quote"], "Rent a kayak")
        second = dict(answer(), programs=["park"])
        split = read_votes(sample(), [vote, second], cfg)
        self.assertEqual(split["products_status"], "review")
        self.assertTrue(split["product_disagreement"])
        self.assertEqual(split["products"], [])
        bad = dict(answer(), programs=[["paddle", "headline", "Missing product"]])
        held = read_votes(sample(), [bad, vote], cfg)
        self.assertEqual(held["products"], [])
        self.assertEqual(held["products_status"], "review")
        self.assertEqual(held["fields"]["audience"]["status"], "agreement")

    def test_linked_directory_is_accepted_but_not_a_linked_file(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            base = root / "actual"
            base.mkdir()
            (base / "data.json").write_text("{}")
            try:
                (root / "alias").symlink_to(base, target_is_directory=True)
                (base / "link.json").symlink_to(base / "data.json")
            except OSError:
                self.skipTest("Cannot create symbolic links.")
            self.assertEqual(mr._read(root / "alias" / "data.json"), {})
            with self.assertRaises(ValueError):
                mr._read(root / "alias" / "link.json")


class SavedSignals(Case):
    def setUp(self):
        super().setUp()
        made.write(self.ads, [made.ad(1), made.ad(2)], made.days(1) + made.days(2))
        self.run_import()
        self.config = dict(mr.DEFAULT, programs={"paddle": "Paddle"})
        self.plan = mr.workspace_plan(self.workspace, self.config)

        def vote():
            return dict(
                answer(),
                audience=["unclear", "", ""],
                theme=["unclear", "", ""],
                invitation=["inquiry", "button", "Learn more"],
            )

        self.readers = [
            dict(
                reader=alias,
                binding=self.plan["binding"],
                answers={k: vote() for k in self.plan["ads"]},
            )
            for alias in ["a", "b"]
        ]
        mr.save(self.workspace, self.plan, self.readers)

    def test_saved_profile_and_review_survive_move(self):
        dest = self.home / "moved"
        shutil.copytree(self.workspace, dest)
        brand, tax, ads, *_ = load(dest)
        ready, notice = mr.saved_with_notice(type(self.store)(dest), brand, tax, ads)
        self.assertFalse(notice)
        self.assertEqual(set(ready), set(self.plan["ads"]))
        preview = mr.execute(
            SimpleNamespace(workspace=dest, review=None, profile=None, save=False)
        )
        self.assertEqual(preview["plan"]["binding"], self.plan["binding"])
        self.assertEqual(preview["plan"]["vocabulary"], self.config)

    def test_invalidation_has_a_reason_in_the_page_and_terminal(self):
        brand, tax, ads, *_ = load(self.workspace)
        broken = deepcopy(ads)
        broken[0]["versions"][-1]["text"] = "A new pitch"
        found, notice = mr.saved_with_notice(self.store, brand, tax, broken)
        self.assertEqual(len(found), 1)
        self.assertTrue(notice)
        self.assertNotIn("A new pitch", notice)
        f = self.store.root / "message-review.json"
        original = f.read_bytes()
        for issue in ("voice", "seal", "malformed"):
            with self.subTest(issue=issue):
                if issue == "voice":
                    path = self.workspace / "brand.json"
                    prev = path.read_text()
                    changed = json.loads(prev)
                    changed["voice"] = ["Choose one clear action."]
                    path.write_text(json.dumps(changed))
                if issue == "seal":
                    f.write_text(
                        json.dumps(dict(json.loads(original), seal="tampered"))
                    )
                if issue == "malformed":
                    f.write_text("broken")
                log = io.StringIO()
                with redirect_stderr(log):
                    refresh(self.workspace)
                html = (self.store.root / "index.html").read_text()
                self.assertIn('"message_review_notice"', html)
                self.assertNotIn('"message_reviews"', html)
                self.assertTrue(log.getvalue())
                if issue == "voice":
                    path.write_text(prev)
                f.write_bytes(original)

    def test_versioned_restore_requires_the_saved_pins(self):
        brand, tax, ads, *_ = load(self.workspace)
        path = self.store.root / "message-review.json"
        obj = json.loads(path.read_bytes())
        del obj["pins"], obj["seal"]
        path.write_text(json.dumps(obj))
        rows, notice = mr.saved_with_notice(self.store, brand, tax, ads)
        self.assertEqual(rows, {})
        self.assertIn("integrity", notice)

    def test_earlier_pins_work_only_in_original_location(self):
        brand, tax, ads, *_ = load(self.workspace)
        choices = deepcopy(mr.FIXED)
        for field in ("booking", "rental"):
            choices["invitation"].pop(field)
        pins = {
            name: mr.digest(
                [
                    "message-review-1",
                    mr.digest([brand, tax, str(self.store.root)]),
                    choices,
                    self.config,
                    mr.RULES,
                    name,
                    ad,
                ]
            )
            for name, ad in self.plan["ads"].items()
        }
        path = self.store.root / "message-review.json"
        obj = dict(
            vocabulary=self.config,
            readers=self.readers,
            pins=pins,
            seal=mr.digest([pins, self.readers]),
        )
        path.write_text(json.dumps(obj))
        rows, notice = mr.saved_with_notice(self.store, brand, tax, ads)
        self.assertEqual(set(rows), set(self.plan["ads"]))
        self.assertIn("original folder", notice)
        dest = self.home / "copy"
        shutil.copytree(self.workspace, dest)
        rows, notice = mr.saved_with_notice(type(self.store)(dest), brand, tax, ads)
        self.assertEqual(rows, {})
        self.assertIn("original folder", notice)
