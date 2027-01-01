"""Save the labels an assistant made for several ads. No network access.

The assistant looks at the files itself. First the kit lists them with the words and
the allowed choices. Then it checks the answer and binds it to those exact files.
"""

import json
import re
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import file_digest, sha256
from pathlib import Path

from .chat_labels import unclear
from .contracts import DISPLAY_LABELS, NOT_SORTED, schemas, vocab
from .evidence_basis import card_digest
from .intake import now
from .offers import offer
from .provider import INSPECTED, OFFER_GUIDE, field_guide, guidance
from .review import check, faults, ts, validate_inventory, verify_unit
from .vision_audit import (
    ABSTENTIONS,
    WRITTEN,
    audit_unit,
    not_checked,
    unquoted,
    written,
)

PROMPT_VERSION = "assistant-v8"
PARTS = ("evidence", "axes", "segments", "inspection")
# Enough to fix a repeated mistake everywhere, without pages of the same line.
SHOWN = 5
SHAPE = {
    "name of the ad": {
        "code": "the code listed with this ad",
        "evidence": [
            {
                "id": "words",
                "source": "headline",
                "note": "“The exact words you go by”, and what they tell you. An ocr or"
                " speech note holds only the ad’s words. Up to 220 characters",
            },
            {
                "id": "look",
                "source": "pixels",
                "part": 1,
                "box": [0.1, 0.2, 0.8, 0.9],
                "note": "What you see there. The box is left, top, right, bottom",
            },
        ],
        "axes": {
            "angle": {
                "value": "one of the choices",
                "confidence": 0.9,
                "evidence_ids": ["words"],
            }
        },
        "segments": [
            {
                "part": 1,
                "tags": {
                    "subject": {
                        "value": "one of the choices",
                        "confidence": 0.9,
                        "evidence_ids": ["look"],
                    }
                },
            }
        ],
    }
}


# A made-up ad that says its offer in the text and again in the picture, as most do.
OFFERED = {
    "value": "one of the choices",
    "confidence": 0.9,
    "evidence_ids": ["words"],
    "offers_now": "yes",
    "condition": "for members",
    "full_sentence": "Save 20% on every class for members.",
    "source_kind": "text",
    "ending": "complete",
    "not_terms": ["A Sunday at the wheel", "20% OFF FOR MEMBERS", "Book now"],
    "amounts": [{"role": "saving", "evidence_id": "words", "quote": "20%"}],
}
# What to write under inspection, one row for each picture and for each video's sound.
INSPECTION = {
    "surface": {
        "picture": "What can be seen in this part.",
        "sound": "What can be heard in this video.",
    },
    "state": {
        "inspected": "You went through all of it yourself.",
        "partial": "You only saw or heard some of it, such as the stills of a video.",
        "unavailable": "You tried, and it couldn’t be opened or played.",
        "unknown": "Nobody looked or listened.",
    },
}
# What an entry in evidence can point to. The kit doesn't show the assistant where an ad
# leads, so "destination" isn't here.
SOURCES = {
    "pixels": "What you see in a picture or video. Give its part and a box. In a video,"
    " also start_ms and end_ms.",
    "ocr": "Words inside a picture or video. Give their part and a box. In a video, also"
    " start_ms and end_ms.",
    "headline": "The main headline has no part. For a headline from cards, supply"
    " its one-based part number and quote that card’s exact words.",
    "primary": "The text above the ad.",
    "platform_cta": "The button, listed here as cta.",
    "speech": "Spoken words in a video. Give their part, start_ms and end_ms.",
    "sound": "Music or another sound in a video. Give its part, start_ms and end_ms.",
    "sequence": "The order of the parts.",
}


# The source a label has to name. Without it the label waits for a person.
PROOF = {
    "headline": ["headline_tactic"],
    "pixels or ocr": ["asset_type", "visual_format"],
    "headline, primary, or anything in part 1": ["hook_tactic"],
    "the words or the picture, not only the button": [
        "messaging_theme",
        "need",
        "intended_audience",
        "angle",
        "benefit",
        "offer_type",
        "proof_type",
        "seasonality",
        "awareness_cue",
    ],
    "the words, the picture or the order of the parts": ["story_structure"],
    "headline, primary, ocr or speech": ["speaker_role"],
    "platform_cta, or words that ask for something": ["call_to_action"],
    "pixels, in segments": [
        "visible_cta with a button",
        "framing",
        "camera",
        "style",
        "action",
        "contrast",
        "setting",
        "brand_mark",
        "visual_device",
    ],
}


