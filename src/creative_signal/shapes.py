"""Tell a picture in another shape from another picture. Made for feed and stories."""

from collections import Counter
from operator import mul

from PIL import Image, ImageOps

BIN = 43  # Six steps of each color.
# Measured on cropped, padded and unrelated pictures. Between the two, nobody knows.
DIFFERENT = dict(colors=0.4, pattern=0.45)
SAME = dict(colors=0.55, pattern=0.75)
WIDE = 20


def _colors(image):
    """How much there is of each color. A color between two steps counts for both."""
    side = 32
    data = image.resize((side, side), Image.Resampling.BOX).tobytes()
    found = Counter()
    for at in range(0, len(data), 3):
        near = []
        for value in data[at : at + 3]:
            low, rest = divmod(value, BIN)
            near.append(((low, 1 - rest / BIN), (low + 1, rest / BIN)))
        for r, a in near[0]:
            for g, b in near[1]:
                for blue, c in near[2]:
                    found[r, g, blue] += a * b * c / side**2
    return found


def _alike(a, b):
    """How well two patches follow each other, from -1 to 1. None for a flat one."""
    n, one, two = len(a), sum(a), sum(b)
    # In whole numbers, because this runs hundreds of times for one pair.
    spread = n * sum(map(mul, a, a)) - one * one
    other = n * sum(map(mul, b, b)) - two * two
    if min(spread, other) < 4 * n * n:
        return None
    return (n * sum(map(mul, a, b)) - one * two) / (spread * other) ** 0.5


def _pattern(one, two):
    """How well one picture, or most of it, can be found somewhere in the other."""
    best = None
    for small, big in ((one, two), (two, one)):
        high = max(8, round(WIDE * small.height / small.width))
        patch = small.resize((WIDE, high), Image.Resampling.BOX)
        for scale in (1, 1.1, 1.2, 1.35, 1.5, 1.75, 2):
            wide = round(WIDE * scale)
            tall = max(4, round(wide * big.height / big.width))
            whole = big.resize((wide, tall), Image.Resampling.BOX)
            for down in range(min(0, tall - high), max(0, tall - high) + 1):
                top, end = max(0, down), min(tall, down + high)
                if end - top < 0.55 * high:
                    continue
                mine = patch.crop((0, top - down, WIDE, end - down)).tobytes()
                for right in range(wide - WIDE + 1):
                    theirs = whole.crop((right, top, right + WIDE, end)).tobytes()
                    match = _alike(mine, theirs)
                    if match is not None and (best is None or match > best):
                        best = match
                        if best >= SAME["pattern"]:
                            return best
    return 1 if best is None else best


def same_picture(a, b):
    """If these are one picture in two shapes: True, False, or None if it's unclear."""
    with Image.open(a) as one, Image.open(b) as two:
        one, two = (ImageOps.exif_transpose(i).convert("RGB") for i in (one, two))
    for image in (one, two):
        image.thumbnail((400, 400))
    mine, theirs = _colors(one), _colors(two)
    colors = sum(min(much, theirs[color]) for color, much in mine.items())
    if colors < DIFFERENT["colors"]:
        return False
    pattern = _pattern(one.convert("L"), two.convert("L"))
    if pattern < DIFFERENT["pattern"]:
        return False
    return True if colors >= SAME["colors"] and pattern >= SAME["pattern"] else None
