"""Package only the reviewed, synthetic demo. No deployment or network access."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.creative_signal import __version__  # noqa: E402

# No directory walks, environment files or working reports.
PAGES = (
    "index.html",
    "portfolio.html",
    "thresholds.html",
    "watch/index.html",
    "capture.html",
    "labels.html",
    "creation/design.json",
    "board.html",
    "flow.html",
    "demo.html",
    "start.html",
    "metrics.html",
    "benchmark.html",
    "workspace.html",
    "context/index.html",
    "learning/index.html",
    "context/agent.json",
    "context/records.jsonl",
    "board/delivery.csv",
    "board/batch.json",
    "board/art/frame-0.webp",
    "board/art/frame-4.webp",
    "design.pptx",
)
REFERENCES = (
    "LICENSE",
    "docs/analytics.md",
    "docs/create-ad.md",
    "docs/portfolio.md",
    "docs/watch.md",
    "docs/tag-batch.md",
    "docs/first-ad.md",
    "docs/meta.md",
    "docs/workflow.md",
    "docs/board.md",
    "docs/context.md",
    "docs/learning.md",
    "docs/performance-import.md",
    "skills/concept-diversification/SKILL.md",
)


def build(target):
    inventory = json.loads(
        (ROOT / "examples/board/batch.json").read_text(encoding="utf-8")
    )
    if inventory["workspace_id"] != "demo" or not all(
        unit["vision"]["source"] == "synthetic" for unit in inventory["units"]
    ):
        raise ValueError("Expected the fictional campaign. Use a clean checkout.")
    watch = json.loads(
        (ROOT / "examples/watch/captures.json").read_text(encoding="utf-8")
    )
    if watch["workspace_id"] != "demo" or not all(
        c["source"] == "fictional" for c in watch["captures"]
    ):
        raise ValueError("Use only the fictional watch inputs.")
    from src.creative_signal.watch import watch as calculate_watch, write_report
    from src.creative_signal.contracts import read
    import tempfile

    example = calculate_watch(
        read(ROOT / "config/brand.example.json"),
        read(ROOT / "config/strategy.json"),
        [ROOT / "examples/watch/captures.json"],
        batch=read(ROOT / "examples/watch/portfolio.json"),
        country="US",
        market="northport",
        objective="consideration",
    )
    with tempfile.TemporaryDirectory() as td:
        rebuilt = Path(td) / "watch"
        write_report(example, rebuilt)
        if (ROOT / "examples/watch/index.html").read_text(encoding="utf8") != (
            rebuilt / "index.html"
        ).read_text(encoding="utf8"):
            raise ValueError(
                "Rebuild the watch from reviewed example inputs before packaging."
            )
    # Do not distribute an operator's real dashboard by accident.
    from examples.learning.build import example_page

    with tempfile.TemporaryDirectory() as tmp:
        if (ROOT / "examples/learning/index.html").read_text(
            encoding="utf8"
        ) != example_page(Path(tmp) / "fixture"):
            raise ValueError(
                "Rebuild learning from the synthetic fixture before packaging."
            )
    payload = {}
    for name in (*PAGES, *REFERENCES):
        file = ROOT / ("examples" if name in PAGES else "") / name
        if file.is_symlink() or not file.resolve().is_relative_to(ROOT):
            raise ValueError("Unexpected file in the example set")
        data = file.read_bytes()
        if name == "flow.html":
            data = data.replace(b'href="../', b'href="')
        payload[name] = data
    payload["START.txt"] = (
        "Open index.html in a browser. Keep these files together.\n"
        "All examples are fictional. No keys, registration or uploads are needed.\n"
        "The demo includes selected Markdown references. Get the full source for\n"
        "the CLI, editable settings, tests and complete linked documentation.\n"
        "The examples are synthetic. No campaign ran. See LICENSE.\n"
    ).encode()
    folder = target / "site"
    archive = target / f"creative-signal-kit-demo-{__version__}.zip"
    if target.exists():
        raise ValueError("Choose a fresh output folder")
    folder.mkdir(parents=True)
    with ZipFile(archive, "x") as demo:
        for name, data in sorted(payload.items()):
            path = folder / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
            demo.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (target / "SHA256SUMS").write_text(f"{digest}  {archive.name}\n", encoding="utf8")
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(build(parser.parse_args().directory))