def code_of(unit):
    """A short code for the words and pictures of an ad. Labels for others don't fit."""
    said = [unit["copy"][key] for key in ("headline", "primary", "cta")]
    if unit["copy"].get("cards"):
        said.append(unit["copy"]["cards"])
    said.append([part["sha256"] for part in unit["parts"]])
    return sha256(json.dumps(said).encode()).hexdigest()[:8]


def reread_code(unit):
    """A replacement draft inherits other fields from this exact prior reading."""
    basis = [unit["revision_id"], unit["copy"], unit["parts"], unit.get("vision")]
    return "reread-" + sha256(json.dumps(basis, sort_keys=True).encode()).hexdigest()


def _by_content(media):
    """A batch knows its files by digest, never by name."""
    found = {}
    for path in map(Path, media):
        if not path.is_file():
            continue  # Then the ad says which file is missing.
        with path.open("rb") as file:
            found[file_digest(file, "sha256").hexdigest()] = path
    return found


def _barrier(unit, files, replace):
    """Why this ad can't take labels now, or None."""
    if unit["checks"]["rights"] == "restricted":
        return "Its rights are restricted. Don't open its files."
    if unit["vision"] and not replace:
        return "It has labels already. Add --replace to write new ones."
    gone = [str(p["part"]) for p in unit["parts"] if p["sha256"] not in files]
    if gone:
        return (
            f"The file for part {', '.join(gone)} isn't in --media. It has to be the"
            " exact file in this batch."
        )
    return None


def _only(fields, lists, proof, guide):
    """The same list for only these fields, so that nobody labels what no page shows."""
    keep = lambda rows: {key: rows[key] for key in rows if key in fields}
    lists = {group: keep(rows) for group, rows in lists.items()}
    proof = {
        source: [key for key in keys if key in fields] for source, keys in proof.items()
    }
    proof = {source: keys for source, keys in proof.items() if keys}
    if guide:
        guide = {
            part: rows if part == "rules" else keep(rows)
            for part, rows in guide.items()
            if part != "version"
        }
    return lists, proof, guide


def how_sure(brand):
    """What to do with a doubt. A person sees an honest guess, but not an empty label."""
    level = f"{brand['policy']['minimum_confidence']:.0%}"
    return (
        "If something in the ad points to a choice but you aren't sure, give your best"
        f" answer with an honest confidence. Under {level} it stays out of that group."
        " Leave unresolved ties unclear. Keep using other supported tags. Judge"
        " who the ad speaks to by its words and by what people do in it, never by how"
        " someone looks. Leave out what nothing in the ad points to, and what doesn't"
        " apply. It is saved as unclear."
    )


EXACT = (
    "Copy the code of each ad into its labels. The customer question, the audience and"
    " the reason need the exact words of the ad in their note, in quotation marks, if"
    " they come from the headline or the text. What the picture shows needs no quote."
)


OFFER = (
    " For offer_type other than none, add the details next to its value. The form shows a"
    " made-up ad: its not_terms has the headline, the same offer again in the picture, and"
    " the button. Use the words of your ad." + OFFER_GUIDE
) + (
    " Copy every other line, also one that only says the same offer again, into not_terms."
    " If such a line says more, such as a minimum, a date or for whom it is, that part"
    " belongs into condition."
    " With two offers, label the one that the ad leads with and put the other’s lines in"
    " not_terms."
    " A sentence can be complete without a full stop. It is cut_off if, for example, the"
    " amount of a minimum is missing."
    " Use none for offer_type only after you looked for an offer everywhere. Its"
    " evidence_ids then name the headline, the text and the button, each quoted in full,"
    " in several notes if one is too short, and each whole picture as"
    " pixels or ocr with the box [0, 0, 1, 1]. Words that you skip with … don’t count as"
    " read. In a video, also name the whole picture"
    " and sound over its whole time. Otherwise use unclear." + INSPECTED
)


