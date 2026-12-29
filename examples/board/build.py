"""Rebuild the fictional campaign from six original generated example photos."""

import json, sys, csv, random
from pathlib import Path
from datetime import date, timedelta
from copy import deepcopy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.review import fingerprint, validate_inventory

# All copy, labels and measurements are fictional. No client data is used.
cases = [
    (
        "field",
        "The everyday carry.",
        "A clean silhouette for the commute. Look closer at the Field bag.",
        "discovery",
        "routine",
        "daily_carry",
        "feature",
        "direct_address",
        [0],
        4100,
        1.62,
        1.12,
    ),
    (
        "bike",
        "From bike lane to desk.",
        "For people who ride to work. What do you carry on your morning route?",
        "identity",
        "routine",
        "daily_carry",
        "invitation",
        "direct_address",
        [1],
        3880,
        1.95,
        0.70,
    ),
    (
        "pull",
        "What if the pull breaks?",
        "Replaceable zipper pulls. Look closely at the part you can change.",
        "objection",
        "repair",
        "small_repairs",
        "question",
        "problem",
        [2, 4],
        3580,
        2.10,
        1.15,
    ),
    (
        "pack",
        "What’s in your bag?",
        "A notebook, a bottle, headphones. See a weekday packing layout.",
        "how_it_works",
        "routine",
        "daily_carry",
        "question",
        "question",
        [3, 1],
        3330,
        1.78,
        1.06,
    ),
    (
        "detail",
        "Change the pull.",
        "A small detail worth a second look. Replaceable zipper pulls.",
        "proof",
        "repair",
        "part_comparison",
        "command",
        "demonstration",
        [4],
        3080,
        1.46,
        1.27,
    ),
    (
        "studio",
        "Choose your colour.",
        "Blue or green? Compare the bags side by side.",
        "comparison",
        "comparison",
        "part_comparison",
        "command",
        "question",
        [5, 0],
        2820,
        1.33,
        0.89,
    ),
]


def tag(val, *anchors):
    return dict(value=val, confidence=0.95, evidence_ids=[*anchors])


def blank(table):
    return {k: dict(value="unclear", evidence_ids=[], confidence=None) for k in table}


