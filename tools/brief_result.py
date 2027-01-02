"""Read a chosen brief or review the exact ad version and days it led to."""

import argparse
import json
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.creative_signal.brief_results import result, withdraw
from src.creative_signal.operations import speak_utf8


def main():
    speak_utf8()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("brief", help="A chosen brief such as brief-001")
    parser.add_argument(
        "--ad", help="The version the person identified, such as ad-003-v1"
    )
    parser.add_argument("--from", dest="first", help="First full day, YYYY-MM-DD")
    parser.add_argument(
        "--preview-code", help="The code for the exact numbers shown in the preview"
    )
    parser.add_argument("--to", dest="last", help="Last full day, YYYY-MM-DD")
    parser.add_argument(
        "--confirm", action="store_true", help="Save after the person confirms"
    )
    parser.add_argument(
        "--correct", action="store_true", help="Check the same days after a correction"
    )
    parser.add_argument(
        "--withdraw",
        metavar="REASON",
        help="Take a saved result back, such as one for the wrong ad",
    )
    given = vars(parser.parse_args())
    reason = given.pop("withdraw")
    try:
        if reason is None:
            reply = result(**given)
        else:
            if given["ad"] or given["first"] or given["last"] or given["correct"]:
                raise ValueError("Use --withdraw without --ad, dates or --correct.")
            reply = withdraw(
                given["workspace"],
                given["brief"],
                reason,
                confirm=given["confirm"],
                preview_code=given["preview_code"],
            )
    except (OSError, KeyError, TypeError, UnicodeError, json.JSONDecodeError):
        parser.error(
            "Check the private workspace, its saved results and file permissions."
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(reply, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
