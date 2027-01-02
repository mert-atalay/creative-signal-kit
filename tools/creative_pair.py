"""Read two PNG ads with an assistant or request a separate model opinion."""

import argparse
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.creative_signal import creative_pair, gemini
from src.creative_signal.operations import speak_utf8
from tools import review_offers


def _post(reader, body):
    if reader == "gemini":
        return gemini._post(creative_pair.MODEL, body)
    return review_offers._post(body)


def review(
    folder,
    left,
    right,
    *,
    permission=False,
    reader="assistant",
    assessment=None,
    allow_upload=False,
    confirm=None,
    opening_only=False,
    opening=None,
    second_opening=None,
    testing=None,
    sound="muted",
    scope="unknown",
    basis="asset_only",
):
    return creative_pair.run(
        folder,
        left,
        right,
        permission=permission,
        reader=reader,
        assessment=assessment,
        allow_upload=allow_upload,
        confirm=confirm,
        post=_post,
        opening_only=opening_only,
        opening=opening,
        second_opening=second_opening,
        testing=testing,
        sound=sound,
        scope=scope,
        basis=basis,
    )


def main():
    speak_utf8()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("folder", type=Path)
    parser.add_argument("left")
    parser.add_argument("right")
    parser.add_argument("--permission", required=True, choices=("yes", "no"))
    parser.add_argument(
        "--reader",
        choices=("assistant", "gemini", "decision", "judge"),
        default="assistant",
    )
    parser.add_argument("--assessment", type=Path)
    parser.add_argument(
        "--opening-only",
        action="store_true",
        help="Prepare a blind local form without post copy or prior judgments",
    )
    parser.add_argument(
        "--opening", type=Path, help="Read the completed opening form locally"
    )
    parser.add_argument(
        "--second-opening", type=Path, help="An independent opening form, if any"
    )
    parser.add_argument("--testing", choices=("headline", "text", "button", "picture"))
    parser.add_argument(
        "--scope",
        choices=("unknown", "disjoint", "overlap"),
        default="unknown",
        help="Only name a market relationship if confirmed",
    )
    parser.add_argument("--sound", choices=("muted", "on"), default="muted")
    parser.add_argument(
        "--basis",
        choices=("asset_only", "placement_preview"),
        default="asset_only",
        help="Use placement_preview only for two matched rendered previews",
    )
    parser.add_argument("--allow-upload", action="store_true")
    parser.add_argument("--confirm")
    args = parser.parse_args()
    try:
        args.permission = args.permission == "yes"
        if args.assessment:
            args.assessment = gemini._parse(args.assessment.read_bytes())
        for k in ("opening", "second_opening"):
            file = getattr(args, k)
            if file is not None:
                if (
                    file.is_symlink()
                    or not file.is_file()
                    or file.stat().st_size > 65536
                ):
                    raise ValueError("Choose a small local opening form.")
                record = gemini._parse(file.read_bytes())
                if not isinstance(record, dict):
                    raise ValueError("Use one filled form per opening file.")
                setattr(args, k, record)
        value = review(**vars(args))
        print(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2))
    except (ValueError, OSError, TypeError, RecursionError, UnicodeError) as exc:
        parser.error(
            str(exc) if type(exc) is ValueError else "Check the folder and assessment."
        )


if __name__ == "__main__":
    main()