def build():
    brand = read(ROOT / "config/brand.example.json")
    tax = read(ROOT / "config/taxonomy.json")
    batch = read(ROOT / "examples/driftloom.json")
    base = batch["units"][0]
    batch["units"] = []
    batch["as_of"] = "2026-05-02T12:00:00Z"
    batch["inventory"]["captured_at"] = "2026-05-02T10:00:00Z"
    descriptions = [
        "Green bag with contrasting tabs on a lime plinth.",
        "A rider carrying an orange bag on a city street.",
        "Close view of the pull loop against blue fabric.",
        "A flat lay of the bag, notebook and bottle.",
        "A hand holds the pull next to a zipper.",
        "Blue bag resting on an orange chair.",
    ]
    rows = []
    rng = random.Random(1903)
    for i, (
        rev,
        headline,
        primary,
        angle,
        need,
        theme,
        ht,
        hook,
        images,
        vol,
        ctr,
        mult,
    ) in enumerate(cases):
        u = deepcopy(base)
        v = u["vision"]
        loc = "lakeside" if i % 2 else "northport"
        u.update(
            revision_id=rev,
            concept_id=rev,
            execution_id=rev + "-one",
            location_id=loc,
            format="static" if len(images) == 1 else "carousel",
            placement="portrait",
            parts=[],
            last_delivery="2026-04-26",
            vectors={"visual": None, "message": None, "joint": None},
        )
        u["intent"].update(
            need=need,
            hypothesis="Test whether this opening answers the customer question: "
            + brand["needs"][need],
        )
        u["copy"].update(
            headline=headline,
            primary=primary,
            host=brand["locations"][loc]["host"],
            cta="See the part" if need == "repair" else "Explore the bag",
            claim_refs=["pull"] if need == "repair" else [],
        )
        u["checks"]["mark"] = None
        v.update(
            observed_at="2026-03-25T12:00:00Z",
            segments=[],
            evidence=[],
            axes=blank(tax["axes"]),
        )

        def anchor(key, src, note, j=None):
            v["evidence"].append(
                dict(
                    id=key,
                    source=src,
                    note=note,
                    part=j,
                    box=None,
                    start_ms=None,
                    end_ms=None,
                )
            )

        anchor("headline", "headline", f"“{headline}”")
        anchor("promise", "primary", f"“{primary}”")
        anchor("button", "platform_cta", f"“{u['copy']['cta']}”")
        for j, f in enumerate(images, 1):
            raw = fingerprint(HERE / "art" / f"frame-{f}.webp")
            u["parts"].append(
                dict(
                    part=j,
                    asset_id=f"sample-{f}",
                    media="image",
                    duration_ms=None,
                    regions=[],
                    **raw,
                )
            )
            a = f"card-{j}"
            anchor(a, "pixels", descriptions[f], j)
            tags = blank(tax["frames"])
            for k, val in dict(
                subject=[
                    "product",
                    "person_using_product",
                    "product",
                    "product",
                    "hands",
                    "product",
                ][f],
                framing=["wide", "medium", "macro", "overhead", "close", "wide"][f],
                layout="full_bleed",
                role="opening" if j == 1 else "context",
                brand_mark="absent",
                visible_cta="absent",
            ).items():
                tags[k] = tag(val, a)
            v["segments"].append(dict(part=j, start_ms=None, end_ms=None, tags=tags))
        for k, val in dict(
            angle=angle,
            need=need,
            hook_tactic=hook,
            headline_tactic=ht,
            messaging_theme=theme,
            offer_type="none",
            seasonality="evergreen",
            asset_type="photo",
            call_to_action="learn",
            visual_format="still_scene" if len(images) == 1 else "step_sequence",
            story_structure="comparison" if i == 5 else "one_idea",
        ).items():
            v["axes"][k] = tag(
                val,
                "headline"
                if k == "headline_tactic"
                else "card-1"
                if k in ["visual_format", "asset_type"]
                else "button"
                if k == "call_to_action"
                else "promise",
            )
        # “No offer” is about the whole ad, so it cites every field and card.
        cards = [f"card-{j}" for j in range(1, len(images) + 1)]
        every = ("headline", "promise", "button", *cards)
        v["axes"]["offer_type"] = tag("none", *every)
        # The six pictures have no words on them. Somebody looked at each one in full.
        v["inspection"] = [
            dict(surface="picture", part=j, state="inspected")
            for j in range(1, len(images) + 1)
        ]
        batch["units"].append(u)
        for day in range(28):
            exposure = round(vol * (0.92 + rng.random() * 0.16))
            strength = (1 + (mult - 1) * day / 27) * (0.91 + 0.18 * rng.random())
            clicks = round(exposure * ctr / 100 * strength)
            inquiries = round(clicks * (0.09 + 0.06 * rng.random()))
            qualified = round(
                inquiries
                * ([0.42, 0.5, 0.58, 0.48, 0.58, 0.40][i] + 0.13 * rng.random())
            )
            rows.append(
                [
                    "demo",
                    "example",
                    "regional",
                    "use-" + rev,
                    (date(2026, 3, 30) + timedelta(days=day)).isoformat(),
                    rev,
                    "USD",
                    "consideration",
                    "closed-5d",
                    "2026-05-02",
                    f"{exposure * 0.012:.2f}",
                    exposure,
                    clicks,
                    inquiries,
                    qualified,
                ]
            )
    validate_inventory(brand, tax, batch)
    (HERE / "batch.json").write_text(
        json.dumps(batch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (HERE / "delivery.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            (ROOT / "examples/delivery.csv").read_text().splitlines()[0].split(",")
        )
        writer.writerows(rows)


# Two weeks in two campaigns. Spend, impressions, outbound clicks, inquiries, qualified.
# New people cost more to win than returning visitors, and each ad ran mostly in one
# campaign. The close-up costs less in both, yet the whole bag looks cheaper in total.
CAMPAIGNS = {
    ("discovery", "detail"): (3360, 361482, 3379, 320, 160),
    ("discovery", "field"): (840, 90874, 827, 78, 25),
    ("returning", "detail"): (840, 59316, 1058, 145, 100),
    ("returning", "field"): (3360, 235728, 4146, 560, 280),
}


def split(total, weights):
    """Share a whole number across days in proportion and keep the exact total."""
    scale = total / sum(weights)
    parts = [int(w * scale) for w in weights]
    behind = sorted(range(len(parts)), key=lambda i: parts[i] - weights[i] * scale)
    for i in behind[: total - sum(parts)]:
        parts[i] += 1
    return parts


def campaigns():
    rng = random.Random(1903)
    rows = []
    for (campaign, rev), totals in CAMPAIGNS.items():

        def vary(values, by):
            return [v * (1 - by + 2 * by * rng.random()) for v in values]

        spend, shown, clicks, inquiries, qualified = totals
        cents = split(spend * 100, vary([1] * 14, 0.08))
        seen = split(shown, vary(cents, 0.06))
        clicked = split(clicks, vary(seen, 0.12))
        asked = split(inquiries, vary(clicked, 0.2))
        good = split(qualified, vary(asked, 0.15))
        for day in range(14):
            rows.append(
                [
                    "demo",
                    "example",
                    "regional",
                    f"{campaign}-{rev}",
                    (date(2026, 4, 13) + timedelta(days=day)).isoformat(),
                    rev,
                    "USD",
                    "consideration",
                    "closed-5d",
                    "2026-05-02",
                    f"{cents[day] / 100:.2f}",
                    seen[day],
                    clicked[day],
                    asked[day],
                    good[day],
                    campaign,
                    "local",
                    "test-one",
                ]
            )
    header = (ROOT / "examples/delivery.csv").read_text().splitlines()[0].split(",")
    with (HERE / "groups.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow([*header, "campaign_id", "adset_id", "comparison_group"])
        writer.writerows(rows)


if __name__ == "__main__":
    build()
    campaigns()
