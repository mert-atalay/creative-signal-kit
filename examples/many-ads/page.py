"""Build examples/my-ads.html: My ads for the made-up studio, with labels and briefs.

It runs the same steps as a person: add the ads, agree on topics, save the labels an
assistant gave, choose a brief, check three new ads and read them next to the others. Needs ffprobe, which comes with ffmpeg.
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

from src.creative_signal import (  # noqa: E402
    ad_briefs,
    ad_import,
    lineup,
    meta_signals,
    new_ads,
    pages,
)
from src.creative_signal.brand_rules import brand_rules  # noqa: E402
from src.creative_signal.contracts import read  # noqa: E402
from src.creative_signal.load_ads import save_topics  # noqa: E402
from src.creative_signal.meta_ads import Refused  # noqa: E402
from src.creative_signal.onboard import onboard  # noqa: E402
from src.creative_signal.pair_review import compare_ads  # noqa: E402

READ_ON = "2026-11-03"  # Two days after the last result.
SHOWN = "private/my-brand"  # The folder in the commands on the page.
# Three ads that aren't published yet: picture, headline and post text.
NEW = {
    "vase-new": (
        "new-ads/vase-new.png",
        "Tall vases need grog.",
        "Ground, fired clay helps a tall wall stand up.",
    ),
    "gift": (
        "new-ads/gift.png",
        "Give them an afternoon with clay.",
        "One class, one bowl, wrapped for you.",
    ),
    "first-mug": (
        "my-ads/media/mug.png",
        "Take your first mug home.",
        "We glaze it, and your first mug is fired for free. Only until November 30.",
    ),
}


class Recorded:
    """The made-up answers in meta-signals.json, asked for like Meta's own. No network."""

    version, _headers = "v27.0", {"Authorization": "Bearer made-up"}

    def __init__(self, said):
        self.said = said

    def pages(self, path, fields, level="adset", **_):
        sets, asked = self.said["sets"], fields.split(",")
        if "adset_name" in asked:
            return [
                dict(
                    ad_id=ad,
                    adset_id=one["id"],
                    adset_name=one["name"],
                    campaign_name=one["campaign"],
                )
                for one in sets
                for ad in one["ads"]
            ]
        if set(asked) & set(self.said["refused"]):
            refused = Refused("odd")
            refused.code = 100
            raise refused
        of_set = path.endswith("/adsets")
        answers = self.said["answers"]["adset" if of_set else "adsinsights"]
        idents = dict(
            ad=[ad for one in sets for ad in one["ads"]],
            adset=[one["id"] for one in sets],
            account=[self.said["account"]["id"]],
        )[level]
        key = "id" if of_set else f"{level}_id"
        return [{key: ident, **answers.get(ident, {})} for ident in idents]


def signals(home):
    """What the made-up Meta says about the made-up ads."""
    said = read(HERE / "meta-signals.json")
    with patch.object(meta_signals, "now", return_value=f"{READ_ON}T09:00:00Z"):
        reading = meta_signals.fetch(
            Recorded(said), said["account"], said["first"], said["last"], READ_ON
        )
    meta_signals.save(home, reading)
    ad_import.refresh(home)


def numbered(home, ad, named):
    """Each named ad with the number that its picture has on the sheets."""
    desk = new_ads._Desk(home)
    shown, _ = lineup._pictures(desk, desk.drafts.one(ad))
    where = {row["ad"]: n for n, one in enumerate(shown, 1) for row in one["ads"]}
    return [dict(n=where[name], detail=detail) for name, detail in named.items()]


def readings(home):
    """What the made-up reader saw: every picture once, then the new ads next to others."""
    said = read(HERE / "readings.json")

    def reply(answer):
        path = home / "reading.json"
        path.write_text(json.dumps(answer), encoding="utf8")
        return path

    for ad, seen in said["looked"].items():
        form = new_ads.check_ad(home, [ad], look_at_all=True)["write"]
        close = numbered(home, ad, seen["comes_close"])
        new_ads.check_ad(home, [ad], looked=reply(form | seen | dict(comes_close=close)))
    for row in said["pairs"]:
        pair = (home, row["left"], row["right"])
        form = compare_ads(*pair)["write"]
        compare_ads(*pair, reply(form | row["whole"]), remember=True)
        form = compare_ads(*pair, opening_only=True)["write"]
        for side in ("left", "right"):
            form[side] |= row["first"][side]
        words = {key: row["first"][key] for key in ("visual", "promise")}
        compare_ads(*pair, openings=reply(form | words), remember=True)
    (home / "reading.json").unlink()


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
        brand_rules(home, read(HERE / "rules.json"), confirm=True)
        for name, (picture, headline, text) in NEW.items():
            words = dict(name=name, headline=headline, text=text, permission="yes")
            found = new_ads.check_ad(home, [HERE / picture], **words)
            given = dict(labels_file=[HERE / "new-labels.json"], assistant="example")
            new_ads.check_ad(home, [found["ad"]], **given)
        readings(home)
        signals(home)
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
