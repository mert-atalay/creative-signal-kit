"""Recreate a teaching fixture with invented vectors, fingerprints and labels."""

import json
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIEWS = ("visual", "message", "joint")
BASES = ("5500550055005500", "aa00aa00aa00aa00", "a5a5a5a5a5a5a5a5")
COPY = (
    (
        "Pack for your commute",
        "Carry it to work",
        "Count the pockets",
        "Replace the pull",
        "Choose a colour",
        "Three colours",
    ),
    (
        "See the zipper tab",
        "A replaceable tab",
        "Compare the straps",
        "Get packing",
        "Choose a size",
        "See the sizes",
    ),
)
# For each source family the second ad changes the visual, copy, both or neither.
VARIANTS = (
    (
        ((4, 3), (4, 3), (4, 3), 2),
        ((12, 5), (3, 4), (3, 4), 6),
        ((3, 4), (12, 5), (12, 5), 10),
    ),
    (
        ((12, 5), (12, 5), (12, 5), 5),
        ((2, 3), (3, 4), (3, 4), 3),
        ((4, 3), (4, 3), (4, 3), 8),
    ),
)


def fixture():
    batch = dict(
        schema_version="1.0",
        workspace_id="demo",
        brand_version="driftloom-1",
        as_of="2026-04-03T11:00:00Z",
        inventory=dict(captured_at=None, complete=False, scope_verified=False),
        overlaps=[],
        units=[],
    )
    labels = dict(
        workspace_id="demo",
        rubric_version="illustration-v1",
        synthetic=True,
        criteria=dict(
            min_pairs_per_class=2,
            min_families_per_class=2,
            min_class_coverage=0.95,
            min_precision=0.9,
            min_recall=0.9,
            max_false_positive_rate=0.05,
            false_alarm_cost=1,
            miss_cost=2,
        ),
        grid={
            **{view: [0.55, 0.75, 0.9] for view in VIEWS},
            "hash_distance": [3, 6, 10],
        },
        families={},
        pairs=[],
    )
    for index, split in enumerate(("development", "test")):
        keys = [split + "-" + letter for letter in "abcdef"]
        for i, key in enumerate(keys):
            slot, variant = divmod(i, 2)
            recipe = VARIANTS[index][slot]
            family = keys[slot * 2]
            labels["families"][key] = family
            vectors = {}
            for j, view in enumerate(VIEWS):
                values = [0, 0, 0, 0]
                values[slot], values[3] = recipe[j] if variant else (1, 0)
                vectors[view] = dict(space="toy-" + view, values=values)
            # An intentionally missing joint result demonstrates abstention.
            if key == "test-b":
                vectors["joint"] = None
            bits = int(BASES[slot], 16) ^ ((1 << recipe[3]) - 1 if variant else 0)
            if index:
                bits ^= 0x3333333333333333
            batch["units"].append(
                dict(
                    revision_id=key,
                    concept_id=family,
                    execution_id=key,
                    location_id="northport",
                    parent_revision_id=family if variant else None,
                    experiment="none",
                    status="draft",
                    last_delivery=None,
                    format="static",
                    placement="portrait",
                    completeness="full",
                    intent=dict(
                        need="comparison",
                        objective="consideration",
                        hypothesis="Synthetic exercise only.",
                    ),
                    copy=dict(
                        headline=COPY[index][i],
                        primary="Explore the sample bag.",
                        cta="Explore the bag",
                        host="northport.example",
                        claim_refs=[],
                    ),
                    checks=dict(
                        rights="unknown", mark=None, claim_review="needs_review"
                    ),
                    parts=[
                        dict(
                            asset_id=key,
                            part=1,
                            media="image",
                            sha256=sha256(key.encode()).hexdigest(),
                            dhash64=f"{bits:016x}",
                            width=1080,
                            height=1350,
                            duration_ms=None,
                            regions=[],
                        )
                    ],
                    vision=None,
                    vectors=vectors,
                )
            )
        for left, right, matches in (
            (0, 1, (True, True, True, True)),
            (2, 3, (True, False, False, True)),
            (4, 5, (False, True, True, False)),
            (0, 2, (False, False, False, False)),
            (0, 4, (False, False, False, False)),
            (2, 4, (False, False, False, None)),
        ):
            labels["pairs"].append(
                dict(
                    left=keys[left],
                    right=keys[right],
                    split=split,
                    labels=dict(zip((*VIEWS, "hash_distance"), matches)),
                )
            )
    return batch, labels


if __name__ == "__main__":
    for name, value in zip(("batch.json", "labels.json"), fixture()):
        (HERE / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf8")
