"""Make an offline learning lab with synthetic ad metadata, results and reviewer actions."""

import csv
from copy import deepcopy
from datetime import date, timedelta
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.creative_signal import context, learning
from src.creative_signal.contracts import read
from src.creative_signal.intake import save
from src.creative_signal.workspace import profile
from src.creative_signal.create_ad import create_ad

# A separate teaching dataset. No campaign ran and the study references are fictional.
DAY = "2026-05-12"
METRIC = "outbound_ctr_pct"
MARKETS = {
    "northport": (
        "question",
        "detail",
        "supported",
        "Opening on the replaceable part helped viewers identify it. Use the demonstration as a control.",
        "lead_with_demonstration",
    ),
    "lakeside": (
        "question",
        "detail",
        "contradicted",
        "A question opening did not improve response. Try naming the part in the first line.",
        "avoid_question",
    ),
    "hillcrest": (
        "wide",
        "detail",
        "inconclusive",
        "The comparison did not separate the two treatments. Keep the current creative for now.",
        None,
    ),
    "bayview": ("question", "wide", "test", None, None),
    "westport": ("wide", "detail", None, None, None),
    "pinewood": ("question", "detail", None, None, None),
}


def inputs(folder):
    """Build replayable files with verified fictional inventory and daily outcomes."""
    brand = read(ROOT / "config/brand.example.json")
    tax = read(ROOT / "config/taxonomy.json")
    original = read(ROOT / "examples/board/batch.json")
    batch = {**original, "units": []}
    rows = []
    for i, (market, (left, right, *_)) in enumerate(MARKETS.items()):
        brand["locations"][market] = {
            "host": market + ".example",
            "mark": market + "-lockup",
        }
        for j, kind in enumerate((left, right)):
            item = deepcopy(original["units"][4 if kind == "detail" else 0])
            concept = {
                "detail": "detail",
                "wide": "full-bag",
                "question": "opening-question",
            }[kind]
            rid = concept if not i else market + "-" + concept
            item.update(
                revision_id=rid,
                concept_id=concept,
                execution_id=rid + "-still",
                location_id=market,
            )
            item["intent"].update(
                need="repair",
                hypothesis="A clearer opening will help commuters recognize the replaceable part.",
            )
            item["copy"].update(
                host=market + ".example",
                cta="See the part",
                claim_refs=["pull"],
                headline={
                    "detail": "Change the pull.",
                    "wide": "A small part you can replace.",
                    "question": "Which part can you replace?",
                }[kind],
                primary="A closer look at the replaceable zipper pull.",
            )
            v = item["vision"]
            for key, entry in (
                ("need", "repair"),
                (
                    "hook_tactic",
                    {
                        "detail": "demonstration",
                        "wide": "direct_address",
                        "question": "question",
                    }[kind],
                ),
                ("messaging_theme", "small_repairs"),
                (
                    "headline_tactic",
                    {"detail": "command", "wide": "feature", "question": "question"}[
                        kind
                    ],
                ),
            ):
                v["axes"][key].update(
                    value=entry,
                    confidence=0.94,
                    evidence_ids=[
                        "card-1"
                        if key == "hook_tactic" and kind == "detail"
                        else "headline"
                        if key == "headline_tactic"
                        or kind == "question"
                        and key == "hook_tactic"
                        else "promise"
                    ],
                )
            for e in v["evidence"]:
                if e["source"] == "headline":
                    e["note"] = f"“{item['copy']['headline']}”"
                if e["source"] == "primary":
                    e["note"] = f"“{item['copy']['primary']}”"
                if e["source"] == "platform_cta":
                    e["note"] = f"“{item['copy']['cta']}”"
            batch["units"].append(item)
            for day in range(14):
                rows.append(
                    [
                        "demo",
                        "example",
                        "regional",
                        "use-" + rid,
                        (date(2026, 4, 13) + timedelta(days=day)).isoformat(),
                        rid,
                        "USD",
                        "consideration",
                        "sample-window",
                        "2026-05-02",
                        "18.00",
                        1000,
                        14 + (day % 3) + i + j * (3 + i % 3),
                        4,
                        2,
                    ]
                )
    brand["claims"]["pull"]["locations"] = list(MARKETS)
    brief = read(ROOT / "examples/brief.json")
    brief["copy"]["host"] = "northport.example"
    cfg = profile(
        {
            "report_by": ["hook_tactic"],
            "manual_checks": [],
            "integrations": ["csv"],
            "primary_metric": METRIC,
        },
        brand,
        tax,
        brief,
    )
    for k, data in (
        ("brand", brand),
        ("taxonomy", tax),
        ("workspace", cfg),
        ("brief", brief),
        ("criteria", read(ROOT / "examples/benchmark/criteria.json")),
    ):
        save(folder / (k + ".json"), json.dumps(data, indent=2))
    files = learning.paths(folder)
    files.inbox.mkdir(parents=True)
    save(files.root / "inventory.json", json.dumps(batch, indent=2))
    with (files.inbox / "april.csv").open("x", encoding="utf8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            "workspace_id platform account_ref usage_id day revision_id currency objective attribution data_through spend impressions outbound_clicks inquiries qualified_inquiries".split()
        )
        writer.writerows(rows)
    return learning.paths(folder), brand, tax, batch


