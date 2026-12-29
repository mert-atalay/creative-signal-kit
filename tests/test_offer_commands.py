"""Independent acceptance cases for offers, through the ordinary commands and the page.

A fictional pottery studio. The replies are made up, and no model or network is used.
"""

import json

import ads_folder as made
import codes
import new_case
import test_offers_now as before
from PIL import Image, ImageDraw
from test_offer_evidence import quoted

HEADLINE = "Which clay should I start with?"
POST = "Stoneware forgives a slow start. Porcelain shows every fingerprint."
HIDDEN = (
    "Stoneware forgives a slow start. The trimming tool goes home with you for nothing."
)
GIFT = "Free trimming tool this week"
EVERY = ("title", "body", "button", "look")


def none(*ids, confidence=0.95):
    return dict(value="none", confidence=confidence, evidence_ids=list(ids))


def gift(
    sentence, condition=None, *, ids=("body",), confidence=0.95, amounts=(), **more
):
    return dict(
        value="gift",
        confidence=confidence,
        evidence_ids=list(ids),
        offers_now="yes",
        amounts=list(amounts),
        condition=condition,
        full_sentence=sentence,
        source_kind="text",
        **more,
    )


class Studio(before.Loaded):
    """Loaded ads with these post texts, the headline above and a Learn more button."""

    posts = (POST, POST, POST)
    headline = HEADLINE

    def write_reply(self, tags, *, notes=None, posts=None, button="Learn more"):
        """The reply about some ads, with a full note for each surface."""
        posts = posts or {f"ad-{n:03d}": p for n, p in enumerate(self.posts, 1)}
        replies = {}
        for name, tag in tags.items():
            evidence = [
                dict(id="title", source="headline", note=quoted(HEADLINE)),
                dict(id="body", source="primary", note=quoted(posts[name])),
                dict(id="look", source="pixels", part=1, note="Flat shapes on green"),
            ]
            if button:
                evidence.append(
                    dict(id="button", source="platform_cta", note=quoted(button))
                )
            for entry in evidence:
                entry.update((notes or {}).get(entry["id"], {}))
            both = lambda value: dict(
                value=value, confidence=0.95, evidence_ids=["title", "look"]
            )
            axes = dict(
                need=both("choose_clay"),
                intended_audience=both("first_time_visitors"),
                messaging_theme=both("material_choices"),
                angle=both("comparison"),
                visual_format=both("still_scene"),
                offer_type=tag,
            )
            replies[name] = dict(evidence=evidence, axes=axes)
        return codes.add(self.workspace, self.home / "reply.json", replies)

    def give(self, tags, *, who="claude", **more):
        path = self.write_reply(tags, **more)
        words = ("--labels", path, "--assistant", who, "--replace")
        return self.run_kit("save-labels", *words)

    def row(self, name="ad-001"):
        ad = next(ad for ad in self.data()["ads"] if ad["ad"] == name)
        return next(row for row in ad["labels"] if row["key"] == "offer_type")

    def kept(self, name="ad-001"):
        path = self.workspace / f"ads/records/{name}.json"
        return json.loads(path.read_text("utf8"))["versions"][0]

    def groups(self):
        page = next(p for p in self.data()["pages"] if p["key"] == "offer_type")
        return {group["value"]: group for group in page["groups"]}

    def named(self):
        """The groups that a saved list for the next briefs has for offers."""
        found = self.run_kit("next-briefs")["groups"].get("Offers", [])
        return {group["id"]: group for group in found}


