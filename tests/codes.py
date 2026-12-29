"""Put the code of each ad into made-up labels, as an assistant copies it from the list."""

import json
from pathlib import Path

from full_reading import fill

from src.creative_signal.assistant_labels import code_of
from src.creative_signal.contracts import read
from src.creative_signal.new_ads import Drafts, unit


def units(workspace):
    """Each loaded and each new ad as the kit has it now."""
    brand, batch = read(Path(workspace) / "brand.json"), {"units": []}
    if (path := Path(workspace) / "ads/batch.json").exists():
        batch = read(path)
    fresh = [unit(new, brand) for new in Drafts(workspace).saved()]
    return {u["revision_id"]: u for u in [*batch["units"], *fresh]}


def codes(workspace):
    """The code that each of them has now."""
    return {name: code_of(one) for name, one in units(workspace).items()}


def add(workspace, path, labels=None, whole=True):
    """Write labels to a file with the codes of today, and give its path.

    With `whole`, a label file from before 1.7.0 also says what was looked at.
    """
    path, now = Path(path), units(workspace)
    labels = json.loads(path.read_text("utf8")) if labels is None else labels
    for name, one in labels.items():
        if isinstance(one, dict):
            one["code"] = code_of(now[name]) if name in now else "0"
            if whole and name in now:
                fill(one, now[name])
    path.write_text(json.dumps(labels), encoding="utf8")
    return path