def review_example(files, brand, tax, market, action, day, lesson=None, direction=None):
    s = context.build(files.db, brand, tax, day, metric=METRIC)
    signal = next(r for r in s["suggestions"] if r["market"] == market)
    event = dict(
        schema="creative-signal/decision-v1",
        workspace_id="demo",
        as_of=day,
        primary_metric=METRIC,
        location_filter=None,
        objective_filter=None,
        context_id=s["context_id"],
        signal_id=signal["signal_id"],
        decision=action,
        recorded_on=day,
        reference=None if action == "test" else "sample-" + market,
    )
    if lesson:
        event["lesson"] = lesson
    if direction:
        event["direction"] = direction
    # Replay the fictional decision on its historical review date. Real workspace
    # decisions go through decision_import or the CLI and check today's inbox.
    learning._record_decision(files, brand, tax, event, review_day=day)


def build(folder):
    if folder.exists():
        raise ValueError("Use a new directory for this fictional exercise")
    files, brand, tax, batch = inputs(folder)
    learning.poll(files, brand, tax)
    for market, (_, _, state, lesson, direction) in MARKETS.items():
        if not state:
            continue
        review_example(files, brand, tax, market, "test", "2026-05-03")
        if state != "test":
            review_example(
                files, brand, tax, market, state, "2026-05-10", lesson, direction
            )
    source = next(u for u in batch["units"] if u["revision_id"] == "detail")
    choice = learning.memory_for(
        files, brand, tax, as_of=DAY, metric=METRIC, unit=source, source="detail"
    )
    made = create_ad(
        brand,
        tax,
        batch,
        "detail",
        read(ROOT / "examples/creation/local.json"),
        folder / "example-design.json",
        photo=ROOT / "examples/board/art/frame-4.webp",
        photo_rights=True,
        memory=choice,
    )
    learning.generation(
        files,
        brand,
        tax,
        choice,
        "create-ad",
        source="detail",
        revision=made["draft"],
        at=DAY + "T11:10:00Z",
    )
    learning.refresh(files, brand, tax, DAY, METRIC)
    return files, brand, tax


def example_page(folder):
    """Pin display timestamps and receipt IDs only for the reproducible public fixture."""
    files, brand, tax = build(folder)
    data = learning.dashboard_data(files, brand, tax, DAY, METRIC)
    assert data["synthetic"] and data["workspace_id"] == "demo"
    data["imports"][0]["at"] = "2026-05-02T13:00:00Z"
    data["uses"][0]["id"] = "use-example-draft"
    return learning.render_learning(data)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python examples/learning/build.py private/learning-lab"
        )
    base = Path(sys.argv[1])
    build(base)
    print(
        "Open learning/index.html in the new sample folder. The example is fictional."
    )