class Groups(Studio):
    """Spend belongs to an offer, or to “No offer”, only if that was checked."""

    def test_a_partial_none_gets_no_group(self):
        done = self.give(
            {"ad-001": none("look"), "ad-002": none("body"), "ad-003": none(*EVERY)}
        )
        groups = self.groups()
        self.assertEqual(groups["none"]["ads"], ["ad-003"])
        rest = [
            name
            for value, group in groups.items()
            if value.startswith("@")
            for name in group["ads"]
        ]
        self.assertEqual(sorted(rest), ["ad-001", "ad-002"])
        # The page adds up its spend in the browser. This list has it per group.
        listed = self.named()
        self.assertEqual((listed["none"]["ads"], listed["none"]["spend"]), (1, "21.00"))
        self.assertEqual({*listed}, {"none", None})
        # Nobody is asked to guess, in the reply or on the page.
        self.assertEqual([r for r in done["ask"] if r["label"] == "Offers"], [])
        page = [r for r in self.data()["check"] if r["key"] == "offer_type"]
        self.assertEqual(page, [])
        with self.assertRaises(ValueError):
            self.run_kit("save-labels", "--agree", "offer_type=none")

    def test_the_page_says_unknown_and_keeps_the_answer(self):
        self.give({"ad-001": none("look"), "ad-003": none(*EVERY)})
        row = self.row()
        self.assertNotEqual(row["state"], "sure")
        self.assertEqual(
            (row["offer_status"], row["evidence_state"]), ("unknown", "unknown")
        )
        self.assertTrue(row["needs_evidence"])
        saved = self.kept()["vision"]["axes"]["offer_type"]
        self.assertEqual(saved, none("look"))
        other = self.row("ad-003")
        self.assertEqual(
            (other["state"], other["offer_status"]), ("sure", "not_offered")
        )
        # The other tags of the same reply still count.
        page = next(p for p in self.data()["pages"] if p["key"] == "need")
        (clay,) = (g for g in page["groups"] if g["value"] == "choose_clay")
        self.assertIn("ad-001", clay["ads"])

    def test_labels_of_an_earlier_version_are_read_again(self):
        """Nothing is imported again. The page alone is built from the saved file."""
        for version in ("assistant-v4", "assistant-v5"):
            with self.subTest(version):
                self.give({"ad-001": none("look"), "ad-002": none(*EVERY)})
                for name in ("ad-001", "ad-002"):
                    path = self.workspace / f"ads/records/{name}.json"
                    record = json.loads(path.read_text("utf8"))
                    record["versions"][0]["vision"]["prompt_version"] = version
                    path.write_text(json.dumps(record), encoding="utf8")
                self.run_kit("minimum-spend", "10")
                self.assertEqual(self.groups()["none"]["ads"], ["ad-002"])
                kept = self.kept()["vision"]
                self.assertEqual(kept["prompt_version"], version)
                self.assertEqual(kept["axes"]["offer_type"], none("look"))

    def test_a_hosted_agent_has_the_same_rule(self):
        self.run_kit("save-labels", "--with", "hosted")
        self.give(
            {"ad-001": none("title", "look"), "ad-002": none(*EVERY)}, who="my-agent"
        )
        self.assertEqual(self.row()["offer_status"], "unknown")
        self.assertEqual(self.row("ad-002")["offer_status"], "not_offered")
        self.assertEqual(self.groups()["none"]["ads"], ["ad-002"])


class NoButton(Studio):
    posts = (POST, POST)

    def write(self, *posts):
        rows = [
            made.ad(n, Headline=HEADLINE, Button="none", **{"Post text": text})
            for n, text in enumerate(posts, 1)
        ]
        made.write(self.ads, rows, made.days(1, 2) + made.days(2, 2))

    def test_an_ad_without_a_button_needs_none(self):
        self.give(
            {"ad-001": none("title", "body", "look"), "ad-002": none("title", "look")},
            button=None,
        )
        self.assertEqual(self.row()["offer_status"], "not_offered")
        self.assertEqual(self.row("ad-002")["offer_status"], "unknown")


class Cards(Studio):
    posts = (POST, POST)
    files = "ad-{0}-front.png|ad-{0}-back.png"

    def test_a_card_that_nobody_named(self):
        path = self.write_reply(dict.fromkeys(("ad-001", "ad-002"), none(*EVERY)))
        replies = json.loads(path.read_text("utf8"))
        for reply in replies.values():
            reply["evidence"].append(
                dict(id="back", source="pixels", part=2, note="More shapes")
            )
        replies["ad-002"]["axes"]["offer_type"] = none(*EVERY, "back")
        path.write_text(json.dumps(replies), encoding="utf8")
        self.run_kit("save-labels", "--labels", path, "--assistant", "claude")
        self.assertEqual(self.row()["offer_status"], "unknown")
        self.assertRegex(self.row()["why"], "(?i)2|second")
        self.assertEqual(self.row("ad-002")["offer_status"], "not_offered")


