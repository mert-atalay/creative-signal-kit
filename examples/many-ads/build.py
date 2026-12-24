"""Draw the twelve made-up pottery ads, their results and two new ads.

Needs Pillow and ffmpeg.
"""

import csv
import random
import subprocess
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent / "my-ads"
CLAY, CREAM, GREEN = "#763F2D", "#F6ECD8", "#183E38"
SAND, SAGE, SKY, ROSE = "#D9A066", "#8FA98F", "#BCD3D6", "#D9958A"
START = date(2026, 10, 5)
DAYS = 28
HEAD = ("Ad ID", "Ad name", "Campaign", "Ad set", "Status", "Headline", "Post text")
HEAD += ("Button", "Link", "Files", "Card headlines", "Permission", "Question", "Goal")
HEAD += ("Version start date", "Created")
BOOKED = "Results (Class bookings, 7-day click)"
PLAYS = ("3-second video plays", *(f"Video plays at {n}%" for n in (25, 50, 75, 100)))
FIRST, CLAYS = "First class", "Choose your clay"
# Name, campaign, headline, post text, button, files, card headlines
ADS = [
    (
        "Door",
        FIRST,
        "Your first class starts here.",
        "Come in, hang up your coat and pick an apron. We’ll show you the rest.",
        "Explore classes",
        ["door"],
        "",
    ),
    (
        "Apron",
        FIRST,
        "Wear what you like.",
        "Aprons are on the hook by the door. Clay washes out of most clothes.",
        "Explore classes",
        ["apron"],
        "",
    ),
    (
        "First hour",
        FIRST,
        "Your first hour at the wheel.",
        "Centre the clay, open it, then pull up the wall. One step at a time.",
        "See the studio",
        ["hour-1", "hour-2", "hour-3"],
        "Centre the clay | Open it up | Pull the wall",
    ),
    (
        "Wheel video",
        FIRST,
        "Watch a bowl take shape.",
        "Eight weeks of clay work start with one slow turn of the wheel.",
        "Explore classes",
        ["wheel.mp4"],
        "",
    ),
    (
        "Seat",
        FIRST,
        "Eight wheels, eight seats.",
        "Every class is small enough for the teacher to reach your wheel.",
        "See the studio",
        ["seat"],
        "",
    ),
    (
        "Two clays",
        CLAYS,
        "Stoneware or porcelain?",
        "Stoneware forgives a slow start. Porcelain shows every fingerprint.",
        "Explore classes",
        ["two-clays"],
        "",
    ),
    (
        "Mug",
        CLAYS,
        "A mug wants stoneware.",
        "It holds its shape while you learn to pull a handle.",
        "Explore classes",
        ["mug"],
        "",
    ),
    (
        "Vase",
        CLAYS,
        "A tall vase wants grog.",
        "Grog is ground, fired clay. It helps a tall wall stand up.",
        "See the studio",
        ["vase"],
        "",
    ),
    (
        "Bowl",
        CLAYS,
        "Thin bowls start with porcelain.",
        "Go slowly, use less water and let it rest between pulls.",
        "Explore classes",
        ["bowl"],
        "",
    ),
    (
        "Test tiles",
        CLAYS,
        "See the glaze before you choose.",
        "A wall of test tiles shows each glaze on each clay.",
        "See the studio",
        ["tiles"],
        "",
    ),
    # Two ads that need something.
    (
        "Shelf",
        CLAYS,
        "Pick your clay from the shelf.",
        "Ask us which one suits your project.",
        "",
        ["shelf"],
        "",
    ),
    (
        "Three pots",
        CLAYS,
        "Three pots, three clays.",
        "Stoneware forgives a slow start. Porcelain shows every fingerprint.",
        "Explore classes",
        ["pots-1", "pots-2", "pots-3"],
        "Stoneware | Earthenware | Porcelain",
    ),
]
MISSING = "pots-3"
# Not published yet. The first looks like the vase, the second like nothing before.
NEW = ("vase-new", "gift")
PAGES = {
    "classes": ("Door", "Wheel video", "Mug", "Bowl"),
    "classes/first-visit": ("Apron", "First hour"),
    "studio": ("Seat", "Vase", "Test tiles"),
    "clay-guide": ("Two clays", "Shelf", "Three pots"),
}
# These start later, on this day of the 28. The others ran long before.
LATER = {"Two clays": 8, "Vase": 10, "Test tiles": 15, "Bowl": 17, "Seat": 25}
LEADS_TO = {name: page for page, names in PAGES.items() for name in names}


