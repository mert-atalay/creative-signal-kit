"""The brand's own rules, which a person can add or change after the ads are loaded.

Nobody has to edit a file by hand. The kit shows what would change and which loaded ads
already break a new rule, and saves it only after a yes.
"""

import json
from pathlib import Path

from .ads_data import many, titles
from .claims import forbidden
from .contracts import schemas
from .learning import write_current
from .quotes import given
from .review import check, clean, policy, says

SHAPE = dict(
    never_say=["a word or phrase that no ad may use"],
    buttons=["Learn more"],
    claims=[
        dict(
            text="The exact words that are approved",
            source="a short name for the paper that proves it, such as lab-test-2026",
            until="2027-12-31",
        )
    ],
    voice=["How the brand speaks, one rule per line"],
    colours=["#173A39"],
)
ASK = (
    "Is there a word or promise that your ads may never use?",
    "Which promises are approved, which paper proves each one, and until when?",
    "Which words may a button have?",
    "How should the brand sound, and how not?",
)
FIELDS = dict(
    never_say="forbidden_terms",
    buttons="allowed_ctas",
    voice="voice",
    colours="palette",
)
NAMES = dict(
    never_say="Never say",
    buttons="Buttons",
    claims="Approved promises",
    voice="Voice",
    colours="Colours",
)
FREE = ("voice", "colours")  # A test history doesn't depend on these two.


def _claims(brand, rows):
    """The approved promises in the shape of the brand file, each with a lasting id."""
    check(
        isinstance(rows, list)
        and all(
            isinstance(row, dict)
            and {"text", "source", "until"} <= row.keys()
            and row.keys() <= {"text", "source", "until", "places"}
            for row in rows
        ),
        "Give each claim its text, source and until, and places if it isn’t for all.",
    )
    known = {clean(claim["text"]): key for key, claim in brand["claims"].items()}
    found, number = {}, 1
    for row in rows:
        check(isinstance(row["text"], str), "Write each approved promise as a text.")
        key = known.get(clean(row["text"]))
        while not key:
            if (name := f"claim-{number:02d}") not in {*found, *brand["claims"]}:
                key = name
            number += 1
        check(key not in found, f"Give “{row['text']}” once.")
        found[key] = dict(
            text=row["text"],
            evidence_ref=row["source"],
            expires=row["until"],
            # A new date for a promise doesn't make it true in more places.
            locations=row.get("places")
            or brand["claims"].get(key, {}).get("locations")
            or list(brand["locations"]),
        )
        wrong = {*found[key]["locations"]} - {*brand["locations"]}
        check(not wrong, f"There is no place {', '.join(sorted(wrong))} in this workspace.")
    return found


def _plain(brand):
    """The rules as a person gives them."""
    return {name: list(brand[key]) for name, key in FIELDS.items()} | dict(
        claims=[
            dict(
                text=claim["text"],
                source=claim["evidence_ref"],
                until=claim["expires"],
                places=claim["locations"],
            )
            for claim in brand["claims"].values()
        ]
    )


def _verified(new, tax, given):
    """The same checks as the setup. Nothing private and no link belongs in here."""
    from .contracts import brand_schema
    from .onboard import _verify

    fields = brand_schema()["properties"]
    for name in given:
        if name != "claims":
            _verify(
                FIELDS[name], new[FIELDS[name]], fields[FIELDS[name]], {"allowed_ctas": ()}
            )
    for claim in new["claims"].values():
        _verify("voice", [claim["text"]], fields["voice"], {})
    policy(new)
    schemas(new, tax)
    for term in new["forbidden_terms"]:
        for button in new["allowed_ctas"]:
            check(
                not says(term, button),
                f"The button “{button}” has “{term}”, which no ad may say.",
            )
        for claim in new["claims"].values():
            check(
                not says(term, claim["text"]),
                f"“{claim['text']}” is approved, but it has “{term}”, which no ad may"
                " say. Ask which of the two is right.",
            )


def _breaks(workspace, before, new):
    """Loaded ads that use a word or button which a new rule forbids."""
    from .ad_import import load

    if not (Path(workspace) / "ads/ids.json").is_file():
        return []
    ads, found = load(workspace)[2], []
    named = titles(ads)
    terms = [t for t in new["forbidden_terms"] if t not in before["forbidden_terms"]]
    changed = new["allowed_ctas"] != before["allowed_ctas"]
    buttons = {clean(one) for one in new["allowed_ctas"]} if changed else ()
    for ad in ads:
        version = ad["versions"][-1]
        words = [version["headline"], version["text"], version["button"]]
        words += version.get("cards") or []
        said = forbidden(terms, *(w or "" for w in words))
        button = given("button", version["button"])
        if buttons and button and clean(button) not in buttons:
            said.append(button)
        if said:
            found.append(
                dict(ad=ad["ad"], title=named[ad["ad"]], runs=ad["running"], says=said)
            )
    return found


