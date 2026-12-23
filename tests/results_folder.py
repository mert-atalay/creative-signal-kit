"""Made-up ads with purchases. `python results_folder.py FOLDER DAYS [ADS]`"""

import sys
from pathlib import Path

from PIL import Image

import ads_folder as made

ROOT = Path(__file__).resolve().parents[1]
COLUMN = "Results (Website purchases, 7-day click)"


def write(folder, count, apart=0):
    """Ad 2 has another shape for stories. Ad 3 sells nothing.

    `apart` more ads have a story picture that looks different from the feed.
    """
    folder = Path(folder)
    every = range(1, 4 + apart)
    ads = [made.ad(n, Question="", Campaign="Autumn") for n in every]
    for n, ad in enumerate(ads[1:], 2):
        ad["Other placements"] = "" if n == 3 else f"ad-{n}-story.png"
    made.write(folder, ads)
    made.picture(folder / "media/ad-2-story.png", 2, size=(400, 640))
    for n in every[3:]:
        with Image.open(ROOT / "examples/board/art/frame-3.webp") as image:
            image.convert("RGB").save(folder / f"media/ad-{n}-story.png")
    rows = [
        [*row, {1: 2, 2: 1}.get(n, 0)]
        for n in every
        for row in made.days(n, count, spend=f"{10 * n}.00")
    ]
    made.table(folder / "results.csv", [*made.RESULTS, COLUMN], rows)


if __name__ == "__main__":
    write(sys.argv[1], *map(int, sys.argv[2:]))
