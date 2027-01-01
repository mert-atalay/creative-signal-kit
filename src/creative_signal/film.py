"""Stills from a video, for somebody who can't watch it, and if the file has sound.

A still shows one moment. It never shows a movement, a cut or a sound, and two videos
with the same stills can still differ. So what this finds is something to look at.
"""

import json
import subprocess
from io import BytesIO
from shutil import which

from PIL import Image, ImageDraw, ImageOps

from .look_alike import mark, near, plain
from .shapes import eight_bits, one_shape, opened, same_design

FIRST = 3000  # The first seconds of a video, in milliseconds.
OPENING = (0, 500, 1000, 2000, FIRST)
LATER = 12  # So many stills over the whole video, for the sheet.
ACROSS, CELL, MARGIN = 4, 300, 34
NO_FFMPEG = (
    "ffmpeg isn’t installed, so the kit can’t make stills of a video. Install ffmpeg and"
    " run this again. Without it, somebody watches the video and writes what they see in"
    " the first seconds with compare-ads --opening-only, or you give a screenshot of the"
    " start as a picture of its own."
)


def can_grab():
    return bool(which("ffmpeg"))


def _run(words):
    done = subprocess.run(words, capture_output=True, timeout=60, check=True)
    return done.stdout


def grab(path, ms):
    """The picture that a video shows at this moment, as PNG, or nothing if it's over."""
    words = ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe"]
    words += ["-f", "mov", "-ss", f"{ms / 1000:.3f}", "-i", str(path.resolve())]
    words += ["-map", "0:v:0", "-frames:v", "1", "-vf", "scale='min(1080,iw)':-2"]
    words += ["-c:v", "png", "-f", "image2pipe", "pipe:1"]
    try:
        return _run(words)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "ffmpeg can’t read this video. Save it again as MP4 and check it once more."
        ) from exc


def has_sound(path):
    """If the file has an audio track. None if nothing here can tell.

    A track can still be empty, so only a missing one says something: nobody hears this.
    """
    words = ["ffprobe", "-protocol_whitelist", "file", "-f", "mov", "-v", "error"]
    words += ["-select_streams", "a", "-show_entries", "stream=index", "-of", "json"]
    try:
        return bool(json.loads(_run([*words, str(path.resolve())]))["streams"])
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


def opening_times(duration):
    return [ms for ms in OPENING if ms < duration]


def later_times(duration):
    """Evenly over the whole video, each in the middle of its part."""
    return [round((n + 0.5) * duration / LATER) for n in range(LATER)]


def sheet(stills):
    """All of them on one picture, each with its second."""
    high = (len(stills) + ACROSS - 1) // ACROSS * (CELL + MARGIN)
    page = Image.new("RGB", (ACROSS * CELL, high), "#ffffff")
    pen = ImageDraw.Draw(page)
    for place, (ms, raw) in enumerate(stills):
        x, y = place % ACROSS * CELL, place // ACROSS * (CELL + MARGIN)
        with Image.open(BytesIO(raw)) as source:
            image = eight_bits(ImageOps.exif_transpose(source)).convert("RGB")
            image.thumbnail((CELL - 12, CELL - 12))
        page.paste(
            image, (x + (CELL - image.width) // 2, y + (CELL - image.height) // 2)
        )
        pen.text(
            (x + 10, y + CELL + 4), f"{ms / 1000:.1f} s", fill="#000000", font_size=24
        )
    return page


def _same(one, other, raw):
    """If two stills look the same. `raw` gives the bytes of a still."""
    if one["sha256"] == other["sha256"]:
        return True
    shape = lambda part: part["width"] / part["height"]
    flat = plain(one["dhash64"]) and plain(other["dhash64"])
    if not one_shape(shape(one), shape(other)):
        return False
    if not flat and not near(mark(one), mark(other)):
        return False
    both = (opened(BytesIO(raw(part))) for part in (one, other))
    return same_design(*both, near=True) == "same"


def may_start_alike(mine, theirs):
    """If it’s worth opening the stills of two videos, by the marks of the first ones."""
    one, two = mine[0], theirs[0]
    empty = plain(one["dhash64"]) and plain(two["dhash64"])
    return one["sha256"] == two["sha256"] or empty or near(mark(one), mark(two))


def same_start(mine, theirs, raw):
    """Until which moment two videos show the same stills, or None.

    An empty picture, such as a black one, is in many videos. So it can't show that two
    of them start the same way, and one single still isn't enough either.
    """
    other, until, telling = {row["at_ms"]: row for row in theirs}, None, 0
    for row in mine:
        here = other.get(row["at_ms"])
        if not here or not _same(row, here, raw):
            break
        until, telling = row["at_ms"], telling + (not plain(row["dhash64"]))
    return until if telling >= 2 else None


def same_rest(mine, theirs, raw):
    """How many of the stills over the whole video look the same, and of how many."""
    pairs = [*zip(mine, theirs)]
    return sum(_same(*pair, raw) for pair in pairs), len(pairs)
