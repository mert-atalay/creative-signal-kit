"""How often are the labels and the comparisons right? Two people judge without seeing them.

A model can be sure and wrong, so its own confidence is no proof. Here two people judge
up to 100 ads on their own, in a page that shows no label, no result and no way in which
the kit found a pair. Then the kit counts, for each label apart, what was right, wrong,
left open or missed. Finding two similar ads and judging them are counted apart, and so
are the look and the promise. Nobody has to do this to use the kit.
"""

from collections import Counter
from hashlib import sha256
from html import escape as e
import json
from pathlib import Path

from .ad_groups import PAGES, choices as allowed, naming, same_words, tokens
from .assistant_labels import code_of
from .contracts import read
from .intake import now
from .learning import write_current
from .look_alike import mark, near
from .opening import MATRIX
from .review import check

SCHEMA = "creative-signal/quality-check-v1"
ADS, LOOKED_AT, FOUND, EXTRA = 100, 25, 4, 2
FIELDS = (
    "need",
    "intended_audience",
    "messaging_theme",
    "angle",
    "benefit",
    "hook_tactic",
    "proof_type",
    "offer_type",
    "seasonality",
)
NAMES = {key: title for key, title, _ in PAGES} | {
    "messaging_theme": "Themes",
    "benefit": "Benefits",
}
ASKS = {key: ask for key, _, ask in PAGES} | {
    "messaging_theme": "What is the ad mostly about?",
    "benefit": "What does the customer get out of it?",
    "seasonality": "Which moment or season does the ad itself show or name? The day it ran"
    " doesn’t count.",
}
OPEN = "cant_tell"
PAIR = ("similar", "different", OPEN)
BANDS = ((0.9, "90% or more"), (0.7, "70 to 89%"), (0.0, "under 70%"))


def _folder(desk):
    folder = desk.store.root / "quality"
    check(not folder.is_symlink(), "The quality folder has to be an ordinary folder.")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder


def _order(desk, name):
    """A fixed order that has nothing to do with names, dates or results."""
    return sha256(f"{desk.brand['workspace_id']} {name}".encode()).hexdigest()


def _families(rows):
    """Ads with the same picture or nearly the same words count once."""
    chosen = []
    for name, version in rows:
        first = next((part for part in version["parts"] if part), None)
        said = tokens(version["headline"], version["text"])
        again = any(
            (first and other and near(mark(first), mark(other)))
            or same_words(said, words)
            for other, words in chosen
        )
        if not again:
            chosen.append((first, said))
            yield name, version


def _code(desk, version):
    from .new_ads import unit

    return code_of(unit(dict(version, id=version["name"]), desk.brand))


def _choices(desk):
    found, lists = {}, allowed(desk.brand, desk.tax)
    for axis in FIELDS:
        values = [
            value
            for value in lists.get(axis, ())
            if value not in ("unclear", "inapplicable", "not_sorted", "other", "mixed")
        ]
        named = {v: naming(axis, v, desk.brand, desk.guide) for v in values}
        if named:
            found[axis] = dict(title=NAMES[axis], ask=ASKS[axis], values=named)
    return found


def ways(desk, name, version):
    """The ads that each way of looking finds for this one, the closest first."""
    from .new_ads import CLOSE, compare

    others = [ad for ad in desk.ads if name not in {v["name"] for v in ad["versions"]}]
    new = dict(version, id=name, agreed={})
    found = compare(desk.store, desk.store, new, others, version["labels"], {})
    rows = [row for row in found["rows"] if row["now"]]
    look = sorted(
        (row for row in rows if row["looks"] in CLOSE),
        key=lambda row: (-CLOSE[row["looks"]], row["ad"]),
    )
    return dict(
        files=[row["ad"] for row in look],
        layout=[row["ad"] for row in rows if row["layout"]["state"] == "match"],
        words=[row["ad"] for row in rows if row["words"]],
        labels=[row["ad"] for row in rows if row["message"] == "same"],
    )


