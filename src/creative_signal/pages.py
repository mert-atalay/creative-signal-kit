"""The pages in a workspace, built together so their links and settings match."""

import os
import re
import shlex
import shutil
import sys
from hashlib import sha256
from itertools import count
from pathlib import Path
from urllib.parse import quote

from .brief_html import render_brief
from .campaign import campaign_form
from .contracts import ROOT
from .review import check
from .workspace import load_workspace
from .workspace_html import render_workspace

MADE = "<!-- Written by Creative Signal Kit "
KEPT = "earlier-pages"


def shown(folder):
    """The folder in a sentence. Inside the kit folder, the short way to say it."""
    folder = Path(folder).resolve()
    if folder.is_relative_to(ROOT):
        folder = folder.relative_to(ROOT)
    return folder.as_posix()


def typed(folder):
    """The folder as a person types it in a command that runs in the kit folder."""
    text = shown(folder)
    if re.fullmatch(r"[\w./:-]+", text):
        return text
    return f'"{text}"' if os.name == "nt" else shlex.quote(text)


def workspace_pages(folder, *settings, **state):
    brand, tax, cfg, brief, _ = settings
    results = ROOT / "examples/import.html"
    return {
        "index.html": render_workspace(typed(folder), *settings, **state),
        "brief.html": render_brief(brand, cfg, brief),
        "campaign.html": campaign_form(brand, tax, brief, folder=typed(folder)),
        "import.html": results.read_text(encoding="utf8"),
    }


def _state(folder, settings):
    from .learning import label_count, paths

    try:
        files = paths(folder)
        # The inbox takes a file only with a list of the ads it belongs to.
        inbox = shown(files.inbox) if files.inventory else None
    except ValueError:  # A file of the history is missing. Learn sync says which.
        inbox = None
    from .ad_import import counts

    ads = counts(folder, *settings[:2])
    return dict(
        ads=ads,
        labels=label_count(folder, *settings[:2]) or ads,
        learned=(Path(folder) / "learning/index.html").is_file(),
        inbox=inbox,
    )


def _mark(text):
    """A fingerprint of the words. Line ends differ between computers."""
    return sha256("".join(text.split()).encode()).hexdigest()


def signed(pages):
    """End each page with its fingerprint, so a changed page can be told apart."""
    return {name: f"{text}\n{MADE}{_mark(text)} -->\n" for name, text in pages.items()}


def _untouched(path):
    try:
        text, made, mark = path.read_text(encoding="utf8").rpartition(MADE)
    except UnicodeDecodeError:
        return False
    return bool(made) and mark.split() == [_mark(text), "-->"]


def _keep(path):
    """Set a page aside that the kit didn't write or that someone has changed."""
    if path.is_symlink() or not path.is_file() or _untouched(path):
        return
    folder = path.parent / KEPT
    check(not folder.is_symlink(), f"{KEPT} has to be an ordinary folder.")
    folder.mkdir(exist_ok=True, mode=0o700)
    names = (f"{path.stem}{f'-{n}' * (n > 1)}{path.suffix}" for n in count(1))
    copy = next(folder / name for name in names if not (folder / name).exists())
    shutil.copy2(path, copy)
    print(f"{path.name} is new. Your earlier page is in {shown(copy)}", file=sys.stderr)


def rebuild(folder):
    """Write the pages again after a change. Leave every other file as it is."""
    from .learning import write_current

    folder = Path(folder)
    settings = load_workspace(folder)
    pages = signed(workspace_pages(folder, *settings, **_state(folder, settings)))
    for name, text in pages.items():
        _keep(folder / name)
        write_current(folder / name, text)
    return list(pages)


def _way_back(folder, target):
    folder, target = Path(folder).resolve(), Path(target).resolve()
    try:
        return quote(Path(os.path.relpath(folder, target.parent)).as_posix()) + "/"
    except ValueError:  # Another drive on Windows.
        return folder.as_uri() + "/"


# A copy of a page can be kept somewhere else. Its links lead back to the workspace,
# so the pages there are brought up to date first.


def start_page_copy(folder, target):
    rebuild(folder)
    settings = load_workspace(folder)
    return render_workspace(
        typed(folder),
        *settings,
        base=_way_back(folder, target),
        **_state(folder, settings),
    )


def two_ad_form_copy(folder, target):
    rebuild(folder)
    brand, tax, _, brief, _ = load_workspace(folder)
    results = _way_back(folder, target) + "import.html"
    return campaign_form(brand, tax, brief, folder=typed(folder), results=results)
