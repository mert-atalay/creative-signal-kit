"""Put the code of each ad into made-up labels, as an assistant copies it from the list."""

import json
from pathlib import Path

from src.creative_signal.assistant_labels import code_of
from src.creative_signal.contracts import read
from src.creative_signal.new_ads import Drafts, unit


def codes(workspace):
    """The code that each loaded and each new ad has now."""
    brand, batch = read(Path(workspace) / "brand.json"), {"units": []}
    if (path := Path(workspace) / "ads/batch.json").exists():
        batch = read(path)
    fresh = [unit(new, brand) for new in Drafts(workspace).saved()]
    return {u["revision_id"]: code_of(u) for u in [*batch["units"], *fresh]}


def add(workspace, path, labels=None):
    """Write labels to a file with the codes of today, and give its path."""
    path, now = Path(path), codes(workspace)
    labels = json.loads(path.read_text("utf8")) if labels is None else labels
    for name, one in labels.items():
        if isinstance(one, dict):
            one["code"] = now.get(name, "0")
    path.write_text(json.dumps(labels), encoding="utf8")
    return path
