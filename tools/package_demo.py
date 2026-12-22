"""Package only the reviewed, synthetic demo. No deployment or network access."""

import argparse
import hashlib
import json
import posixpath
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.creative_signal import __version__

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
    "campaign.html",
    "import.html",
    "metrics.html",
    "benchmark.html",
    "workspace.html",
    "context/index.html",
    "learning/index.html",
    "context/agent.json",
    "context/records.jsonl",
    "board/delivery.csv",
    "board/groups.html",
    "board/groups.csv",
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
    "docs/first-campaign.md",
    "docs/import-wizard.md",
    "docs/history-upgrades.md",
    "docs/connections.md",
    "docs/gemini.md",
    "skills/evidence-tagging/SKILL.md",
    "docs/meta.md",
    "docs/workflow.md",
    "docs/board.md",
    "docs/context.md",
    "docs/learning.md",
    "docs/performance-import.md",
    "skills/concept-diversification/SKILL.md",
)


def _verify_fixtures():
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
    import tempfile

    from src.creative_signal.contracts import read
    from src.creative_signal.watch import watch as calculate_watch
    from src.creative_signal.watch import write_report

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


# Sources use repository paths. The ZIP places the contents of examples/ at its root.
_MARKDOWN = re.compile(r"(!?)\[([^\]\n]*)\]\(([^\s)]+)\)")
_HTML = re.compile(r"""(\s(?:href|src)=)(['"])([^'"]{1,512})\2""", re.IGNORECASE)


def _resolve(url, source, paths):
    link = urlsplit(url)
    if link.scheme or link.netloc or not link.path:
        return url
    target = posixpath.normpath(posixpath.join(posixpath.dirname(source), link.path))
    if target not in paths:
        return None
    relative = posixpath.relpath(paths[target], posixpath.dirname(paths[source]))
    return link._replace(path=relative).geturl()


def _relocate(source, data, paths):
    if source.endswith(".md"):

        def markdown(match):
            image, label, url = match.groups()
            target = _resolve(url, source, paths)
            if target is None:
                return f"{label} *(full source)*"
            return f"{image}[{label}]({target})"

        # A screenshot can itself be a link. Keep the outer destination and
        # use the alt text as the clickable label in the smaller offline edition.
        text = re.sub(
            r"\[!\[([^\]\n]*)\]\([^\n)]+\)\]\(", r"[\1](", data.decode("utf8")
        )
        text = _MARKDOWN.sub(markdown, text)
        if source.startswith("docs/"):
            text = (
                "> **[Offline demo](../index.html)** · Run commands from the full source checkout. "
                "Items marked *full source* are available there.\n\n" + text
            )
        return text.encode("utf8")
    if source.endswith(".html"):

        def html(match):
            prefix, quote, url = match.groups()
            target = _resolve(url, source, paths)
            if target is None:
                raise ValueError(
                    f"Missing offline target in {source}. Check the demo list."
                )
            return prefix + quote + target + quote

        return _HTML.sub(html, data.decode("utf8")).encode("utf8")
    return data


def _payload(*, refresh=False):
    paths = {f"examples/{name}": name for name in PAGES}
    paths.update({ref: ref for ref in REFERENCES})
    # Read once so the file that passed review is exactly what gets packaged.
    sources = {}
    for name in paths:
        file = ROOT / name
        if file.resolve() != file or not file.is_file():
            raise ValueError(f"Missing or linked example input at {name}")
        data = file.read_bytes()
        if file.suffix not in {".pptx", ".webp"}:
            data = data.replace(b"\r\n", b"\n")
        sources[name] = data

    hashes = {k: hashlib.sha256(v).hexdigest() for k, v in sources.items()}
    manifest = ROOT / "tools" / "demo_manifest.json"
    if manifest.resolve() != manifest:
        raise ValueError("Use a local demo manifest.")
    if not refresh:
        if not manifest.is_file():
            raise ValueError(
                "Restore the reviewed demo manifest from a clean checkout."
            )
        reviewed = json.loads(manifest.read_text(encoding="utf8"))
        if hashes != reviewed:
            raise ValueError(
                "Demo files differ from the reviewed manifest. Inspect every changed input before packaging."
            )

    _verify_fixtures()
    payload = {paths[k]: _relocate(k, v, paths) for k, v in sources.items()}
    if refresh:
        manifest.write_text(
            json.dumps(hashes, sort_keys=True, indent=2) + "\n",
            encoding="utf8",
            newline="\n",
        )
    return payload


def build(target):
    payload = _payload()
    payload["START.txt"] = (
        b"Open index.html in a browser. Keep these files together.\n"
        b"All examples are fictional. No keys, registration or uploads are needed.\n"
        b"The demo includes selected Markdown references. Get the full source for\n"
        b"the CLI, editable settings, tests and complete linked documentation.\n"
        b"The examples are synthetic. No campaign ran. See LICENSE.\n"
    )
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
            # Only the reviewed fictional release is intended for shared hosting.
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            demo.writestr(info, data, compress_type=ZIP_DEFLATED)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (target / "SHA256SUMS").write_text(f"{digest}  {archive.name}\n", encoding="utf8")
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("directory", nargs="?", type=Path)
    mode.add_argument(
        "--refresh-manifest",
        action="store_true",
        help="Maintainers only. Approve the inspected fictional inputs and update tools/demo_manifest.json without packaging.",
    )
    args = parser.parse_args()
    if args.refresh_manifest:
        _payload(refresh=True)
        print("Updated tools/demo_manifest.json. Check the diff before sharing.")
    else:
        print(build(args.directory))