def instructions_for(fields, brand):
    """Keep the loaded-ad and check-ad instructions tied to the same choices."""
    offer = OFFER if fields is None or "offer_type" in fields else ""
    # check-ad passes the available choices. Smaller profiles have no access
    # or knowledge label, so never suggest the full strategy vocabulary there.
    if isinstance(fields, dict) and "benefit" in fields:
        if not {"access", "knowledge", "continuity"}.issubset(fields["benefit"]):
            fields = fields.keys() - {"benefit"}
    timing = (
        (
            " For evergreen, cite each complete copy field and the whole artwork of every part. "
            "Include the button, full clip intervals and sound. Record inspection for every surface, "
            "including silent clips. If any part is unverified use unclear."
        )
        if fields is None or "seasonality" in fields
        else ""
    )
    return f"{EXACT} {how_sure(brand)}{offer}{timing} {guidance(fields or ())}"


def _shape(lists):
    """The example answer, with labels that are on this list."""
    shape = deepcopy(SHAPE)
    (answer,) = shape.values()
    if "offer_type" in lists["axes"]:
        answer["axes"]["offer_type"] = deepcopy(OFFERED)
        answer["inspection"] = [{"surface": "picture", "part": 1, "state": "inspected"}]
    if not lists["frames"]:
        del answer["segments"]  # Nothing to say about a single part.
    elif "subject" not in lists["frames"]:
        tags = answer["segments"][0]["tags"]
        tags[next(iter(lists["frames"]))] = tags.pop("subject")
    return shape


def job(brand, tax, batch, media, *, replace=False, imported=False, fields=None):
    """List what to label. Leave out the brief and the results, which could sway it.

    `fields` keeps the list to what someone will look at.
    """
    _, units, _ = validate_inventory(brand, tax, batch)
    files = _by_content(media)
    # An ad nobody sorted yet has a place of its own. It's no answer to choose.
    brand = {
        **brand,
        "needs": {k: v for k, v in brand["needs"].items() if k != NOT_SORTED},
    }
    ads, left_out = [], {}
    for unit in units:
        name, reason = unit["revision_id"], _barrier(unit, files, replace)
        if reason:
            left_out[name] = reason
            continue
        ads.append(
            dict(
                ad=name,
                code=code_of(unit),
                files=[str(files[p["sha256"]]) for p in unit["parts"]],
                format=unit["format"],
                completeness=unit["completeness"],
                rights=unit["checks"]["rights"],
                **{k: unit["copy"][k] for k in ("headline", "primary", "cta")},
            )
        )
        if cards := unit["copy"].get("cards"):
            ads[-1]["cards"] = cards
        if unit["format"] == "video":
            ads[-1]["duration_ms"] = unit["parts"][0]["duration_ms"]
        elif any(p["media"] == "video" for p in unit["parts"]):
            ads[-1]["parts"] = [
                {k: p[k] for k in ("part", "media", "duration_ms") if p[k]}
                for p in unit["parts"]
            ]
    steps = []
    if any(ad.get("cards") for ad in ads):
        steps.append(
            "Read every exported headline in cards in file order. For no offer or evergreen,"
            " cite each nonempty card headline in full using source headline and its part number."
        )
    if any(ad["rights"] == "unknown" for ad in ads):
        steps.append(
            "Ask the person before you open files whose rights are unknown. Opening a"
            " file sends it to the company behind the assistant. If they have the rights"
            " to use it, "
            + (
                "run add-ads again with --permission yes, or answer per ad in its sheet."
                if imported
                else "set checks.rights to documented for that ad in the batch."
            )
            + " No page shows its picture without that."
        )
    lists, proof, guide = vocab(brand, tax), PROOF, field_guide(tax)
    if fields:
        lists, proof, guide = _only(fields, lists, proof, guide)
    requested = lists["axes"]
    if not guide:  # No built-in benefit definitions for a custom vocabulary.
        requested = requested.keys() - {"benefit"}
    steps.append(
        "Look at each ad's files and words. Write its labels to a JSON file in the shape"
        " under write. Give every label a confidence and the evidence that proof asks"
        " for. A note has up to 220 characters."
        f" {instructions_for(requested, brand)} The customer question matters most, because the groups"
        " and the checks compare ads by it."
        + (
            " In a video, each entry in segments needs start_ms and end_ms. One entry"
            " from 0 to its duration_ms is fine."
            if any(p["media"] == "video" for unit in units for p in unit["parts"])
            else ""
        )
        + " Then run this again with --labels FILE --assistant NAME"
        + ("." if imported else " --output FILE.")
        if ads
        else "There is nothing to label here. See left_out for the reasons."
    )
    return dict(
        network=False,
        saved=False,
        ads=len(units),
        labelled=sum(bool(unit["vision"]) for unit in units),
        to_label=ads,
        left_out=left_out,
        choices=lists,
        names={"need": brand["needs"]}
        | {field: brand[field] for field in DISPLAY_LABELS if brand.get(field)},
        sources=SOURCES,
        proof=proof,
        guide=guide,
        **(dict(inspection=INSPECTION) if "offer_type" in lists["axes"] else {}),
        write=_shape(lists),
        next=" ".join(steps),
    )