def brand_rules(workspace, rules=None, confirm=False):
    """Show the rules, show what a change would do, or save it after a yes."""
    from .result_writer import _writer

    shown = _rules(workspace, rules, False, confirm)
    if not confirm or "changes" not in shown:
        return shown
    # Somebody else can save at the same moment. Whoever comes second starts from what the
    # first one saved, or hears that nothing was saved.
    busy = "Somebody else is saving rules right now. Nothing was saved. Try again."
    with _writer(Path(workspace), "brand.writer", lambda _: ValueError(busy)):
        return _rules(workspace, rules, True, True)


def _today(workspace):
    from .ad_import import _today as today
    from .ad_import import load

    if not (Path(workspace) / "ads/ids.json").is_file():
        return today("UTC")
    return today(load(workspace)[4].get("timezone", "UTC"))


def _rules(workspace, rules, save, confirm):
    from .ad_import import refresh
    from .load_ads import _kit
    from .pages import rebuild
    from .workspace import load_workspace

    workspace = Path(workspace)
    brand, tax, _, brief, _ = load_workspace(workspace)
    reply = dict(network=False, saved=False)
    if rules is None:
        check(not confirm, "Use --confirm together with --rules FILE.")
        return dict(
            reply,
            rules=_plain(brand),
            ask=list(ASK),
            write=SHAPE,
            then="Ask the person these in one short message. They can skip any. Use only"
            " what they say or a paper they give you, never your own guess. Write only"
            " the parts that change, each as the full new list. Then run "
            + _kit(workspace, "brand-rules --rules FILE")
            + " to see what it would change.",
        )
    check(
        isinstance(rules, dict) and rules and rules.keys() <= NAMES.keys(),
        f"Give one or more of {', '.join(NAMES)}, in this shape: {json.dumps(SHAPE)}",
    )
    new = dict(brand)
    for name, value in rules.items():
        if name == "claims":
            new["claims"] = _claims(brand, value)
        else:
            check(
                isinstance(value, list) and all(isinstance(v, str) for v in value),
                f"Give {name} as a list of texts.",
            )
            new[FIELDS[name]] = list(dict.fromkeys(value))
    _verified(new, tax, rules)
    was, now = _plain(brand), _plain(new)
    changes = [
        dict(
            rule=NAMES[name],
            new=[row for row in now[name] if row not in was[name]],
            gone=[row for row in was[name] if row not in now[name]],
        )
        for name in NAMES
        if now[name] != was[name]
    ]
    if not changes:
        return dict(reply, say="These are the rules you have already.")
    if (workspace / "learning/history.sqlite").exists():
        check(
            all(now[name] == was[name] for name in NAMES if name not in FREE),
            "This workspace already has a test history, which is tied to its rules. Only"
            " voice and colours can change here. See docs/history-upgrades.md.",
        )
    breaks = _breaks(workspace, brand, new)
    reply.update(changes=changes, ads_that_break_a_new_rule=breaks)
    # A new list takes the place of the old one. Somebody who only adds a word must not
    # lose the others without knowing it.
    same = {clean(claim["text"]) for claim in new["claims"].values()}
    gone = [
        row["text"] if isinstance(row, dict) else row
        for change in changes
        for row in change["gone"]
        # With a new date or source it's still there.
        if not isinstance(row, dict) or clean(row["text"]) not in same
    ]
    today = _today(workspace)
    ended = [
        f"“{claim['text']}” ({claim['expires']})"
        for claim in new["claims"].values()
        if claim["expires"] < today
    ]
    if not save:
        return dict(
            reply,
            say=f"{many(len(changes), 'rule')} would change."
            + (f" These would no longer be there: {'; '.join(gone)}." * bool(gone))
            + (f" The proof of these is over, so they cover nothing: {'; '.join(ended)}." * bool(ended))
            + (
                f" {many(len(breaks), 'loaded ad already breaks', 'loaded ads already break')}"
                " a new one." * bool(breaks)
            ),
            then="Show the person what would change, word for word. "
            + (
                "If they only wanted to add something, put what is under gone back in the"
                " file and run this again. " * bool(gone)
            )
            + "After their yes, run the same command again with --confirm.",
        )
    # Each file fits the ones before and after it, so stopping here breaks nothing.
    if brief["copy"]["cta"] not in new["allowed_ctas"]:
        both = dict(new, allowed_ctas=[*new["allowed_ctas"], brief["copy"]["cta"]])
        if not any(
            says(term, brief["copy"]["cta"]) for term in new["forbidden_terms"]
        ):
            _write(workspace / "brand.json", both)
        else:
            _write(
                workspace / "brand.json",
                dict(both, forbidden_terms=brand["forbidden_terms"]),
            )
        brief["copy"]["cta"] = new["allowed_ctas"][0]
        _write(workspace / "brief.json", brief)
    _write(workspace / "brand.json", new)
    if (workspace / "ads/ids.json").is_file():
        refresh(workspace)
    rebuild(workspace)
    return dict(
        reply,
        saved=True,
        say="Saved. Each new ad and brief is checked against these rules from now on.",
    )


def _write(path, value):
    write_current(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")