def prepare(desk, count=ADS):
    """Choose the ads and the pairs, and write a page that gives nothing away."""
    check(1 <= count <= 500, "Choose between 1 and 500 ads.")
    newest = [(ad["versions"][-1]["name"], ad["versions"][-1]) for ad in desk.ads]
    whole = [row for row in newest if row[1]["parts"] and all(row[1]["parts"])]
    whole.sort(key=lambda row: _order(desk, row[0]))
    chosen = [*_families(whole)][:count]
    check(chosen, "None of your ads has all of its pictures. Load them first.")
    here, pairs = dict(whole), {}
    for name, version in chosen[:LOOKED_AT]:
        found = ways(desk, name, version)
        # One of each way first, so that no way fills the list by itself.
        mixed = [
            rows[n]
            for n in range(FOUND)
            for rows in found.values()
            if n < len(rows) and rows[n] in here
        ]
        picked = [*dict.fromkeys(mixed)][:FOUND]
        rest = sorted(
            (other for other in here if other != name and other not in picked),
            key=lambda other: _order(desk, f"{name} {other}"),
        )
        for other in [*picked, *rest[:EXTRA]]:
            pairs.setdefault(
                tuple(sorted((name, other))),
                [way for way, rows in found.items() if other in rows],
            )
    needed = {*dict(chosen), *(name for pair in pairs for name in pair)}
    plan = dict(
        schema=SCHEMA,
        workspace_id=desk.brand["workspace_id"],
        made=now()[:10],
        ads={name: _code(desk, here[name]) for name in sorted(needed)},
        labels=[name for name, _ in chosen],
        pairs=[
            dict(ads=list(pair), found=found)
            for pair, found in sorted(pairs.items(), key=lambda row: _order(desk, str(row[0])))
        ],
    )
    plan["code"] = sha256(
        json.dumps([plan["ads"], plan["labels"], [p["ads"] for p in plan["pairs"]]]).encode()
    ).hexdigest()[:16]
    folder = _folder(desk)
    write_current(folder / "plan.json", json.dumps(plan, indent=1))
    page = folder / "rate.html"
    write_current(page, _page(desk, plan, {name: here[name] for name in needed}))
    return dict(
        network=False,
        saved=True,
        ads=len(chosen),
        left_out=len(newest) - len(chosen),
        pairs=len(plan["pairs"]),
        page=str(page),
        then="Two people open this page on their own. They don’t talk about the ads and"
        " don’t look at My ads first. Each saves a file at the end. Then run "
        + desk.command("check-labels --raters FILE FILE")
        + ". Fewer ads than you have is normal: an ad with the same picture or nearly the"
        " same words counts once.",
    )


def _answers(plan, choices, path):
    given = read(path)
    check(
        isinstance(given, dict)
        and given.keys() == {"schema", "code", "rater", "labels", "pairs"}
        and given["schema"] == SCHEMA,
        f"{Path(path).name} isn’t a file from the page for two people.",
    )
    check(
        given["code"] == plan["code"],
        f"{Path(path).name} is about another selection. Use the files of this page.",
    )
    check(
        isinstance(given["rater"], str) and 0 < len(given["rater"].strip()) <= 80,
        "Each person has to write a name or initials.",
    )
    labels, pairs = given["labels"], given["pairs"]
    check(
        isinstance(labels, dict)
        and labels.keys() <= {*plan["labels"]}
        and all(
            isinstance(row, dict)
            and all(
                axis in choices
                and isinstance(value, str)
                and (value == OPEN or value in choices[axis]["values"])
                for axis, value in row.items()
            )
            for row in labels.values()
        ),
        f"{Path(path).name} has an answer that isn’t on the page.",
    )
    count = len(plan["pairs"])
    check(
        isinstance(pairs, dict)
        and all(key.isdigit() and int(key) < count for key in pairs)
        and all(
            isinstance(row, dict)
            and row.keys() <= {"look", "promise"}
            and all(value in PAIR for value in row.values())
            for row in pairs.values()
        ),
        f"{Path(path).name} has a pair that isn’t on the page.",
    )
    return given