def pot(draw, x, y, wide, tall, colour, *, neck=0.6):
    """A pot from its foot up, standing on y."""
    draw.polygon(
        [
            (x - wide * 0.3, y),
            (x + wide * 0.3, y),
            (x + wide / 2, y - tall * 0.5),
            (x + wide * neck / 2, y - tall),
            (x - wide * neck / 2, y - tall),
            (x - wide / 2, y - tall * 0.5),
        ],
        fill=colour,
    )
    draw.ellipse(
        (x - wide * neck / 2, y - tall - 12, x + wide * neck / 2, y - tall + 12),
        fill=GREEN,
    )


def scene(wall, table=SAND):
    image = Image.new("RGB", (540, 675), wall)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 520, 540, 675), fill=table)
    return image, draw


def draw_one(name, turn=0):
    """`turn` moves the wheel in the video."""
    if name == "door":
        image, draw = scene(SKY)
        draw.rectangle((170, 130, 370, 520), fill=GREEN)
        draw.ellipse((330, 320, 350, 340), fill=CREAM)
    elif name in ("door-new", "apron"):  # Two ads with nearly the same picture.
        image, draw = scene(CREAM)
        draw.rectangle((90, 110, 450, 520), fill=CLAY)
        draw.rectangle((270, 110, 276, 520), fill=CREAM)
        if name == "door-new":
            pot(draw, 60, 560, 70, 90, GREEN)
        else:
            draw.line((475, 300, 495, 262, 515, 300), fill=CLAY, width=5)
            draw.polygon([(473, 300), (517, 300), (532, 420), (458, 420)], fill=SAGE)
    elif name.startswith("hour") or name == "wheel":
        image, draw = scene(CREAM, GREEN)
        draw.ellipse((90, 440, 450, 560), fill=CLAY)
        step = {"hour-1": (170, 90, 1.0), "hour-2": (210, 130, 1.0)}
        wide, tall, neck = step.get(name, (190, 260, 0.8))
        pot(draw, 270, 510, wide, tall, SAND, neck=neck)
        draw.rectangle((100 + turn * 30, 495, 130 + turn * 30, 505), fill=CREAM)
    elif name == "seat":
        image, draw = scene(SAGE, CREAM)
        for n in range(8):
            x, y = 75 + n % 4 * 130, 300 + n // 4 * 180
            draw.ellipse((x - 45, y - 22, x + 45, y + 22), fill=CLAY)
    elif name == "tiles":
        image, draw = scene(CREAM)
        for n in range(20):
            x, y = 60 + n % 5 * 88, 70 + n // 5 * 105
            colour = (CLAY, SAGE, SKY, ROSE, GREEN, SAND)[n * 5 % 6]
            draw.rounded_rectangle((x, y, x + 70, y + 86), 8, fill=colour)
    elif name == "shelf":
        image, draw = scene(SKY)
        for row, y in enumerate((230, 400)):
            draw.rectangle((60, y, 480, y + 12), fill=CLAY)
            for n in range(3):
                draw.rounded_rectangle(
                    (90 + n * 130, y - 80, 190 + n * 130, y),
                    10,
                    fill=(SAND, CREAM, ROSE)[(n + row) % 3],
                )
    else:
        wall = {
            "mug": ROSE,
            "vase": SAGE,
            "vase-new": SAGE,
            "bowl": SKY,
            "two-clays": GREEN,
        }
        image, draw = scene(wall.get(name, CREAM))
        if name == "two-clays":
            pot(draw, 165, 570, 170, 230, CLAY)
            pot(draw, 375, 570, 170, 230, CREAM)
        elif name == "mug":
            draw.arc((320, 380, 440, 520), -100, 100, fill=CLAY, width=24)
            pot(draw, 250, 560, 220, 230, CLAY, neck=0.95)
        elif name.startswith("vase"):
            colour = CLAY if name == "vase" else GREEN
            pot(draw, 270, 570, 190, 420, colour, neck=0.35)
        elif name == "gift":
            draw.rectangle((0, 0, 540, 675), fill=CLAY)
            draw.rounded_rectangle((70, 190, 470, 600), 14, fill=CREAM)
            draw.rectangle((245, 190, 295, 600), fill=ROSE)
            draw.rectangle((70, 330, 470, 372), fill=ROSE)
            draw.ellipse((150, 110, 270, 196), outline=ROSE, width=20)
            draw.ellipse((270, 110, 390, 196), outline=ROSE, width=20)
        elif name == "bowl":
            pot(draw, 270, 560, 340, 150, CREAM, neck=1)
        else:
            colour = {"pots-1": CLAY, "pots-2": ROSE, "pots-3": SAGE}[name]
            pot(draw, 270, 570, 220, 300, colour)
    return image


