"""Recreate the fictional, independent observation panels and strategy demo."""

from pathlib import Path
import json
from copy import deepcopy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf8"))


def strategy_batch():
    batch = read("examples/board/batch.json")
    tax = read("config/strategy.json")
    examples = {
        "field": (
            "routine",
            "direct_statement",
            "situation",
            "observational",
            "post_text",
        ),
        "bike": ("routine", "association", "situation", "conversational", "post_text"),
        "pull": ("repair", "visible_answer", "problem", "instructional", "post_text"),
        "pack": (
            "routine",
            "worked_example",
            "situation",
            "conversational",
            "post_text",
        ),
        "detail": ("repair", "direct_statement", "approach", "instructional", "visual"),
        "studio": (
            "compare_options",
            "visual_contrast",
            "decision",
            "instructional",
            "post_text",
        ),
    }

    def tag(value, *evidence):
        return dict(
            value=value,
            evidence_ids=list(evidence),
            confidence=0.94 if evidence else None,
        )

    for row in batch["units"]:
        vision = row["vision"]
        vision.update(taxonomy_version=tax["version"], prompt_version="illustration-v1")
        task, mech, awareness, tone, channel = examples[row["revision_id"]]
        vision["axes"].update(
            use_case=tag(task, "promise"),
            mechanism=tag(mech, "card-1", "promise"),
            opening_channel=tag(
                channel, "card-1" if channel == "visual" else "headline"
            ),
            cta_commitment=tag("inspect", "button"),
            speaker_role=tag("unclear"),
            voice_style=tag(tone, "promise"),
            awareness_cue=tag(awareness, "headline", "promise"),
        )
        for s in vision["segments"]:
            s["tags"]["visual_device"] = tag("plain_scene", "card-" + str(s["part"]))
    return batch


def observations():
    def ad(
        key,
        product,
        family,
        fmt,
        hook,
        mech,
        angle,
        theme,
        need,
        proof,
        note,
        destination="product",
    ):
        return {
            "ad_alias": key,
            "state": "active",
            "product": product,
            "family": family,
            "destination": destination,
            "format": fmt,
            "basis": "creative",
            "note": note,
            "evidence_ref": "log-" + key,
            "tags": {
                "need": need,
                "messaging_theme": theme,
                "angle": angle,
                "mechanism": mech,
                "hook_tactic": hook,
                "proof_type": proof,
                "opening_channel": "visual",
            },
        }

    s = "static"
    v = "video"
    a = ad(
        "cabin",
        "workpack",
        "locker",
        s,
        "question",
        "direct_statement",
        "benefit",
        "daily_carry",
        "routine",
        "feature_detail",
        "A work bag sits beside a bicycle locker. The headline asks about the morning commute.",
    )
    b = ad(
        "pocket",
        "workpack",
        "locker",
        v,
        "demonstration",
        "observable_test",
        "proof",
        "daily_carry",
        "routine",
        "demonstration",
        "A commuter opens one side pocket while wearing the bag. The shot stays continuous.",
    )
    c = ad(
        "keys",
        "workpack",
        "locker",
        v,
        "problem",
        "observable_test",
        "proof",
        "daily_carry",
        "routine",
        "demonstration",
        "A hand searches for keys, then reaches a separate key pocket without removing the bag.",
    )
    d = ad(
        "lineup",
        "weekender",
        "sizes",
        "carousel",
        "comparison",
        "decision_guide",
        "comparison",
        "part_comparison",
        "comparison",
        "shown_comparison",
        "Three bags sit beside the same chair. Each card shows the dimensions of one size.",
        "collection",
    )
    e = ad(
        "snap",
        "daypack",
        "fix",
        s,
        "question",
        "direct_statement",
        "objection",
        "small_repairs",
        "repair",
        "feature_detail",
        "A loose clasp sits beside a bag with a question about replacement parts.",
    )
    f = ad(
        "strap",
        "daypack",
        "fix",
        v,
        "demonstration",
        "observable_test",
        "proof",
        "small_repairs",
        "repair",
        "demonstration",
        "A single take shows a broken strap removed and another strap attached.",
        "editorial",
    )
    g = ad(
        "walk",
        "daypack",
        "commute",
        s,
        "role_call",
        "association",
        "identity",
        "daily_carry",
        "routine",
        "none",
        "A bag rests by a train seat. The headline addresses rail commuters.",
    )
    h = ad(
        "bottle",
        "citybag",
        "fit",
        v,
        "challenge",
        "observable_test",
        "proof",
        "part_comparison",
        "comparison",
        "demonstration",
        "Two bottle sizes are placed one after another in the side pocket.",
    )
    i = ad(
        "desk",
        "citybag",
        "fit",
        s,
        "question",
        "direct_statement",
        "discovery",
        "daily_carry",
        "routine",
        "feature_detail",
        "An open bag sits beside a desk with a sleeve highlighted.",
    )
    j = deepcopy(e)
    j.update(
        state="inactive",
        note="The same clasp entry is now explicitly marked inactive by the source.",
        basis="library",
    )
    panels = {
        "moss-route": [[a, d], [a, b], [a, b, c, d]],
        "twill-works": [[e], [e, g], [j, f]],
        "port-cabin": [[i], [i], [h]],
    }
    captures = []
    for alias, periods in panels.items():
        for day, ads in zip(["2026-04-18", "2026-04-25", "2026-05-02"], periods):
            captures.append(
                dict(
                    competitor=alias,
                    observed_on=day,
                    country="US",
                    scope_key="bags-en",
                    source="fictional",
                    ads=ads,
                    complete=not (alias == "port-cabin" and day == "2026-05-02"),
                )
            )
    return dict(
        schema="creative-signal/watch-v1",
        workspace_id="demo",
        taxonomy="strategy-v1",
        captures=captures,
    )


if __name__ == "__main__":
    for file, data in [
        ("captures.json", observations()),
        ("portfolio.json", strategy_batch()),
    ]:
        (HERE / file).write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
        )