def likely(right, number):
    """Where the real share probably is, 19 times out of 20. Few cases give a wide range."""
    if not number:
        return None
    z = 1.959964
    share, room = right / number, z * z / number
    middle = (share + room / 2) / (1 + room)
    half = z * ((share * (1 - share) + room / 4) / number) ** 0.5 / (1 + room)
    return [round(max(0, middle - half), 3), round(min(1, middle + half), 3)]


def _share(right, number):
    return dict(
        right=right,
        of=number,
        share=round(right / number, 3) if number else None,
        likely=likely(right, number),
    )


def _said(share):
    if not share["of"]:
        return "nothing to count yet"
    low, high = share["likely"]
    return (
        f"{share['right']} of {share['of']} ({share['share']:.0%}, likely {low:.0%} to"
        f" {high:.0%})"
    )


def _field(axis, names, raters, labels, sure_by):
    """One label on its own. Only where both people gave the same answer there is a truth."""
    both = [n for n in names if all(axis in r["labels"].get(n, {}) for r in raters)]
    told = {n: [r["labels"][n][axis] for r in raters] for n in both}
    agreed = {n: two[0] for n, two in told.items() if two[0] == two[1]}
    clear = {n: value for n, value in agreed.items() if value != OPEN}
    open_ = [n for n, value in agreed.items() if value == OPEN]
    ours = {n: (labels.get(n) or {}).get(axis) for n in agreed}
    used = {n: one["value"] for n, one in ours.items() if one and one["state"] == "sure"}
    wrong = [
        dict(ad=n, kit=used[n], people=clear[n])
        for n in clear
        if n in used and used[n] != clear[n]
    ]
    answered = [n for n in clear if n in used]
    return dict(
        people_agree=_share(len(agreed), len(both)),
        # Right among what the kit really uses. An open label isn't counted as wrong.
        right=_share(len(answered) - len(wrong), len(answered)),
        answered=_share(len(answered), len(clear)),
        wrong=wrong,
        # Both people couldn't tell. A sure label here claims more than the ad shows.
        claims_too_much=[n for n in open_ if n in used],
        left_open=sorted(n for n in clear if n not in used),
        people_differ=sorted(n for n in both if n not in agreed),
        # Next to what the model said of itself. If a high one is no better, don't trust it.
        by_confidence={
            title: _share(
                sum(said == clear[n] for n, said in rows.items()), len(rows)
            )
            for title, rows in sure_by(axis, clear).items()
        },
    )


def _pairs(plan, raters, readings):
    """Finding and judging apart, and the look and the promise apart."""
    truth = []
    for n, pair in enumerate(plan["pairs"]):
        two = [r["pairs"].get(str(n), {}) for r in raters]
        row = {
            part: two[0].get(part)
            if two[0].get(part) == two[1].get(part) != OPEN
            else None
            for part in ("look", "promise")
        }
        alike = {part: two[0].get(part) == two[1].get(part) for part in row}
        truth.append((pair, row, all(len(one) == 2 for one in two), alike))

    def found(part, by):
        alike = [pair for pair, row, *_ in truth if row[part] == "similar"]
        other = [pair for pair, row, *_ in truth if row[part] == "different"]
        hit = lambda rows, some: sum(any(w in pair["found"] for w in some) for pair in rows)
        return dict(
            similar_found=_share(hit(alike, by), len(alike)),
            by_each_way={way: _share(hit(alike, [way]), len(alike)) for way in by},
            different_but_found=_share(hit(other, by), len(other)),
            people_agree=_share(
                sum(alike[part] for *_, whole, alike in truth if whole),
                sum(whole for *_, whole, _ in truth),
            ),
        )

    table, risky = Counter(), []
    for pair, row, *_ in truth:
        kind = readings.get(tuple(sorted(pair["ads"])), "")
        if kind == "" or None in row.values():
            continue
        real = MATRIX[row["look"], row["promise"]]
        table[real, kind or "open"] += 1
        if real == "close_variation" and kind == "distinct_concept":
            risky.append(pair["ads"])
    decided = sum(n for (_, kind), n in table.items() if kind != "open")
    return dict(
        finding=dict(
            look=found("look", ("files", "layout")),
            promise=found("promise", ("labels", "words")),
            note="Besides the pairs that the kit found, people saw a few others by chance."
            " So similar pairs that nobody found are only partly in here, and the real"
            " share can be lower.",
        ),
        judging=dict(
            right=_share(sum(n for (a, b), n in table.items() if a == b), decided),
            left_open=sum(n for (_, kind), n in table.items() if kind == "open"),
            table=[
                dict(people=real, reading=kind, pairs=n)
                for (real, kind), n in sorted(table.items())
            ],
            called_new_but_repeats=risky,
        ),
    )


