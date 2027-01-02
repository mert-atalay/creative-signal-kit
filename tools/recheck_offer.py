"""Read one loaded still again, or check a proposed replacement without saving it."""

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.creative_signal import ad_groups, ad_import, assistant_labels, offer_reread
from src.creative_signal.ad_store import Store, built, verified
from src.creative_signal.contracts import read
from src.creative_signal.gemini import _mime
from src.creative_signal.operations import speak_utf8
from src.creative_signal.review import check, validate_inventory
from src.creative_signal.workspace import load_workspace


def recheck(workspace, ad, reply=None):
    """Use current store records, the original file and the normal assistant importer."""
    brand, tax, *_ = load_workspace(workspace)
    store = Store(workspace)
    state = store.load()
    loaded = built(state, brand, ad_import._here(state), taxonomy=tax["version"])
    check(loaded.batch, "Load the ad first.")
    _, units, _ = validate_inventory(brand, tax, loaded.batch)
    unit = next((u for u in units if u["revision_id"] == ad), None)
    check(
        unit and unit["vision"] and "offer_type" in unit["vision"]["axes"],
        "Choose an exact revision with an existing offer reading.",
    )
    check(
        unit["format"] == "static" and unit["checks"]["rights"] == "documented",
        "Choose one complete still with documented rights.",
    )
    version = next(v for a in loaded.ads for v in a["versions"] if v["name"] == ad)
    part = version["parts"][0]
    path = store.media / part["file"]
    check(path.parent == store.media, "Use the original file in the media folder.")
    raw = verified(store.media, part)
    _mime(raw, unit["parts"][0])
    result = dict(ad=ad, network=False, saved=False, approval=False)
    if reply is None:
        packet = offer_reread.inventory(unit, raw)
        return dict(
            result,
            original=str(path),
            inventory=packet,
            schema=offer_reread.schema(),
            then="Open the original. Give the reader only that still, inventory "
            "and schema. Check its JSON locally with --reply FILE.",
        )

    candidate = offer_reread.translate(unit, read(reply), raw)
    prior = unit["vision"]
    reading = {k: deepcopy(prior[k]) for k in assistant_labels.PARTS if k in prior}
    reading["code"] = assistant_labels.reread_code(unit)
    reading["axes"]["offer_type"] = candidate["tag"]
    reading["evidence"] = candidate["evidence"]
    draft = {ad: reading}
    # save_labels constructs a new in-memory batch. Do not call the workspace writer.
    updated, _ = assistant_labels.save_labels(
        brand,
        tax,
        loaded.batch,
        [path],
        [draft],
        "reread",
        locale=prior["locale"],
        replace=True,
        fields=ad_import.ASKED_OF_EACH,
    )
    revised = next(u for u in updated["units"] if u["revision_id"] == ad)
    minimum = brand["policy"]["minimum_confidence"]
    before = ad_groups.labels(unit, minimum)
    after = ad_groups.labels(revised, minimum)
    old = before.pop("offer_type")
    new = after.pop("offer_type")
    result.update(before=old, after=new, original_reading=prior)
    if before != after:
        return dict(
            result,
            then="Other label checks would change. Keep the original "
            "and review all labels on this ad.",
        )
    return dict(
        result,
        draft=draft,
        locale=prior["locale"],
        then="Review the original and both readings. Keep the original reading "
        "privately. Only to replace this revision, save the draft object "
        "alone and use save-labels --replace --labels FILE --assistant NAME "
        "with the listed --locale. Unresolved terms still do not count.",
    )


def main():
    speak_utf8()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--ad", required=True)
    parser.add_argument("--reply", type=Path)
    args = parser.parse_args()
    try:
        result = recheck(args.workspace, args.ad, args.reply)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    except ValueError as error:
        parser.exit(1, f"Cannot check this reading. {error}\n")
    except (OSError, KeyError, TypeError, RecursionError, StopIteration):
        parser.exit(1, "Check the workspace, original still and reply file.\n")


if __name__ == "__main__":
    main()
