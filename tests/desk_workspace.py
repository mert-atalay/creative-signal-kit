"""A small made-up workspace for My ads with the drop form. Run it to get one in a folder."""

import json
import sys
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import ads_folder as made  # noqa: E402
from src.creative_signal.ad_import import add_ads  # noqa: E402
from src.creative_signal.contracts import ROOT, read  # noqa: E402
from src.creative_signal.onboard import onboard  # noqa: E402


def make(home):
    """Three ads in two places, without labels. The pictures to drop are beside it."""
    home = Path(home)
    workspace, folder = home / "brand", home / "brand-ads"
    onboard(workspace, read(ROOT / "examples/onboarding.json"))
    path = workspace / "brand.json"
    brand = read(path)
    here = next(iter(brand["locations"]))
    brand["locations"]["hillside"] = brand["locations"][here]
    path.write_text(json.dumps(brand), encoding="utf8")
    ads = [made.ad(n, Market=here) for n in (1, 2, 3)]
    made.write(folder, ads, [row for n in (1, 2, 3) for row in made.days(n)])
    with redirect_stderr(StringIO()):
        look = add_ads(workspace, folder)
        add_ads(workspace, folder, confirm=look["confirmation"])
    for n in range(1, 4):
        made.picture(home / f"new/card-{n}.png", 20 + n)
    (home / "new/not-a-picture.png").write_text("Just some words.\n", encoding="utf8")
    return workspace


if __name__ == "__main__":
    print(make(sys.argv[1]))