def score(desk, files):
    """Count, and say it in words. Nothing in the workspace changes."""
    from .draft_answer import joined, of_reading
    from .pair_review import opening_history

    path = _folder(desk) / "plan.json"
    check(path.is_file(), "Make the page first with check-labels.")
    plan = read(path)
    check(
        plan["schema"] == SCHEMA and plan["workspace_id"] == desk.brand["workspace_id"],
        "This selection is from another workspace.",
    )
    check(len(files) == 2, "Give the files of two people.")
    choices = _choices(desk)
    raters = [_answers(plan, choices, file) for file in files]
    names = [r["rater"].strip().casefold() for r in raters]
    check(names[0] != names[1], "Two different people have to judge the ads.")
    same = {
        name
        for name, code in plan["ads"].items()
        if name in desk.versions and _code(desk, desk.versions[name][1]) == code
    }
    labels = {n: desk.versions[n][1]["labels"] or {} for n in same}

    def sure_by(axis, clear):
        """What the model said of each ad, also if a person corrected it since."""
        rows = {title: {} for _, title in BANDS}
        for name in clear:
            vision = desk.versions[name][1].get("vision") or {}
            tag = vision.get("axes", {}).get(axis)
            if tag and tag.get("confidence") is not None and axis in labels[name]:
                title = next(t for low, t in BANDS if tag["confidence"] >= low)
                rows[title][name] = tag["value"]
        return rows

    judged = [name for name in plan["labels"] if name in same]
    fields = {
        axis: _field(axis, judged, raters, labels, sure_by)
        for axis in choices
    }
    kept = [
        (n, pair) for n, pair in enumerate(plan["pairs"]) if {*pair["ads"]} <= same
    ]
    entries = {}
    for row in opening_history(desk.workspace, desk=desk):
        entries.setdefault(tuple(sorted((row["left"], row["right"]))), []).append(row)
    readings = {pair: of_reading(joined(rows))[0] for pair, rows in entries.items()}
    # A pair keeps its number, since the files of both people use it.
    for n, pair in enumerate(plan["pairs"]):
        if (n, pair) not in kept:
            for rater in raters:
                rater["pairs"].pop(str(n), None)
    pairs = _pairs(plan, raters, readings)
    return dict(
        network=False,
        saved=False,
        ads=len(judged),
        changed_since=len(plan["ads"]) - len(same),
        labels=fields,
        pairs=pairs,
        say=[
            f"{choices[axis]['title']}: right in {_said(row['right'])} where the kit used"
            f" its label. It used one in {_said(row['answered'])}."
            if row["right"]["of"]
            else f"{choices[axis]['title']}: nothing to count yet. The kit used no label"
            " where both people gave the same answer."
            for axis, row in fields.items()
        ]
        + [
            "Found by picture or layout: "
            + _said(pairs["finding"]["look"]["similar_found"])
            + " of the pairs that look alike.",
            "Found by labels or words: "
            + _said(pairs["finding"]["promise"]["similar_found"])
            + " of the pairs that promise the same.",
            "Saved readings with the right answer: "
            + _said(pairs["judging"]["right"])
            + ".",
        ],
        notes=[
            "Both files have exactly the same answers. Ask if each person judged alone."
        ]
        if all(raters[0][k] == raters[1][k] for k in ("labels", "pairs"))
        else [],
        rule="Only cases where both people gave the same answer count as right or wrong."
        " A wide range means that it takes more ads to know. These numbers are about your"
        " ads and these two people.",
    )