class LastLine(Studio):
    posts = (
        f"Pick a clay.\n{GIFT}",
        f"Pick a clay.\n{GIFT}.",
        "Pick a clay.\nFree trimming tool if your order is at least",
        HIDDEN,
    )

    def tags(self, **first):
        return {
            "ad-001": gift(GIFT, **first),
            "ad-002": gift(f"{GIFT}."),
            "ad-003": gift("Free trimming tool if your order is at least"),
            "ad-004": none("title", "button", "look"),
        }

    def notes_in(self, tags):
        """The saved reply quotes the offer sentence itself, not the whole post."""
        path = self.write_reply(tags)
        replies = json.loads(path.read_text("utf8"))
        for reply in replies.values():
            said = reply["axes"]["offer_type"].get("full_sentence")
            if said:
                reply["evidence"][1]["note"] = quoted(said)
        path.write_text(json.dumps(replies), encoding="utf8")
        words = ("--labels", path, "--assistant", "claude", "--replace")
        return self.run_kit("save-labels", *words)

    def test_an_unverified_offer_gets_no_spend(self):
        self.notes_in(self.tags())
        groups = self.groups()
        self.assertEqual(groups["gift"]["ads"], ["ad-002"])
        self.assertNotIn("none", groups)
        listed = self.named()
        self.assertEqual((listed["gift"]["ads"], listed["gift"]["spend"]), (1, "21.00"))
        self.assertEqual({*listed}, {"gift", None})
        for name, status in (
            ("ad-001", "unverified"),
            ("ad-002", "available"),
            ("ad-003", "unverified"),
            ("ad-004", "unknown"),
        ):
            with self.subTest(name):
                self.assertEqual(self.row(name)["offer_status"], status)

    def test_the_list_names_what_to_read_again(self):
        self.notes_in(self.tags())
        done = self.run_kit("save-labels")
        self.assertEqual(done["to_label"], [])
        self.assertIn("offers_to_reread", done)
        rows = {row["ad"]: row["why"] for row in done["offers_to_reread"]}
        self.assertEqual({*rows}, {"ad-001", "ad-003", "ad-004"})
        self.assertTrue(all(rows.values()))
        self.assertRegex(rows["ad-004"], "(?i)post|text")
        self.assertIn("--replace", json.dumps(done, ensure_ascii=False))
        # They aren't questions for a person.
        asked = [
            name for r in done["ask"] if r["label"] == "Offers" for name in r["ads"]
        ]
        self.assertEqual(asked, [])

    def test_reading_it_again_clears_the_list(self):
        self.notes_in(self.tags())
        tags = self.tags(ending="complete")
        tags["ad-004"] = none(*EVERY)
        self.notes_in(tags)
        self.assertEqual(self.groups()["gift"]["ads"], ["ad-001", "ad-002"])
        done = self.run_kit("save-labels")
        names = [row["ad"] for row in done.get("offers_to_reread", [])]
        self.assertEqual(names, ["ad-003"])

    def test_a_question_for_a_person_is_not_on_that_list(self):
        """Control: only offers with a gap are listed, not every unsure one."""
        self.notes_in(
            {
                "ad-001": gift(GIFT, ending="complete"),
                "ad-002": gift(f"{GIFT}.", confidence=0.5),
                "ad-003": gift(
                    "Free trimming tool if your order is at least", ending="cut_off"
                ),
                "ad-004": none(*EVERY),
            }
        )
        done = self.run_kit("save-labels")
        self.assertIn("offers_to_reread", done)
        names = [row["ad"] for row in done["offers_to_reread"]]
        self.assertEqual(names, ["ad-003"])
        (question,) = (row for row in done["ask"] if row["label"] == "Offers")
        self.assertEqual(question["ads"], ["ad-002"])

    def test_the_list_for_the_assistant_explains_the_new_field(self):
        done = self.run_kit("save-labels", "--with", "assistant")
        (example,) = done["write"].values()
        self.assertIn("ending", example["axes"]["offer_type"])
        self.assertIn("cut_off", json.dumps(done))


class Yes(Studio):
    """What a person said about exact words, through the ordinary commands."""

    SENTENCE = f"{GIFT}."
    posts = (f"{GIFT}. Pick a clay. Small groups only.",)

    def unsure(self, sentence=SENTENCE, condition=None, **more):
        tag = gift(sentence, condition, confidence=0.55, **more)
        return self.give({"ad-001": tag}, notes=dict(body=dict(note=quoted(sentence))))

    def agreed(self):
        (row,) = (r for r in self.unsure()["ask"] if r["label"] == "Offers")
        self.run_kit("save-labels", "--agree", row["answer"])
        self.assertEqual(self.row()["offer_status"], "available")
        return row["answer"]

    def test_it_stays_when_only_the_ending_is_added(self):
        self.agreed()
        self.unsure()
        self.assertEqual(self.row()["offer_status"], "available")
        self.unsure(ending="complete")
        self.assertEqual(self.row()["offer_status"], "available")

    def test_it_ends_with_another_condition(self):
        old = self.agreed()
        self.unsure(condition="Small groups only")
        self.assertNotEqual(self.row()["offer_status"], "available")
        with self.assertRaises(ValueError):
            self.run_kit("save-labels", "--agree", old)

    def test_it_ends_when_the_words_of_the_ad_change(self):
        old = self.agreed()
        words = "Free trimming tool in May"
        self.change_words(f"{words}. Pick a clay.")
        path = self.write_reply(
            {"ad-001": gift(f"{words}.", confidence=0.55)},
            notes=dict(body=dict(note=quoted(words))),
        )
        self.run_kit(
            "save-labels", "--labels", path, "--assistant", "claude", "--replace"
        )
        self.assertNotEqual(self.row()["offer_status"], "available")
        with self.assertRaises(ValueError):
            self.run_kit("save-labels", "--agree", old)