def _short(full):
    """The same contract, where whatever an assistant leaves out has a default."""
    short = deepcopy(full)
    short["properties"] = {key: short["properties"][key] for key in PARTS}
    short["required"] = ["evidence", "axes"]
    short["properties"]["segments"].pop("minItems", None)
    short["properties"]["evidence"]["items"]["required"] = ["id", "source", "note"]
    short["properties"]["segments"]["items"]["required"] = ["tags"]
    for group in (short["properties"]["axes"], short["$defs"]["visual"]):
        group["required"] = []
        for tag in group["properties"].values():
            tag["required"] = ["value"]
    return short


def _whole(unit):
    """One empty entry for each picture or clip, when nobody said a thing about them."""
    return [
        dict(part=p["part"], tags={})
        | (dict(start_ms=0, end_ms=p["duration_ms"]) if p["media"] == "video" else {})
        for p in unit["parts"]
    ]


def _complete(reply, unit, tax):
    """Fill in what was left out. Silence becomes unclear, never an answer."""
    only = 1 if len(unit["parts"]) == 1 else None
    time = dict(start_ms=None, end_ms=None)

    def tags(given, group):
        blank = dict(confidence=None, evidence_ids=[])
        return unclear(tax[group]) | {k: blank | tag for k, tag in given.items()}

    return dict(
        evidence=[
            dict(
                part=only
                if e["source"] in ("pixels", "ocr", "speech", "sound")
                else None,
                box=None,
                **time,
            )
            | e
            for e in reply["evidence"]
        ],
        axes=tags(reply["axes"], "axes"),
        segments=[
            dict(part=only, **time) | s | dict(tags=tags(s["tags"], "frames"))
            for s in reply.get("segments") or _whole(unit)
        ],
        **({"inspection": reply["inspection"]} if "inspection" in reply else {}),
    )


def _held_back(unit, minimum):
    """Labels that are saved, but that no page uses until a person has looked."""
    audit = audit_unit(unit, minimum)
    rows = dict(audit["axis_issues"])
    said = {}
    if rows.get("offer_type") == "offer_needs_check":
        found = offer(unit)
        said["offer_type"] = f"{found['doubt']} It is “{found['sentence']}”."
    for name, gaps in audit["unchecked_sources"].items():
        said[name] = not_checked(gaps)
    for part in audit["segments"]:
        rows |= {
            f"part {part['part']}, {name}": issue
            for name, issue in part["tag_issues"].items()
        }
    return {
        name: said.get(name, issue.replace("_", " "))
        for name, issue in rows.items()
        if issue not in ABSTENTIONS
    }


def _stale(code, unit):
    """Why these labels aren't about the ad as it is now, or None."""
    if isinstance(code, str) and code.startswith("reread-"):
        if code != reread_code(unit):
            return "The source or the prior reading changed. Recheck this offer before replacing it."
        return None
    if code and code != code_of(unit):
        return (
            "Its words or pictures changed after these labels were made. List it again,"
            " and label it as it is now."
        )
    return None


