"""Find one photo in two pictures, also if it was cut, mirrored or got other words.

A fingerprint of the whole picture misses that, and an old photo in a new design is how
many ads get a second life. So the kit looks for most of one picture inside the other.
What it finds is only a reason to look at both ads. It never says that they are alike,
and no count of different pictures uses it.

A picture is kept as where it gets lighter and where darker from left to right. Small
steps say nothing, so an empty wall or a white background matches nothing.
"""

from heapq import nlargest

from PIL import Image, ImageOps

from .shapes import eight_bits

VERSION = "photo-v1"  # Change this when the same two pictures can get another answer.
WIDE = 96  # The width that every picture gets first.
ROUGH, FINE = 8, 16  # Squares in a row. The first is for a quick look at every place.
WEAK = 3  # Of 127. A smaller step can come from saving the picture again.
# How often the steps change along a row. Photos have about 90 to 330 of these changes.
# A plain picture, a soft light or one simple shape has fewer, and matches nothing. Up to
# MANY of them, two pictures have to share more: up to FEW more if there were none at all.
ENOUGH, MANY, FEW = 60, 160, 0.3
# The whole picture, its middle, and what is left without words at the bottom or the top,
# each with what it has to share. A part has more places to fit by chance. Measured on 36
# pictures of ads and 105 photos: 94 of 100 changed copies are over the line, and 3 of
# 9,837 pairs of different pictures.
PARTS = (
    ((0, 0, 1, 1), 0.51),
    ((0.125, 0.125, 0.875, 0.875), 0.51),
    ((0, 0, 1, 0.65), 0.56),
    ((0, 0.35, 1, 1), 0.56),
)
SIZES, GAP = (1, 0.88, 0.76, 0.64, 0.54), 0.08
SMALLEST = 0.45  # A smaller part of a picture isn’t what people recognize it by.
# What a place needs at the quick look and at the first close look to go on.
WORTH, CLOSER, PLACES = 0.48, 0.33, 2
# A light in the middle looks the same upside down, and it is in many pictures. So a place
# only counts if the picture fits much better the right way up.
UPRIGHT = 0.15


def _steps(image, n, box=None):
    """Where it gets lighter and where darker from left to right, and how many steps.

    Each byte of a number holds one square, so one subtraction compares all at once.
    """
    data = image.resize((n + 1, n), Image.Resampling.BOX, box=box).tobytes()
    one, two = int.from_bytes(data[:-1]), int.from_bytes(data[1:])
    high, weak, rows = MASKS[n]
    lighter = ((two | high) - one - weak) & rows
    darker = ((one | high) - two - weak) & rows
    return lighter, darker, (lighter | darker).bit_count()


def _mask(n):
    size = n * (n + 1) - 1
    high, weak = int.from_bytes(b"\x80" * size), int.from_bytes(bytes([WEAK]) * size)
    # The step from the end of one row to the start of the next says nothing.
    rows = bytes(0 if at % (n + 1) == n else 0x80 for at in range(size))
    return high, weak, int.from_bytes(rows)


MASKS = {n: _mask(n) for n in (ROUGH, FINE)}


def _share(one, two):
    """How many of all their steps both have at the same place, from 0 to 1."""
    lit, dark, many = one
    light, shade, more = two
    every = many + more - ((lit | dark) & (light | shade)).bit_count()
    return ((lit & light) | (dark & shade)).bit_count() / every if every else 0


def _changes(steps):
    """How much is going on in a picture, as how often its steps change along a row."""
    rows = MASKS[FINE][2]
    return sum(((one ^ one >> 8) & rows).bit_count() for one in steps[:2])


def _flipped(steps, n):
    """The same steps upside down."""
    size, row = n * (n + 1), n + 1
    turned = []
    for number in steps[:2]:
        data = number.to_bytes(size - 1) + b"\0"
        data = b"".join(data[at : at + row] for at in range(size - row, -1, -row))
        turned.append(int.from_bytes(data[:-1]))
    return *turned, steps[2]


class Photo:
    """One picture with what the search needs of it. Each part is worked out once."""

    def __init__(self, image):
        high = min(4 * WIDE, max(24, round(WIDE * image.height / image.width)))
        small = eight_bits(image).convert("L").resize((WIDE, high), Image.Resampling.BOX)
        self.image = small.point([value // 2 for value in range(256)])
        self.parts, self.places = [], {}
        for image in (self.image, ImageOps.mirror(self.image)):
            for (left, top, right, end), least in PARTS:
                box = left * WIDE, top * high, right * WIDE, end * high
                close = _steps(image, FINE, box)
                if _changes(close) >= ENOUGH:
                    shape = (right - left) * WIDE / ((end - top) * high)
                    self.parts.append((shape, _steps(image, ROUGH, box), close, least))

    def near(self, shape):
        """Every place where a picture of this shape could be, with its rough steps."""
        key = round(shape, 2)
        if key not in self.places:
            self.places[key] = [
                (_steps(self.image, ROUGH, box), box) for box in self._boxes(shape)
            ]
        return self.places[key]

    def _boxes(self, shape):
        wide, high = self.image.size
        full = min(wide, high * shape)
        for size in SIZES:
            w, h = full * size, full * size / shape
            for x in _along(wide - w):
                for y in _along(high - h):
                    yield x, y, min(wide, x + w), min(high, y + h)


def _along(free):
    """Places from one end to the other, a fixed gap apart, and always the last one."""
    gap = GAP * WIDE
    found = [n * gap for n in range(int(free / gap + 1e-6) + 1)]
    return [*found, free] if free - found[-1] > gap / 4 else found


def _closer(mine, photo, box, shape, best):
    """Move and resize a place as long as it fits better. It gives the share and the steps."""
    wide, high = photo.image.size
    least = SMALLEST * min(wide, high * shape)
    found = _steps(photo.image, FINE, box)
    for size in (0.05 * wide, 0.025 * wide):
        better = True
        while better:
            better = False
            for left, top, right in (
                (size, 0, size),
                (-size, 0, -size),
                (0, size, 0),
                (0, -size, 0),
                (-size / 2, -size / 2 / shape, size / 2),
                (size / 2, size / 2 / shape, -size / 2),
            ):
                x, y, end = box[0] + left, box[1] + top, box[2] + right
                down = y + (end - x) / shape
                if min(x, y) < -0.01 or end > wide + 0.01 or down > high + 0.01:
                    continue
                if end - x < least:
                    continue
                place = max(0, x), max(0, y), min(wide, end), min(high, down)
                steps = _steps(photo.image, FINE, place)
                share = _share(mine, steps)
                if share > best:
                    best, box, found, better = share, place, steps, True
    return best, found


def _inside(one, other):
    """The most that a part of one picture has over what it needs, somewhere in the other."""
    best = -1
    for shape, rough, close, least in one.parts:
        found = ((_share(rough, steps), box) for steps, box in other.near(shape))
        looks = nlargest(
            PLACES,
            (
                (_share(close, _steps(other.image, FINE, box)), box)
                for share, box in found
                if share >= WORTH
            ),
        )
        for share, box in looks:
            if share < CLOSER:
                continue
            share, place = _closer(close, other, box, shape, share)
            if share - _share(_flipped(close, FINE), place) >= UPRIGHT:
                busy = min(_changes(close), _changes(place))
                need = least + FEW * max(0, 1 - busy / MANY)
                best = max(best, share - need)
    return best


def over(one, other):
    """How far two pictures are over the line, or under it if the number is negative."""
    return max(_inside(one, other), _inside(other, one))


def same_photo(one, other):
    """If most of one picture seems to be in the other. It’s a hint and no proof."""
    return over(one, other) >= 0
