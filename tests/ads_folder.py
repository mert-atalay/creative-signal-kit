"""Make a folder of fictional ads for the tests. Every name, number and ID is made up."""

import csv
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path
from unittest import SkipTest

from PIL import Image, ImageDraw

ADS = ("Ad ID", "Ad name", "Campaign", "Ad set", "Status", "Headline", "Post text")
ADS += ("Button", "Link", "Files", "Format", "Permission", "Question", "Goal")
RESULTS = ("Ad ID", "Day", "Amount spent (USD)", "Impressions", "Outbound clicks")
START = date(2026, 10, 1)


def ad_id(n):
    return f"99000000000{n:03d}"


def picture(path, n, *, size=(400, 500), mark=None, quality=None):
    """A distinct flat drawing for each number. `mark` changes a small part of it."""
    image = Image.new("RGB", size, (40 + n * 13 % 180, 90 + n * 29 % 120, 70))
    draw = ImageDraw.Draw(image)
    draw.rectangle((30 + n * 9, 60, 190 + n * 9, 300 + n * 5), fill=(240, 230, 200))
    if mark:
        draw.rectangle((60, 400, 140, 430), fill=mark)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, **({"quality": quality} if quality else {}))
    return path


def clip(path):
    if not shutil.which("ffmpeg"):
        raise SkipTest("Needs ffmpeg")
    path.parent.mkdir(parents=True, exist_ok=True)
    source = "color=c=teal:s=64x80:d=1:r=5"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, str(path)], check=True
    )
    return path


def table(path, head, rows, **options):
    encoding = options.pop("encoding", "utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding=encoding, newline="") as file:
        out = csv.writer(file, **options)
        out.writerow(head)
        out.writerows(rows)
    return path


def ad(n, **changes):
    row = {
        "Ad ID": ad_id(n),
        "Ad name": f"Made-up ad {n}",
        "Campaign": "Autumn" if n % 2 else "Spring",
        "Ad set": "West",
        "Status": "ACTIVE",
        "Headline": f"Headline {n}",
        "Post text": f"Words above ad {n}.",
        "Button": "Learn more",
        "Link": "https://harbour.kilnleaf.example/classes?source=made-up",
        "Files": f"ad-{n}.png",
        "Format": "",
        "Permission": "yes",
        "Question": "choose_clay",
        "Goal": "consideration",
    }
    row.update(changes)
    return row


def days(n, count=7, *, start=START, spend="10.50", impressions=1000, clicks=20):
    return [
        [ad_id(n), (start + timedelta(k)).isoformat(), spend, impressions, clicks + n]
        for k in range(count)
    ]


def write(folder, ads, results=None, *, pictures=True):
    """`ads` are rows from ad(). Their picture files are drawn unless told otherwise."""
    folder = Path(folder)
    head = [*ADS, *sorted({k for row in ads for k in row} - set(ADS))]
    table(folder / "ads.csv", head, [[row.get(k, "") for k in head] for row in ads])
    if results is not None:
        table(folder / "results.csv", RESULTS, results)
    if pictures:
        for n, row in enumerate(ads, 1):
            for k, name in enumerate(filter(None, row["Files"].split("|"))):
                name = name.strip()
                if not name.endswith(".mp4"):
                    picture(folder / "media" / name, n + 40 * k)
    return folder
