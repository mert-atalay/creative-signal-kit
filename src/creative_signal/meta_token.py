"""The person's own Meta token. It stays in one private file outside the kit.

Nothing here prints the token or puts it in a message.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

NOTE = """\
# Paste your Meta access token on the empty line at the end, then save and close.
# Only the kit on this computer reads this file. It sends the token to Meta only.
# Don't paste the token in a chat, and don't share this file.

"""


def place():
    """Where the token is kept. CREATIVE_SIGNAL_HOME can point somewhere else."""
    home = os.environ.get("CREATIVE_SIGNAL_HOME")
    return Path(home or Path.home() / ".creative-signal") / "meta-token.txt"


def prepare():
    """Make the file if it isn't there, and let only this person read it."""
    path = place()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.exists():
        with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600), "w") as file:
            file.write(NOTE)
    if os.name != "nt":
        path.parent.chmod(0o700)
        path.chmod(0o600)
    return path


def show(path):
    """Open the file in a plain text editor to paste into. Say if that worked."""
    if sys.platform == "darwin":
        words = ["open", "-t", str(path)]
    else:
        words = ["notepad" if os.name == "nt" else "xdg-open", str(path)]
    quiet = subprocess.DEVNULL
    try:
        # Never stop the editor. Someone may be pasting in it.
        editor = subprocess.Popen(
            words, stdin=quiet, stdout=quiet, stderr=quiet, start_new_session=True
        )
        return editor.wait(timeout=2) == 0
    except subprocess.TimeoutExpired:
        return True
    except OSError:
        return False


def find():
    """The token, "" if there is none yet, or None if the file holds something else."""
    text = os.environ.get("META_ACCESS_TOKEN", "")
    if not text.strip():
        data = prepare().read_bytes()[:100_000]
        wide = data.startswith((b"\xff\xfe", b"\xfe\xff"))
        text = data.decode("utf-16" if wide else "utf-8-sig", errors="replace")
    lines = [line.strip().strip("\"'") for line in text.splitlines()]
    lines = [line for line in lines if line and not line.startswith("#")]
    if not lines:
        return ""
    good = len(lines) == 1 and re.fullmatch(r"[A-Za-z0-9_|.-]{20,1000}", lines[0])
    return lines[0] if good else None