# The page for the two people

_STYLE = """
:root{--ink:#163a35;--quiet:#4b665f;--line:#d9e3da;--paper:#fffefa;--ground:#f5f5ef;--dark:#123831;--lime:#bef378}
*{box-sizing:border-box}body{margin:0;background:var(--ground);color:var(--ink);font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;overflow-wrap:anywhere}
main{width:min(94%,980px);margin:0 auto;padding:26px 0 60px}h1{font:normal 36px/1.1 Georgia,serif;margin:0 0 8px}h2{font-size:19px;margin:0 0 10px}p{margin:0 0 10px}.muted{color:var(--quiet);font-size:14px}
article{background:var(--paper);border:1px solid var(--line);border-radius:14px;padding:18px;margin:16px 0}.two{display:grid;grid-template-columns:minmax(0,300px) minmax(0,1fr);gap:20px;align-items:start}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:12px}
img,video{max-width:100%;max-height:420px;border-radius:8px;display:block;margin-bottom:8px}label,legend{font-weight:600;font-size:15px;display:block;margin:0 0 3px}.field{margin-bottom:12px}fieldset{border:0;padding:0;margin:0 0 12px}fieldset label{display:inline-flex;gap:6px;align-items:center;font-weight:400;margin-right:16px;min-height:32px}
select,input[type=text],button{font:inherit;padding:9px 11px;border:1px solid #a9bfb2;border-radius:9px;background:#fff;color:inherit;max-width:100%;width:100%}button{width:auto;background:var(--dark);color:#fff;border:0;font-weight:600;cursor:pointer}
:focus-visible{outline:3px solid #b56a1c;outline-offset:2px}.bar{position:sticky;bottom:0;background:var(--paper);border:1px solid var(--line);border-radius:14px;padding:12px 16px;display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap}
@media(max-width:680px){.two{grid-template-columns:minmax(0,1fr)}}
"""
_SCRIPT = """
'use strict';
const form = document.querySelector('form'), key = 'quality-' + form.dataset.code, left = document.getElementById('left');
const fields = [...form.querySelectorAll('select')], sets = [...form.querySelectorAll('fieldset')];
const picked = set => set.querySelector('input:checked')?.value ?? '';
function count() { const open = fields.filter(f => !f.value).length + sets.filter(s => !picked(s)).length; left.textContent = open ? open + ' left' : 'All answered'; }
function keep() { try { localStorage.setItem(key, JSON.stringify([form.rater.value, fields.map(f => f.value), sets.map(picked)])); } catch { /* Then it isn’t kept after closing. */ } count(); }
try {
  const [name, values, chosen] = JSON.parse(localStorage.getItem(key)) ?? ['', [], []];
  form.rater.value = name; fields.forEach((f, n) => { f.value = values[n] ?? ''; });
  sets.forEach((s, n) => { for (const box of s.querySelectorAll('input')) box.checked = box.value === chosen[n]; });
} catch { /* Start with an empty page. */ }
form.addEventListener('input', keep); count();
form.addEventListener('submit', event => {
  event.preventDefault();
  const labels = {}, pairs = {};
  for (const f of fields) if (f.value) (labels[f.dataset.ad] ??= {})[f.dataset.axis] = f.value;
  for (const s of sets) if (picked(s)) (pairs[s.dataset.pair] ??= {})[s.dataset.part] = picked(s);
  const body = JSON.stringify({schema: form.dataset.schema, code: form.dataset.code, rater: form.rater.value.trim(), labels, pairs}, null, 1);
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([body], {type: 'application/json'}));
  link.download = 'answers-' + (form.rater.value.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-') || 'rater') + '.json';
  link.click(); URL.revokeObjectURL(link.href);
});
"""


