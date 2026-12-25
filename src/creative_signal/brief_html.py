"""One page for the person who designs the ad. It holds no links, so it can be sent on."""

import base64
import hashlib
from html import escape as e

from .workspace import metric, open_items, plain, selected_claims

# What each objective asks of an ad, for someone who doesn't plan campaigns.
GOALS = {
    "awareness": "Get the brand noticed",
    "consideration": "Get people to look closer",
    "conversion": "Get people to act now",
    "retention": "Bring customers back",
}
STYLE = """
*{box-sizing:border-box} body{margin:0;background:#f5f5ef;color:#163a35;font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;overflow-wrap:anywhere}
header{background:#123831;color:white}header div,main{max-width:920px;padding:18px 5%;margin:auto}
header div{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;font-weight:660}
header span{background:#bef378;color:#143934;padding:4px 9px;border-radius:5px;font-size:13px}
.lead{margin:22px 0 0;color:#53706a}h1{font:normal clamp(32px,5vw,52px)/1.08 Georgia,serif;letter-spacing:-.035em;margin:6px 0 20px}
h2{font-size:19px;letter-spacing:-.3px;margin:0 0 6px}p{margin:6px 0}ul{margin:4px 0;padding-left:19px}li{margin:4px 0}ul+dl,p+dl{margin-top:13px}
section{border:1px solid #d7e2da;border-radius:15px;background:#fffefa;padding:20px 22px;margin-top:14px}
dl{display:grid;grid-template-columns:150px minmax(0,1fr);gap:9px 18px;margin:0}dt{color:#53706a}dd{margin:0}
.open{display:inline-block;border-radius:6px;background:#fff1cf;color:#5d4300;font-size:14px;padding:2px 9px}
.size{display:flex;gap:24px;align-items:center}.size svg{flex:none;width:112px;height:auto}
.size rect{fill:#fffefa;stroke:#163a35;stroke-width:12}.size .safe{fill:#e9f0e5;stroke:#50716a;stroke-width:8;stroke-dasharray:30 22}
.colour{display:inline-flex;align-items:center;gap:8px;margin:3px 16px 3px 0}.colour svg{width:26px;height:26px;border:1px solid #c4d2c8;border-radius:6px}
.next{background:#123831;color:white;border:0}
footer{color:#53706a;font-size:14px;padding:20px 0 30px}
@media(max-width:560px){section{padding:16px}dl{grid-template-columns:1fr;gap:2px}dd{margin-bottom:9px}}
@media print{body,section{background:white}header,.next{background:white;color:black;border:1px solid #999}section{break-inside:avoid}}
"""


def _list(rows, empty):
    if not rows:
        return f"<p>{e(empty)}</p>"
    return "<ul>" + "".join(f"<li>{e(row)}</li>" for row in rows) + "</ul>"


def _rows(pairs):
    return (
        "<dl>"
        + "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in pairs if v)
        + "</dl>"
    )


def _picked(cfg, brand, key):
    """The display name of an audience or theme, or its ID in plain words."""
    value = cfg[key]
    return value and (brand.get(key + "_labels", {}).get(value) or plain(value))


def _open(text, missing):
    return e(text) if text else f'<span class="open">{e(missing)}</span>'


def _size(placement, name):
    width, height = placement["width"], placement["height"]
    left, top, right, bottom = placement["safe_rect"]
    x, y = round(left * width), round(top * height)
    x2, y2 = round((1 - right) * width), round((1 - bottom) * height)
    return (
        f'<div class="size"><svg viewBox="-6 -6 {width + 12} {height + 12}" aria-hidden="true">'
        f'<rect width="{width}" height="{height}"/><rect class="safe" x="{x}" y="{y}" '
        f'width="{width - x - x2}" height="{height - y - y2}"/></svg>'
        f"<div><p><strong>{e(plain(name))}, {width} × {height} pixels.</strong></p>"
        f"<p>Keep the words, faces and logo inside the dashed area. It starts {x} pixels "
        f"from the left, {y} from the top, {x2} from the right and {y2} from the bottom.</p></div></div>"
    )


def render_brief(brand, cfg, brief):
    copy, intent = brief["copy"], brief["intent"]
    words = {
        key: None if copy[key].startswith("[Replace") else copy[key]
        for key in ("headline", "primary")
    }
    colours = "".join(
        f'<span class="colour"><svg viewBox="0 0 1 1" aria-hidden="true">'
        f'<rect width="1" height="1" fill="{e(c)}"/></svg>{e(c)}</span>'
        for c in brand["palette"]
    )
    parts = [
        (
            "The idea",
            _rows(
                [
                    (
                        "Audience",
                        _open(_picked(cfg, brand, "audience"), "Not chosen yet"),
                    ),
                    ("Message", _open(cfg["message"], "Not chosen yet")),
                    ("Theme", e(_picked(cfg, brand, "theme") or "")),
                    ("Goal", e(GOALS[intent["objective"]])),
                    ("What we expect", e(intent["hypothesis"])),
                ]
            ),
        ),
        (
            "The words",
            _rows(
                [
                    ("Headline", _open(words["headline"], "To write")),
                    ("Text above the ad", _open(words["primary"], "To write")),
                    ("Button", e(copy["cta"])),
                    ("Leads to", e(copy["host"])),
                ]
            ),
        ),
        (
            "The size",
            _size(brand["placements"][brief["placement"]], brief["placement"]),
        ),
        (
            "The look",
            _list(cfg["visual_rules"], "No picture directions yet.")
            + _rows(
                [
                    ("Colours", colours or "No colours yet"),
                    ("Logo", e(brand["locations"][brief["location_id"]]["mark"])),
                ]
            ),
        ),
        (
            "The voice",
            _list(brand["voice"], "No voice directions yet.")
            + _rows(
                [
                    ("Sounds like us", "<br>".join(map(e, cfg["voice_examples"]))),
                    ("Never say", "<br>".join(map(e, brand["forbidden_terms"]))),
                ]
            ),
        ),
        (
            "What the ad may promise",
            _list(
                list(selected_claims(brand, brief).values()),
                "No approved claims yet. Don’t promise a price, a result or a guarantee.",
            ),
        ),
        (
            "How we’ll judge it",
            f"<p>{e(plain(metric(cfg, brief)))}</p>",
        ),
        (
            "Check before it goes live",
            _list(cfg["manual_checks"], "No extra checks for this brand."),
        ),
    ]
    waiting = open_items(cfg, brand, brief)
    digest = base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()
    return (
        f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'sha256-{digest}'; base-uri 'none'; form-action 'none'">
<title>{e(brand["brand_name"])} · Ad brief</title><style>{STYLE}</style></head>
<body><header><div>{e(brand["brand_name"])}<span>Ad brief</span></div></header><main>
<p class="lead">One new ad for {e(cfg["product"] or brand["brand_name"])}. It answers this question:</p>
<h1>{e(brand["needs"][intent["need"]])}</h1>
"""
        + "\n".join(
            f"<section><h2>{e(name)}</h2>{body}</section>" for name, body in parts
        )
        + (
            '\n<section class="next"><h2>Still open</h2>'
            + _list(waiting, "")
            + "<p>Did you choose a brief in My ads? It isn’t on this page, which is about"
            " the brand and a first new ad. Open My ads, then Briefs, and choose"
            " Download the brief.</p>" + "</section>"
            if waiting
            else ""
        )
        + "\n<footer>A working brief. It doesn’t approve the ad or the pictures in it.</footer></main></body></html>\n"
    )