class Comparing(Studio):
    """A new ad next to a loaded one. Two gaps never add up to “no offer”."""

    posts = (POST,)
    NEITHER = "Neither ad shows a special offer."

    def draft(self, tag, text=POST):
        picture = new_case.scene(self.home / "new.png", "rings")
        words = ("--headline", HEADLINE, "--text", text, "--permission", "yes")
        task = self.run_kit("check-ad", picture, *words)
        name = task["ad"]
        path = self.write_reply({name: tag}, posts={name: text}, button=None)
        done = self.run_kit("check-ad", name, "--labels", path, "--assistant", "claude")
        (pair,) = (p for p in done["comparisons"] if p["ad"] == "ad-001")
        (row,) = (r for r in pair["rows"] if r["about"] == "Offer")
        fresh = next(f for f in self.data()["fresh"] if f["id"] == name)
        (shown,) = (p for p in fresh["comparisons"] if p["ad"] == "ad-001")
        (same,) = (r for r in shown["rows"] if r["about"] == "Offer")
        self.assertEqual((same["state"], same["says"]), (row["state"], row["says"]))
        self.assertEqual(
            self.NEITHER in json.dumps(done, ensure_ascii=False),
            self.NEITHER == row["says"],
        )
        return row

    def forget(self):
        """The next new ad is only compared with the loaded one, not with this one."""
        drafts = [row["id"] for row in self.data()["fresh"]]
        if drafts:
            self.run_kit("check-ad", "--remove", *drafts)
        self.assertEqual(self.data()["fresh"], [])

    def test_only_two_checked_answers_say_that_neither_has_one(self):
        full, part = none("title", "body", "look"), none("look")
        for name, loaded, new, known in (
            ("both checked", none(*EVERY), full, True),
            ("the loaded ad wasn't", none("look"), full, False),
            ("the new ad wasn't", none(*EVERY), part, False),
            ("neither was", none("look"), part, False),
        ):
            with self.subTest(name):
                self.forget()
                self.give({"ad-001": loaded})
                row = self.draft(new)
                if known:
                    self.assertEqual(
                        (row["state"], row["says"]), ("same", self.NEITHER)
                    )
                else:
                    self.assertEqual(row["state"], "unknown")
                    self.assertNotEqual(row["says"], self.NEITHER)

    def test_an_offer_that_is_cut_off_is_not_a_change_of_offer(self):
        self.give({"ad-001": none(*EVERY)})
        for ending, state in (("", "unknown"), (".", "new")):
            with self.subTest(ending=ending):
                self.forget()
                said = f"{GIFT}{ending}"
                row = self.draft(gift(said), text=f"Pick a clay.\n{said}")
                self.assertEqual(row["state"], state, row)


def sign(path, words):
    """A picture with words in it. The kit doesn't read them, only a person would."""
    picture = Image.new("RGB", (400, 400), "#183E38")
    ImageDraw.Draw(picture).text((40, 180), words, fill="white")
    path.parent.mkdir(parents=True, exist_ok=True)
    picture.save(path)


class OnThePicture(Studio):
    """The default route with an offer that only the picture shows."""

    posts = (POST,) * 4
    LIMIT = "Only with two bags of clay"

    def write(self, *posts):
        super().write(*posts)
        for n in range(1, len(posts) + 1):
            sign(self.ads / f"media/ad-{n}.png", f"Free sponge {n}")

    def test_only_supported_words_get_spend(self):
        claim = "Free sponge."
        place = dict(id="sign", part=1, box=[0.1, 0.4, 0.7, 0.6])
        notes = {
            "ad-001": dict(place, source="ocr", note=quoted(f"{claim} {self.LIMIT}.")),
            "ad-002": dict(place, source="ocr", note=quoted(claim)),
            "ad-003": dict(place, source="pixels", note="A yellow sponge"),
            "ad-004": dict(place, source="ocr", note=quoted(f"No {claim.lower()}")),
        }
        tag = gift(claim, self.LIMIT, ids=("sign",)) | dict(source_kind="image")
        tags = dict.fromkeys(notes, tag)
        tags["ad-004"] = tag | dict(condition=None)
        path = self.write_reply(tags)
        replies = json.loads(path.read_text("utf8"))
        for name, note in notes.items():
            replies[name]["evidence"].append(note)
        path.write_text(json.dumps(replies), encoding="utf8")
        self.run_kit("save-labels", "--labels", path, "--assistant", "claude")
        self.assertEqual(self.groups().get("gift", {}).get("ads"), ["ad-001"])
        self.assertEqual(self.row()["offer_status"], "available")
        for name in ("ad-002", "ad-003", "ad-004"):
            with self.subTest(name):
                self.assertNotEqual(self.row(name)["offer_status"], "available")
        done = self.run_kit("save-labels")
        self.assertIn("offers_to_reread", done)
        names = [row["ad"] for row in done["offers_to_reread"]]
        self.assertEqual(names, ["ad-002", "ad-003", "ad-004"])
