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


def eight_bits(image):
    """A gray picture with 16 bits for each point, as one with 8. Otherwise it turns white."""
    if not image.mode.startswith("I;16"):
        return image
    first = 0 if image.mode.endswith("B") else 1  # Where the larger half of a number is.
    return Image.frombytes("L", image.size, image.tobytes()[first::2])


def opened(path):
    """A picture as the comparisons need it: upright, small, and how much of each color."""
    with Image.open(path) as image:
        image.draft("RGB", (800, 800))  # A large photo opens much faster this way.
        image = eight_bits(ImageOps.exif_transpose(image)).convert("RGB")
    image.thumbnail((400, 400))
    return image, _colors(image)


def _shared(one, two):
    return sum(min(much, two[1][color]) for color, much in one[1].items())


def _found(one, two):
    return _pattern(one[0].convert("L"), two[0].convert("L"))


def same_picture(a, b):
    """If these are one picture in two shapes: True, False, or None if it's unclear."""
    one, two = opened(a), opened(b)
    colors = _shared(one, two)
    if colors < DIFFERENT["colors"]:
        return False
    pattern = _found(one, two)
    if pattern < DIFFERENT["pattern"]:
        return False
    return True if colors >= SAME["colors"] and pattern >= SAME["pattern"] else None


# For two ads that nobody said belong together, the limits are stricter. Measured on real
# ads made from one template (at least 0.64, 0.60 and 0.76) and on unrelated ones.
DESIGN = dict(pattern=0.6, tiles=0.55, colors=0.72)
COPY = 0.8  # A small change leaves at least this many tiles as they were.
SIZES = dict(colors=0.75, pattern=0.75, perhaps=0.6)
SHAPE = 0.1  # Two shapes this close count as one.
TILES, CLOSE = 24, 24
# Measured on drawings and photos. A picture that was only saved again, or made smaller,
# differs by 18 at most in any small square. A changed word of readable size, about 40
# pixels high on a picture of 1080, differs by 24 or more. Smaller print can slip through.
SQUARE, STEADY = 8, 20


def one_shape(a, b):
    return abs(a / b - 1) <= SHAPE


def unchanged(a, b):
    """If two files show one picture that was only saved again or made smaller."""
    found = []
    for path in (a, b):
        with Image.open(path) as image:
            found.append(eight_bits(ImageOps.exif_transpose(image)).convert("RGB"))
    wide = min(1080, *(image.width for image in found))
    high = [round(wide * image.height / image.width) for image in found]
    if abs(high[0] - high[1]) > max(2, high[0] // 100):
        return False
    squares = max(1, wide // SQUARE), max(1, high[0] // SQUARE)
    one, two = (
        image.resize((wide, high[0]), Image.Resampling.BOX)
        .resize(squares, Image.Resampling.BOX)
        .tobytes()
        for image in found
    )
    return max(abs(x - y) for x, y in zip(one, two)) <= STEADY


def same_design(one, two, near=False):
    """Compare two pictures in one shape, place by place: same, alike or other.

    `near` says that their fingerprints match. Those don't see a change of color.
    """
    if _shared(one, two) < DESIGN["colors"]:
        return "other"
    high = max(4, round(TILES * one[0].height / one[0].width))
    a, b = (p[0].resize((TILES, high), Image.Resampling.BOX) for p in (one, two))
    gray = _alike(a.convert("L").tobytes(), b.convert("L").tobytes())
    if gray is not None and gray < DESIGN["pattern"]:
        return "other"
    a, b = a.tobytes(), b.tobytes()
    kept = sum(
        max(abs(a[at + n] - b[at + n]) for n in range(3)) <= CLOSE
        for at in range(0, len(a), 3)
    ) / (TILES * high)
    if near and kept >= COPY:
        return "same"
    return "alike" if kept >= DESIGN["tiles"] else "other"


def other_size(one, two):
    """If one picture looks like the other in another shape. None for perhaps.

    It can't tell one picture in two sizes from two ads made with one template.
    """
    if _shared(one, two) < SIZES["colors"]:
        return False
    pattern = _found(one, two)
    if pattern < SIZES["perhaps"]:
        return False
    return True if pattern >= SIZES["pattern"] else None