def _bare(unit):
    """The deciding labels that don't give the exact words, in one sentence each."""
    rows = {}
    for name, why in unquoted(unit["vision"], unit["copy"]).items():
        rows.setdefault(why, []).append(name)
    none = lambda source: (
        f" There is no {WRITTEN[source].removeprefix('the ')}."
        * (not written(source, unit["copy"]))
    )
    return [
        f"{', '.join(names)}: “{quote.strip('“”')}” isn’t in {WRITTEN[source]}."
        f"{none(source)} Put the exact words from there in quotation marks, as whole"
        " words and in their order, or name where they are."
        for (source, quote), names in rows.items()
    ]


def _merge(files, units):
    """One reply per ad. Give unknown names by their place, since they can be private."""
    replies, wrong = {}, []
    for data in files:
        check(
            isinstance(data, dict) and data, "Give the labels as a group of named ads."
        )
        for place, (name, reply) in enumerate(data.items(), 1):
            if name not in units:
                wrong.append(f"Entry {place}: no ad in this batch has that name.")
            elif name in replies:
                wrong.append(f"{name}: It is in more than one file.")
            else:
                replies[name] = reply
    return replies, wrong


def save_labels(
    brand,
    tax,
    batch,
    media,
    files,
    assistant,
    *,
    locale="en",
    replace=False,
    fields=None,
):
    """Check every label first. Save all of them or none.

    `fields` are the ones that the list asked for. An error names no others.
    """
    every = {*tax["axes"], *tax["frames"]}
    unlisted = every - set(fields) if fields else ()
    who = re.sub(r"[^a-z0-9]+", "-", assistant.lower()).strip("-")[:40]
    check(who, "Give the assistant's name in plain letters, such as claude.")
    as_of, _, _ = validate_inventory(brand, tax, batch)
    stamp = now()
    if as_of > ts(stamp):  # The clock here leaves out parts of a second.
        check(as_of <= datetime.now(timezone.utc), "This batch is dated in the future.")
        stamp = batch["as_of"]
    updated = deepcopy(batch)
    units = {unit["revision_id"]: unit for unit in updated["units"]}
    replies, unknown = _merge(files, units)
    found = _by_content(media)
    schema = _short(schemas(brand, tax)["vision"])
    wrong, held_back = [], {}
    for name, unit in units.items():
        if name not in replies:
            continue
        reply = deepcopy(replies[name])
        code = reply.pop("code", None) if isinstance(reply, dict) else None
        reason = _barrier(unit, found, replace) or _stale(code, unit)
        # Three missing fields are three faults with the same sentence.
        said = [reason] if reason else [*dict.fromkeys(faults(reply, schema, unlisted))]
        if not code and not reason:
            said.append("Add the code that is listed with this ad.")
        if not said:
            unit["vision"] = dict(
                _complete(reply, unit, tax),
                taxonomy_version=tax["version"],
                source="model",
                model_ref="assistant-" + who,
                prompt_version=PROMPT_VERSION,
                observed_at=stamp,
                locale=locale,
            )
            if binding := card_digest(unit["copy"].get("cards")):
                unit["vision"]["card_digest"] = binding
            try:
                verify_unit(unit, ts(stamp))
            except ValueError as exc:
                said = [str(exc)]
            else:
                said = _bare(unit)
                kept = _held_back(unit, brand["policy"]["minimum_confidence"])
                held_back |= {name: kept} if kept else {}
        wrong += [f"{name}: {text}" for text in said[:SHOWN]]
        if len(said) > SHOWN:
            wrong.append(f"{name}: {len(said) - SHOWN} more like these.")
    wrong += unknown
    if wrong:
        raise ValueError(
            "\n- ".join(["Nothing was saved. Fix this and run it again:", *wrong])
        )
    updated["as_of"] = stamp
    validate_inventory(brand, tax, updated)
    bare = [name for name, unit in units.items() if not unit["vision"]]
    steps = "Use the new file from here on."
    if held_back:
        steps += (
            " No page uses the labels under held_back. Look at those ads again, or have"
            " a person check them."
        )
    return updated, dict(
        network=False,
        saved=True,
        approval=False,
        ads=len(units),
        labelled=len(units) - len(bare),
        added=[name for name in units if name in replies],
        without_labels=bare,
        assistant="assistant-" + who,
        held_back=held_back,
        next=steps,
    )
