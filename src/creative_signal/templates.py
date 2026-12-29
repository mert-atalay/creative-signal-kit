"""Look for a repeated layout on different artwork, without trying to read the type."""

from PIL import Image, ImageChops

from .shapes import SHAPE

SIDE = 128  # Measure placement in fractions of the page, independent of resolution.
INK = [int(delta > 32) for delta in range(256)]  # Ignore small compression changes.


def _details(image):
    """Find lines of type, marks or buttons enclosed by flat background."""
    # Compare each pixel to its own row's margin. This ignores the actual panel
    # colour. A change in any channel counts, even at equal brightness.
    margin = image.crop((0, 0, 1, SIDE)).resize(image.size)
    red, green, blue = ImageChops.difference(image, margin).split()
    contrast = ImageChops.lighter(red, ImageChops.lighter(green, blue))
    pixels = contrast.point(INK).tobytes()
    rows = [pixels[i : i + SIDE] for i in range(0, len(pixels), SIDE)]

    # Blank rows separate the details. Skip specks, large fields of artwork and
    # anything touching a side, including full-width stripes of brand colour.
    details = []
    start = 0
    for end, row in enumerate(rows + [b""]):
        if row.count(1) >= 2:
            continue
        if 2 <= end - start <= SIDE // 4:
            block = rows[start:end]
            left = min(line.index(1) for line in block)
            right = max(line.rindex(1) for line in block)
            if left >= 2 and right < SIDE - 2 and right - left >= 7:
                # Keep the placement inside the band. A button on the right
                # can weigh as much as several words spread across the page.
                profile = tuple(
                    sum(line[x : x + 8].count(1) for line in block)
                    for x in range(0, SIDE, 8)
                )
                if sum(profile) >= 16:
                    details.append((start, end, profile))
        start = end + 1
    return details


def _depth(margin):
    """How far a solid corner colour extends along a side."""
    for depth, colour in enumerate(margin):
        if max(abs(x - y) for x, y in zip(colour, margin[0])) > 20:
            return depth
    return SIDE


def _axis(image):
    details = _details(image)
    panels = []
    if len(details) >= 2:
        # Two nearby lines need extra evidence: both margins must show the
        # same flat panel ending at the same height, with artwork beyond it.
        left = [image.getpixel((0, y)) for y in range(SIDE)]
        right = [image.getpixel((SIDE - 1, y)) for y in range(SIDE)]
        for step in (1, -1):
            end = _depth(left[::step])
            if 12 <= end <= SIDE // 2 and abs(end - _depth(right[::step])) <= 2:
                start, stop = (0, end) if step == 1 else (SIDE - end, SIDE)
                lines = [
                    detail
                    for detail in details
                    if start < detail[0]
                    and detail[1] < stop
                    and sum(value > 0 for value in detail[2]) >= 5
                ]
                if len(lines) >= 2:
                    panels.append((step * end, lines))
    return details, panels


def _extent(profile):
    """Ignore scattered background pixels in the same colour as a panel."""
    low = max(profile) * 0.45
    dense = [i for i, count in enumerate(profile) if count >= low]
    return dense[0], dense[-1] + 1


def _insets(image):
    """Locate flat inset panels with multiple lines of contrasting strokes.

    Measure the panel inside the photo, independently of the canvas margins.
    Return geometry only. Hue, words and the underlying photo can all vary.
    """
    flat = image.point([v // 16 for v in range(256)] * 3)
    panels = []
    for area, colour in flat.getcolors(SIDE * SIDE):
        if area < SIDE * SIDE * 0.09:
            continue
        mask = ImageChops.difference(flat, Image.new("RGB", flat.size, colour))
        r, g, b = mask.split()
        mask = ImageChops.lighter(r, ImageChops.lighter(g, b))
        mask = mask.point([int(level <= 1) for level in range(256)])
        raw = mask.tobytes()
        rows = [raw[k : k + SIDE] for k in range(0, len(raw), SIDE)]
        y, end = _extent([sum(line) for line in rows])
        x, edge = _extent([sum(line) for line in zip(*rows)])
        w, h = edge - x, end - y
        if min(w, h) < 14 or w * h > SIDE * SIDE * 0.85 or (x == 0 and edge == SIDE):
            continue
        ink = [row[x + 2 : edge - 2] for row in rows[y + 1 : end - 1]]
        if sum(map(sum, ink)) < 0.48 * (w - 4) * (h - 2):
            continue
        # Repeated light/dark transitions across at least two separate rows
        # of type rule out solid bars, a lone line and most isolated marks.
        strokes = [line.count(b"\x01\x00") >= 4 for line in ink]
        groups = [
            i for i, v in enumerate(strokes) if v and (not i or not strokes[i - 1])
        ]
        if len(groups) >= 2 and groups[-1] - groups[0] >= 5 and sum(strokes) >= 5:
            panels.append((x, y, edge, end, y + groups[0], y + groups[-1]))
    return panels


def layout_signature(image):
    """Cache placement along both axes. A design can have side panels too."""
    small = image.convert("RGB").resize((SIDE, SIDE), Image.Resampling.BOX)
    across = _axis(small)
    down = _axis(small.transpose(Image.Transpose.TRANSPOSE))
    return image.width / image.height, across, down, _insets(small)


def _aligned(first, second, minimum=0.70):
    """Allow a line to change length while keeping its position and visual weight."""
    top, bottom, ink = first
    start, end, other = second
    if abs(top - start) > 2 or abs(bottom - end) > 2:
        return False
    shared = sum(map(min, ink, other))
    return 2 * shared >= minimum * (sum(ink) + sum(other))


def one_canvas(first, second):
    """If two pictures have nearly the same shape, so that places can be compared."""
    return max(first, second) <= (1 + SHAPE) * min(first, second)


def readable(signature):
    """If there is a line of type or a panel to compare. A plain photo has neither."""
    return any((signature[1][0], signature[2][0], signature[3]))


def matches(a, b):
    """Require two separate matching details. A single logo is too little."""
    if not a or not b or not one_canvas(a[0], b[0]):
        return False
    for one in a[3]:
        for other in b[3]:
            if max(abs(x - y) for x, y in zip(one, other)) <= 5:
                return True
    for (first, panels), (second, others) in zip(a[1:3], b[1:3]):
        shared = [(x, y) for x in first for y in second if _aligned(x, y)]
        for one, two in shared:
            for far, other in shared:
                if min(far[0] - one[1], other[0] - two[1]) >= SIDE * 0.20:
                    return True
        for boundary, lines in panels:
            for edge, titles in others:
                if abs(boundary - edge) <= 2 and len(lines) == len(titles):
                    if all(_aligned(x, y, 0.60) for x, y in zip(lines, titles)):
                        return True
    return False


def same_template(one, two):
    """Compare two PIL images for layout evidence only."""
    return matches(layout_signature(one), layout_signature(two))