def video(path):
    with TemporaryDirectory() as folder:
        for n in range(12):
            draw_one("wheel", n % 10).resize((432, 540)).save(f"{folder}/{n:02d}.png")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-framerate", "1", "-i", f"{folder}/%02d.png",
             "-pix_fmt", "yuv420p", "-c:v", "libx264", "-map_metadata", "-1", str(path)],
            check=True,
        )  # fmt: skip


def rows():
    for n, (name, campaign, headline, text, button, files, cards) in enumerate(ADS, 1):
        base = [f"99000000000{n:03d}", name, campaign, "Harbour", "Active"]
        question = "first_visit" if campaign == FIRST else "choose_clay"
        end = ["yes", question, "Traffic"]
        names = " | ".join(f if "." in f else f + ".png" for f in files)
        link = f"https://harbour.kilnleaf.example/{LEADS_TO[name]}"
        made = START + timedelta(LATER.get(name, -40) - 1)
        yield [*base, headline, text, button, link, names, cards, *end, "", made]
        if name == "Door":  # Edited while it ran, so it has a second row.
            new = "The red door is ours."
            changed = (START + timedelta(14)).isoformat()
            yield [
                *base,
                new,
                text,
                button,
                link,
                "door-new.png",
                cards,
                *end,
                changed,
                made,
            ]


def watched(seen, luck):
    """3-second plays, and plays to a quarter, half, three quarters and the end."""
    plays = round(seen * luck.uniform(0.22, 0.31))
    far = [round(plays * luck.uniform(*part)) for part in ((0.9, 1.05), (0.42, 0.52))]
    return [plays, *far, round(far[1] * 0.66), round(far[1] * 0.41)]


def results():
    luck, later, films = random.Random(12), random.Random(5), random.Random(8)
    for n in range(1, len(ADS) + 1):
        rate = luck.uniform(0.006, 0.017)
        booked = later.uniform(0.02, 0.09)
        for day in range(DAYS):
            seen = luck.randint(1400, 2600)
            clicks = sum(luck.random() < rate for _ in range(seen))
            spend = f"{seen * luck.uniform(0.0085, 0.0115):.2f}"
            # One number Meta left out, to show what the kit does then.
            shown = "" if (n, day) == (11, 8) else clicks
            when = (START + timedelta(day)).isoformat()
            classes = sum(later.random() < booked for _ in range(clicks))
            if day < LATER.get(ADS[n - 1][0], 0):
                continue  # Not started yet.
            far = watched(seen, films) if ADS[n - 1][0] == "Wheel video" else [""] * 5
            yield [f"99000000000{n:03d}", when, spend, seen, shown, classes, *far]


def main():
    media = HERE / "media"
    media.mkdir(parents=True, exist_ok=True)
    names = [f for ad in ADS for f in ad[5] if "." not in f and f != MISSING]
    for name in [*names, "door-new"]:
        draw_one(name).quantize(16).save(media / f"{name}.png", optimize=True)
    fresh = HERE.parent / "new-ads"
    fresh.mkdir(exist_ok=True)
    for name in NEW:
        draw_one(name).quantize(16).save(fresh / f"{name}.png", optimize=True)
    video(media / "wheel.mp4")  # Twelve seconds, one picture each.
    write()


def write():
    """The two files with words and numbers."""
    results_head = ("Ad ID", "Day", "Amount spent (USD)", "Impressions")
    tables = {
        "ads": (HEAD, rows()),
        "results": ((*results_head, "Outbound clicks", BOOKED, *PLAYS), results()),
    }
    for name, (head, lines) in tables.items():
        with (HERE / f"{name}.csv").open("w", encoding="utf8", newline="") as file:
            out = csv.writer(file, lineterminator="\n")
            out.writerow(head)
            out.writerows(lines)


if __name__ == "__main__":
    main()
