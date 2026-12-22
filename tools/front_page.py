"""Keep the front page in step with the tested chance code. No network access.

The demo works from a single local file, so its script and style are inline and
allowed by hash. Edit the page or src/creative_signal/chance.js, then run this.
"""

import argparse
import base64
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "examples/index.html"
SOURCE = ROOT / "src/creative_signal/chance.js"
_BLOCK = re.compile(r"(/\* chance\.js: [^\n]*\*/\n).*?(/\* end chance\.js \*/)", re.S)


def render(page, source):
    """Return the page with the current chance code and matching hashes."""
    page, count = _BLOCK.subn(lambda m: m[1] + source.strip() + "\n" + m[2], page)
    if count != 1:
        raise ValueError("Expected one marked chance.js block on the front page")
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
    fresh = render(current, SOURCE.read_text(encoding="utf8"))
    if args.check and fresh != current:
        raise SystemExit("Run python tools/front_page.py and review the change.")
    if not args.check:
        PAGE.write_text(fresh, encoding="utf8", newline="\n")
        print("Front page is up to date.")
