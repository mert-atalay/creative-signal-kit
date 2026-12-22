"""Keep the front page in step with the tested chance code and the prompt. No network access.

The demo works from a single local file, so its script, style and prompt are inline.
Script and style are allowed by hash. Edit the page, src/creative_signal/chance.js or
examples/vision/prompt.txt, then run this.
"""

import argparse
import base64
import hashlib
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "examples/index.html"
SOURCE = ROOT / "src/creative_signal/chance.js"
PROMPT = ROOT / "examples/vision/prompt.txt"
_BLOCK = re.compile(r"(/\* chance\.js: [^\n]*\*/\n).*?(/\* end chance\.js \*/)", re.S)
_PROMPT = re.compile(r'(<textarea id="prompt"[^>]*>).*?(</textarea>)', re.S)


def render(page, source, prompt):
    """Return the page with the current chance code, prompt and matching hashes."""
    page, count = _BLOCK.subn(lambda m: m[1] + source.strip() + "\n" + m[2], page)
    if count != 1:
        raise ValueError("Expected one marked chance.js block on the front page")
    text = escape(prompt, quote=False)
    page, count = _PROMPT.subn(lambda m: m[1] + text + m[2], page)
    if count != 1:
        raise ValueError("Expected one prompt box on the front page")
    for tag in ("style", "script"):
        text = re.search(rf"<{tag}>(.*?)</{tag}>", page, re.S)[1]
        digest = base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()
        page, count = re.subn(
            rf"{tag}-src 'sha256-[^']+'", f"{tag}-src 'sha256-{digest}'", page
        )
        if count != 1:
            raise ValueError(f"Expected one {tag} hash on the front page")
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if out of date.")
    args = parser.parse_args()
    current = PAGE.read_text(encoding="utf8")
    fresh = render(
        current, SOURCE.read_text(encoding="utf8"), PROMPT.read_text(encoding="utf8")
    )
    if args.check and fresh != current:
        raise SystemExit("Run python tools/front_page.py and review the change.")
    if not args.check:
        PAGE.write_text(fresh, encoding="utf8", newline="\n")
        print("Front page is up to date.")
