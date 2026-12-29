"""When two pictures count as one. My ads, the commands and the briefs all use this.

ads_numbers.js works out the same in the browser, for the days and ads someone chooses.
tests/cases/look_alike.json holds the cases that both have to answer in the same way.
"""

# Change this when the same pictures can get another answer.
VERSION = "look-alike-2"
# The same photo with another place name on it differs by about 5 of 64 steps, and
# another photo in the same template by 11 or more.
NEAR = 8
# A plain picture has almost no steps from dark to light. Two of them with half of NEAR
# or less are always near each other, whatever they show. So their steps say nothing.
PLAIN = NEAR // 2


def plain(steps):
    """If the steps of a picture say nothing about it, as for one flat color."""
    lit = int(steps, 16).bit_count()
    return min(lit, 64 - lit) <= PLAIN


def mark(part):
    """What to know a picture by. For a video or a plain picture that is its file."""
    steps = part.get("dhash64")
    return steps if steps and not plain(steps) else part["sha256"]


def near(one, other):
    """If two marks belong to nearly the same picture, or to the same file."""
    if one == other:
        return True
    return len(one) == len(other) == 16 and _apart(one, other) <= NEAR


def _apart(one, other):
    """How many of the 64 steps differ."""
    return 0 if one == other else (int(one, 16) ^ int(other, 16)).bit_count()


def families(marks):
    """Which marks belong together, as the first mark of each one's family.

    In a family, every two marks are near each other. So a row of small steps never ties
    two different pictures together. The mark with the most marks near it starts, the
    closest ones join it, and letters decide the rest. So neither the order nor the spend
    of the ads can change the answer.
    """
    left, first = dict.fromkeys(sorted(set(marks))), {}
    close = {one: {two for two in left if near(one, two)} for one in left}
    while left:
        start = max(left, key=lambda one: len(close[one]))
        members = []
        for one in sorted(close[start], key=lambda m: (_apart(start, m), m)):
            if all(two in close[one] for two in members):
                members.append(one)
                first[one] = start
        for one in members:
            del left[one]
        for one in left:
            close[one].difference_update(members)
    return first


def edges(marks, first):
    """Every two marks that are near each other, but in two families."""
    marks = sorted(set(marks))
    return [
        (one, two)
        for n, one in enumerate(marks)
        for two in marks[n + 1 :]
        if first[one] != first[two] and near(one, two)
    ]
