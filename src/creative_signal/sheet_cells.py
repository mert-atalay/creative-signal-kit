"""Texts in the files that people open in a spreadsheet.

A spreadsheet runs a cell that starts like a formula. The kit puts an apostrophe before
such a text, and takes it off again when it reads a file that it wrote itself.
"""

import hashlib
import json
import re

MARK = "'"
MARKED = "m-"  # How the key of a row in to-fix.csv starts, if its cells have marks.
_RISKY = re.compile(r"[\s']*[=+\-@＝＋－＠]")


def mark(text):
    """The text as a cell. A spreadsheet shows it and runs nothing."""
    return MARK + text if _RISKY.match(text) else text


def known(ident, title, cell):
    """What the kit remembers of a cell it marked: the ad, the column and the text."""
    text = json.dumps([str(ident), title, cell.strip()])
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def unmark(cell):
    """The text of a cell that `mark` made. Others stay as they are."""
    rest = cell.removeprefix(MARK)
    return rest if rest != cell and _RISKY.match(rest) else cell
