"""Build a fictional, offline demonstration in a new folder. No model calls."""

import json
import sys
from copy import deepcopy
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.creative_signal.benchmark import digest
from src.creative_signal.contracts import read
from src.creative_signal.intake import prepare, save

# Expected values are authored examples. They have no empirical standing.
CARDS = {
    "spotlight": ("One bag. Less bulk.", "benefit", "clear", "absent"),
    "tutorial": ("Clip the tab into place.", "how_it_works", "absent", "text"),
    "offer": ("A closer look", "unclear", "clear", "button"),
}


def artwork(folder, rev):
    headline, _, mark, action = CARDS[rev]
    path = folder / "media" / (rev + ".png")
    image = Image.new("RGB", (1080, 1350), "#faf7ef")
    draw = ImageDraw.Draw(image)
    regions = []

    def line(text, kind, top, size):
        font = ImageFont.load_default(size=size)
        area = draw.textbbox((90, top), text, font=font)
        bounds = [p / d for p, d in zip(area, (1080, 1350, 1080, 1350))]
        draw.text((90, top), text, font=font, fill="#173a39")
        regions.append(
            dict(kind=kind, box=bounds, source="layer", start_ms=None, end_ms=None)
        )

    if mark == "clear":
        line("DRIFTLOOM", "logo", 90, 40)
    line(headline, "copy", 225, 76)
    if rev == "tutorial":
        draw.ellipse((310, 520, 750, 980), outline="#173a39", width=68)
        draw.rounded_rectangle((483, 390, 577, 750), 30, "#d05d3a")
    elif rev == "spotlight":
        draw.arc((380, 420, 700, 760), 180, 360, "#173a39", width=36)
        draw.rounded_rectangle((190, 575, 890, 1000), 95, "#173a39")
        draw.rectangle((290, 755, 790, 780), "#c1f175")
    else:
        draw.rectangle((0, 410, 1080, 980), "#173a39")
        for y in range(425, 980, 50):
            draw.rectangle((415, y, 665, y + 24), "#c1f175")
    if action == "button":
        draw.rounded_rectangle((65, 1100, 410, 1220), 30, "#c1f175")
    if action != "absent":
        line("See the part", "cta", 1130, 47)
    image.save(path)
    return path, regions


def references():
    for rev, (_, angle, mark, cta) in CARDS.items():
        for field, value in [
            ("axes.angle", angle),
            ("frames.brand_mark", mark),
            ("frames.visible_cta", cta),
            ("frames.text_density", "light"),
        ]:
            row = dict(revision_id=rev, field=field)
            if field.startswith("frames."):
                row["part"] = 1
            if value == "unclear":
                yield dict(**row, state="unknown")
            else:
                yield dict(**row, state="answerable", value=value)


def synthetic(batch, taxonomy, model, trial, labels):
    def tag(value):
        clear = value not in ("unclear", "inapplicable")
        return dict(
            value=value,
            confidence=0.8 if clear else None,
            evidence_ids=["card"] if clear else [],
        )

    run = deepcopy(batch)
    for unit in run["units"]:
        rev = unit["revision_id"]
        axes, frames = [
            {key: tag("unclear") for key in taxonomy[g]} for g in ("axes", "frames")
        ]
        for label in labels:
            if label["revision_id"] == rev:
                group, field = label["field"].split(".")
                (axes if group == "axes" else frames)[field] = tag(
                    label.get("value", "unclear")
                )
        if model == "toy-a" and trial == 2 and rev == "tutorial":
            frames["visible_cta"] = tag("absent")
        if model == "toy-b" and rev == "spotlight":
            axes["angle"] = tag("unclear")
        unit["vision"] = dict(
            source="synthetic",
            model_ref=model,
            prompt_version="toy-v1",
            locale="en",
            taxonomy_version=taxonomy["version"],
            observed_at=f"2026-04-02T10:00:0{trial}Z",
            axes=axes,
            segments=[dict(part=1, start_ms=None, end_ms=None, tags=frames)],
            evidence=[
                dict(
                    id="card",
                    part=1,
                    box=[0, 0, 1, 1],
                    start_ms=None,
                    end_ms=None,
                    source="pixels",
                    note="Fictional card. " + unit["copy"]["headline"],
                )
            ],
        )
    return run


def build(folder):
    def write(name, data):
        save(folder / name, json.dumps(data, indent=2) + "\n")

    folder.mkdir(parents=True, mode=0o700)
    (folder / "media").mkdir()
    brand = read(ROOT / "config/brand.example.json")
    taxonomy = read(ROOT / "config/taxonomy.json")
    batch = None
    cases = []
    for rev, (headline, _, _, _) in CARDS.items():
        brief = read(ROOT / "examples/brief.json")
        brief.update(concept_id=rev, execution_id=rev, revision_id=rev)
        brief["copy"].update(headline=headline, primary=headline, claim_refs=[])
        brief["checks"]["rights"] = "documented"
        path, regions = artwork(folder, rev)
        batch = prepare(brand, taxonomy, brief, [path], batch)
        batch["units"][-1]["parts"][0]["regions"] = regions
        cases.append(
            dict(revision_id=rev, family="sample-template", split="development")
        )
    batch["as_of"] = "2026-04-03T00:00:00Z"
    labels = list(references())
    plan = dict(
        batch="batch.json",
        brand="brand.json",
        taxonomy="taxonomy.json",
        labels="labels.json",
        criteria="criteria.json",
        cases=cases,
        split="development",
    )
    write("batch.json", batch)
    write("brand.json", brand)
    write("taxonomy.json", taxonomy)
    write("criteria.json", read(Path(__file__).with_name("criteria.json")))
    write("labels.json", labels)
    write("plan.json", plan)
    methods = {}
    for model in ("toy-a", "toy-b"):
        recipe = dict(
            provider="toy",
            model_ref=model,
            source="synthetic",
            locale="en",
            prompt_version="toy-v1",
            prompt_digest=digest("authored example"),
            settings={},
        )
        files = []
        for trial in (1, 2, 3):
            files.append(f"{model}-{trial}.json")
            write(files[-1], synthetic(batch, taxonomy, model, trial, labels))
        methods[model] = dict(recipe=recipe, runs=files)
    write("manifest.json", dict(plan, methods=methods))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python examples/benchmark/build.py NEW_FOLDER")
    build(Path(sys.argv[1]))