def _media(version):
    found = []
    for n, part in enumerate(version["parts"], 1):
        source = f"../media/{e(part['file'])}"
        if part["media"] == "video":
            found.append(f'<video src="{source}" controls preload="metadata"></video>')
        else:
            found.append(f'<img src="{source}" alt="Picture {n} of this ad" loading="lazy">')
    return "".join(found)


def _copy(version):
    rows = (("Headline", "headline"), ("Post text", "text"), ("Button", "button"))
    return "".join(
        f'<p dir="auto"><span class="muted">{title}</span><br>{e(version[key])}</p>'
        for title, key in rows
        if version[key]
    )


def _page(desk, plan, here):
    """No label, result, name or reason for a pair. They could sway a person."""
    from base64 import b64encode

    choices, ads, pairs = _choices(desk), [], []
    for n, name in enumerate(plan["labels"], 1):
        asks = ""
        for axis, one in choices.items():
            options = "".join(
                f'<option value="{e(value)}">{e(named[0])}'
                f"{e(': ' + named[1]) if named[1] else ''}</option>"
                for value, named in one["values"].items()
            )
            ident = f"a{n}-{axis}"
            asks += (
                f'<div class="field"><label for="{ident}">{e(one["ask"])}</label>'
                f'<select id="{ident}" data-ad="{e(name)}" data-axis="{axis}">'
                f'<option value="">Choose</option>{options}'
                f'<option value="{OPEN}">I can’t tell from the ad</option></select></div>'
            )
        ads.append(
            f'<article><h2>Ad {n} of {len(plan["labels"])}</h2><div class="two"><div>'
            f"{_media(here[name])}{_copy(here[name])}</div><div>{asks}</div></div></article>"
        )
    for n, pair in enumerate(plan["pairs"]):
        sides = "".join(
            f"<div>{_media(here[name])}{_copy(here[name])}</div>" for name in pair["ads"]
        )
        asks = ""
        for part, ask in (
            ("look", "What do people see first? Look only at the picture or the start."),
            ("promise", "What does the customer get? Read the whole ads."),
        ):
            boxes = "".join(
                f'<label><input type="radio" name="p{n}-{part}" value="{value}">{said}</label>'
                for value, said in zip(
                    PAIR, ("Nearly the same", "Something else", "I can’t tell")
                )
            )
            asks += (
                f'<fieldset data-pair="{n}" data-part="{part}"><legend>{ask}</legend>'
                f"{boxes}</fieldset>"
            )
        pairs.append(
            f'<article><h2>Pair {n + 1} of {len(plan["pairs"])}</h2>'
            f'<div class="pair">{sides}</div>{asks}</article>'
        )
    safe = lambda text: b64encode(sha256(text.encode()).digest()).decode()
    policy = (
        "default-src 'none'; img-src 'self' file:; media-src 'self' file:;"
        f" style-src 'sha256-{safe(_STYLE)}'; script-src 'sha256-{safe(_SCRIPT)}'"
    )
    second = f"<h1>Two ads next to each other</h1>{''.join(pairs)}" if pairs else ""
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
        f"<title>Judge these ads</title><style>{_STYLE}</style></head><body><main>"
        "<h1>Judge these ads</h1><p>Two people do this, each on their own. Answer from the"
        " ad itself. If it doesn’t show something, choose “I can’t tell from the ad”. That"
        " is a good answer.</p><p class=\"muted\">Your answers stay in this browser until you"
        " save them as a file. Nothing is sent.</p>"
        f'<form data-code="{plan["code"]}" data-schema="{SCHEMA}"><div class="field">'
        '<label for="rater">Your name or initials</label>'
        '<input id="rater" name="rater" type="text" maxlength="80" required></div>'
        f"{''.join(ads)}{second}"
        '<div class="bar"><span id="left" role="status"></span>'
        "<button>Save my answers as a file</button></div></form></main>"
        f"<script>{_SCRIPT}</script></body></html>"
    )


def run(workspace, raters=(), count=ADS):
    from .new_ads import _Desk

    desk = _Desk(workspace)
    check(desk.ads, "Load your ads first.")
    return score(desk, raters) if raters else prepare(desk, count)
