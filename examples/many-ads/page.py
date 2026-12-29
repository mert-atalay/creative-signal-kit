"""Build examples/my-ads.html: My ads for the made-up studio, with labels and briefs.

It runs the same steps as a person: add the ads, agree on topics, save the labels an
assistant gave, choose a brief and check two new ads. Needs ffprobe, which comes with ffmpeg.
"""

import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from src.creative_signal import ad_briefs, ad_import, new_ads, pages  # noqa: E402
from src.creative_signal.contracts import read  # noqa: E402
from src.creative_signal.load_ads import save_topics  # noqa: E402
from src.creative_signal.onboard import onboard  # noqa: E402

READ_ON = "2026-11-03"  # Two days after the last result.
SHOWN = "private/my-brand"  # The folder in the commands on the page.
# Two ads that aren't published yet: headline and post text.
NEW = {
    "vase-new": (
        "Tall vases need grog.",
        "Ground, fired clay helps a tall wall stand up.",
    ),
    "gift": (
        "Give them an afternoon with clay.",
        "One class, one bowl, wrapped for you.",
    ),
}


def build(home):
    """A finished workspace in this folder."""
    onboard(home, read(HERE / "studio.json"))
    ads = shutil.copytree(HERE / "my-ads", home.with_name("my-ads"))
    # Every date on the page is a fixed one, so the page is the same on each day.
    day = lambda module: patch.object(module, "_today", return_value=READ_ON)
    with day(ad_import), day(ad_briefs):
        look = ad_import.add_ads(home, ads)
        ad_import.add_ads(home, ads, confirm=look["confirmation"])
        save_topics(home, read(HERE / "topics.json"))
        ad_import.label_ads(home, None, None, labeller="assistant")
        ad_import.label_ads(home, [HERE / "labels.json"], "example")
        ad_briefs.save_briefs(home, [read(HERE / "briefs.json")], "example")
        ad_briefs.mark(home, chosen=["brief-001"])
        for name, (headline, text) in NEW.items():
            words = dict(name=name, headline=headline, text=text, permission="yes")
            found = new_ads.check_ad(home, [HERE / f"new-ads/{name}.png"], **words)
            given = dict(labels_file=[HERE / "new-labels.json"], assistant="example")
            new_ads.check_ad(home, [found["ad"]], **given)
    return home


def page():
    """My ads as one file that opens on its own, without the pages around it."""
    # Give commands the example folder before any system-specific quoting or JSON escaping.
    with TemporaryDirectory() as folder, patch.object(pages, "typed", return_value=SHOWN):
        home = build(Path(folder).resolve() / "my-brand")
        text = (home / "ads/index.html").read_text(encoding="utf8")
    start, rest = text.split('id="data">', 1)
    data, end = rest.split("</script>", 1)
    data = json.loads(data)
    data.update(home="index.html", board="", sheet="", example=True, windows=False)
    for brief in data["briefs"]:
        brief.pop("on", None)
    for ad in data["fresh"]:
        ad["on"] = READ_ON
    for ad in data["ads"]:
        if ad.get("observation"):
            ad["observation"]["observed_at"] = READ_ON
    data = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    for sign in "<>&":
        data = data.replace(sign, f"\\u{ord(sign):04x}")
    return f'{start}id="data">{data}</script>{end}'


if __name__ == "__main__":
    (ROOT / "examples/my-ads.html").write_text(page(), encoding="utf8")
