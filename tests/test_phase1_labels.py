"""Public commands and saved reports for one fictional trial. No network transport."""

import json
import os
from unittest.mock import patch

import new_case
import test_offers_now as old
from src.creative_signal import gemini

TERMS = "Try the wheel for free on Sunday."
META = dict(
    offers_now="yes",
    condition="on Sunday",
    full_sentence=TERMS,
    source_kind="text",
    amounts=[dict(role="restriction", evidence_id="p", quote="on Sunday")],
)


def response(body, change):
    """Build a provider reply from the requested axis names, without expected labels."""
    schema = json.loads(body)["generationConfig"]["responseJsonSchema"]["properties"]

    def blank_rows(group):
        names = group["items"]["properties"]["name"]["enum"]
        return [
            dict(name=k, value="unclear", confidence=None, evidence_ids=[])
            for k in names
        ]

    axes = blank_rows(schema["axes"])
    tags = blank_rows(schema["segments"]["items"]["properties"]["tags"])
    next(row for row in axes if row["name"] == "offer_type").update(
        value="trial", confidence=0.96, evidence_ids=["p"]
    )
    reply = dict(
        evidence=[
            dict(
                id="p",
                source="primary",
                part=None,
                box=None,
                start_ms=None,
                end_ms=None,
                note=f"“{TERMS}”",
            )
        ],
        axes=axes,
        segments=[dict(part=1, start_ms=None, end_ms=None, tags=tags)],
        offer_context=META | dict(not_terms=["Kiln Leaf", "Learn more"]),
        inspection=[dict(surface="picture", part=1, state="inspected")],
    )
    change(reply)
    content = {"parts": [{"text": json.dumps(reply)}]}
    usage = {"promptTokenCount": 25, "candidatesTokenCount": 15, "totalTokenCount": 40}
    return json.dumps(
        dict(
            candidates=[dict(finishReason="STOP", content=content)], usageMetadata=usage
        )
    ).encode()


class Wire(old.Loaded):
    posts = (TERMS,)

    def observe(self, change=lambda _: None):
        words = ("tag-batch", "--model", "gemini-test", "--revision", "ad-001")
        with (
            patch.object(gemini, "_post") as post,
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-only"}),
        ):
            post.side_effect = lambda _, body: response(body, change)
            preview = self.run_kit(*words)
            post.assert_not_called()
            result = self.run_kit(
                *words, "--allow-upload", "--confirm", preview["confirmation"]
            )
            post.assert_called_once()
            self.payload = json.loads(post.call_args.args[1])
        self.assertEqual(result["attempted"], 1)
        self.assertEqual(result["token_usage"]["status"], "complete")
        return result

    def test_positive_terms_survive_wire_storage_and_grouping(self):
        result = self.observe()
        self.assertEqual(result["completed"], ["ad-001"])
        wire = self.payload["generationConfig"]["responseJsonSchema"]["properties"]
        self.assertIn("offer_context", wire)
        path = self.workspace / "ads/records/ad-001.json"
        vision = json.loads(path.read_text("utf8"))["versions"][0]["vision"]
        self.assertNotIn("offer_context", vision)
        self.assertEqual({k: vision["axes"]["offer_type"][k] for k in META}, META)
        self.assertEqual(self.state("ad-001"), "sure")
        groups = self.run_kit("next-briefs")["groups"]["Offers"]
        self.assertEqual(
            [g["which"] for g in groups if g["id"] == "trial"], [["ad-001"]]
        )

    def test_malformed_context_cannot_bypass_validation(self):
        result = self.observe(lambda r: r["offer_context"].update(offers_now=True))
        self.assertEqual(result["completed"], [])
        self.assertEqual(result["status"], "stopped")

    def test_repeated_axis_does_not_overwrite_first_observation(self):
        result = self.observe(lambda r: r["axes"].append(r["axes"][0]))
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["completed"], [])


class Sources(old.Loaded):
    posts = (
        TERMS,
        "No free trial. Come and visit the studio.",
        "“Try a free trial if…”",
    )

    def test_only_the_ad_with_an_actual_matching_offer_receives_credit(self):
        for i, (sentence, quote) in enumerate(
            [
                (TERMS, "for free"),
                ("Come and visit the studio.", "free trial"),
                (self.posts[-1], "free trial"),
            ],
            1,
        ):
            key = f"ad-{i:03d}"
            self.save({key: old.offer(full_sentence=sentence)}, f"“{quote}”")
        groups = self.run_kit("next-briefs")["groups"]["Offers"]
        self.assertEqual(
            [g["which"] for g in groups if g["id"] == "trial"], [["ad-001"]]
        )
        self.assertEqual(self.state("ad-001"), "sure")
        self.assertEqual(self.state("ad-002"), "check")
        self.assertEqual(self.state("ad-003"), "check")


class Scope(old.Loaded):
    posts = ("Free trial. Returning students only.",)

    def test_same_offer_different_condition_cannot_reuse_a_previous_answer(self):
        def ticket(condition):
            tag = old.offer(
                offers_now="unclear", full_sentence="Free trial.", condition=condition
            )
            self.save({"ad-001": tag}, "“Free trial”")
            return self.ticket()

        first = ticket("Returning students only")
        self.assertEqual(first, ticket("Returning students only"))
        self.change_words("Free trial. New students only.")
        second = ticket("New students only")
        self.assertNotEqual(first, second)
        self.refused(first)
        self.agree(second)
        self.assertEqual(self.state("ad-001"), "sure")


class Draft(new_case.Case):
    def test_new_ad_exposes_all_eight_reporting_fields_and_offer_instructions(self):
        task = self.new(text=TERMS)
        expected = {
            "asset_type",
            "visual_format",
            "messaging_theme",
            "intended_audience",
            "seasonality",
            "offer_type",
            "headline_tactic",
            "hook_tactic",
        }
        self.assertFalse(expected.difference(task["choices"]["axes"]))
        (example,) = task["write"].values()
        self.assertLessEqual(META.keys(), example["axes"]["offer_type"].keys())
        self.assertIn("offers_now", task["then"])
