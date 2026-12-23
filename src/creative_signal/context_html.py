"""Script-free, self-contained summary of a private evidence snapshot."""

import base64
import hashlib
from html import escape as e

from .metrics_html import _LOGO, _STYLE

_FIELDS = ("Ad version", "Location", "Status", "Need", "Angle", "Feedback", "Scopes")
_CSS = """
.grid,.suggestions{display:grid;gap:14px}
.grid{grid-template-columns:repeat(3,minmax(0,1fr));margin-top:18px}
.grid .kpi{line-height:1.3}
.suggestions{grid-template-columns:repeat(auto-fit,minmax(min(420px,100%),1fr));align-items:start}
.suggestions h3{font-size:18px;margin:13px 0 10px}
.finding{padding:18px;border-radius:12px;background:#f2f6f0;min-width:0;break-inside:avoid}
.finding small{color:#17604b}
.finding details{margin-top:13px}
.finding details p{margin-top:13px}
.finding p{font-size:14px}
.finding .window{font-size:13px;margin:10px 0}
.window span{display:inline-block}
.finding .next{color:var(--ink);margin-top:12px}
.rates{display:grid;grid-template-columns:minmax(0,1fr) minmax(48px,2.4fr) minmax(0,max-content);
  gap:6px 14px;align-items:center;font-size:14px}
.rates svg{display:block;width:100%;height:9px;background:#dbe5db;border-radius:3px}
.rates b{font-size:16px;text-align:right}
code{font-size:12px;white-space:normal;overflow-wrap:anywhere}
.intro{margin:6px 0 15px}
.inventory td,.inventory th{white-space:normal}
.inventory th:first-child{max-width:none}
@media(max-width:960px){
.inventory td{display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap}
.inventory td span{max-width:100%}
.inventory td::before{content:attr(data-label)}
}
@media(max-width:650px){
.grid{gap:7px}.grid .kpi{font-size:12px;padding:10px;border-radius:10px}
.grid .kpi b{font-size:24px}
.finding{padding:13px}.rates{gap:6px 9px}
}
@media(max-width:365px){.grid .kpi{padding:10px 7px;font-size:11px}}
@media print{.inventory td::before{display:none}.inventory td{display:table-cell}}
"""


def display(x):
    return e(str(x).replace("outbound_ctr_pct", "outbound CTR").replace("_", " "))


def _comparison(cmp, scope, maximum):
    # Zero baseline, one scale per metric and currency across the snapshot.
    pct = cmp["metric"].endswith("pct")
    heading = display(cmp["metric"])
    rows = []
    for key, ink in (("reference", "#11705a"), ("peer", "#667e75")):
        value = cmp[key + "_value"]
        width = 100 * value / maximum if maximum else 0
        number = f"{value:,.2f}%" if pct else f"{e(scope['currency'])} {value:,.2f}"
        rows.append(
            f'<span>{e(cmp[key])}</span><svg aria-hidden="true">'
            f'<rect width="{width:.5f}%" height="9" fill="{ink}"/></svg><b>{number}</b>'
        )
    return (
        f"<h3>{heading[:1].upper() + heading[1:]}</h3>"
        f'<div class="rates">{"".join(rows)}</div>'
        f'<p class="window"><span>{e(scope["first_day"])} to {e(scope["last_day"])}</span> · '
        f"<span>data through {e(scope['data_through'])} · {e(scope['timezone'])}</span></p>"
    )


def _inventory(rows):
    body = []
    for row in rows:
        cells = [
            display(row["location_id"]),
            display(row["status"]),
            display(row["tags"].get("need", {}).get("value", "unknown")),
            display(row["tags"].get("angle", {}).get("value", "unknown")),
            sum(row["feedback"].values()),
            len(row["scopes"]),
        ]
        body.append(
            f'<tr role="row"><th scope="row" role="rowheader">{e(row["revision_id"])}</th>'
            + "".join(
                f'<td role="cell" data-label="{k}"><span>{v}</span></td>'
                for k, v in zip(_FIELDS[1:], cells)
            )
            + "</tr>"
        )
    if not body:
        return "<p>No ad versions match this scope.</p>"
    return (
        '<table class="inventory" role="table" aria-label="Evidence by ad version">'
        '<thead role="rowgroup"><tr role="row">'
        + "".join(f'<th scope="col" role="columnheader">{k}</th>' for k in _FIELDS)
        + '</tr></thead><tbody role="rowgroup">'
        + "".join(body)
        + "</tbody></table>"
    )


def _context(s, signal):
    return next(
        s["evidence"][k]["scope"] for k in signal["evidence"] if k.startswith("fact-")
    )


def _limits(s):
    maxima = {}
    for signal in s["suggestions"]:
        cmp = signal["comparison"]
        if cmp:
            key = (cmp["metric"], _context(s, signal)["currency"])
            maxima[key] = max(
                maxima.get(key, 0), cmp["reference_value"], cmp["peer_value"]
            )
    return maxima


def render(s, items):
    css = _STYLE + _CSS
    digest = base64.b64encode(hashlib.sha256(css.encode()).digest()).decode()
    maxima = _limits(s)
    out = [
        f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'sha256-{digest}'; base-uri 'none'">
    <title>Creative context · Creative Signal Kit</title><style>{css}</style>
    <header><div><strong>{_LOGO}Creative Signal Kit</strong><small>{e(items[0])}</small></div></header>
    <main><h1>Creative context</h1><p>{e(items[1])} · {e(s["location_filter"] or "All markets")}</p>
    <div class="grid"><article class="kpi">Open suggestions<b>{sum(not r["decision"] for r in s["suggestions"])}</b></article>
    <article class="kpi">With delivery<b>{sum(bool(r["scopes"]) for r in s["revisions"])}</b></article>
    <article class="kpi">Decisions<b>{len(s["decisions"])}</b></article></div>
    <section class="box"><h2>What to check next</h2><p class="intro">Compare the observed results. Test one change at a time before drawing conclusions.</p>
    <div class="suggestions">"""
    ]
    if not s["suggestions"]:
        out.append(
            "<p>No eligible suggestions. Check missing evidence, comparable windows and input scope.</p>"
        )
    for r in s["suggestions"]:
        label = r["decision"]["decision"] if r["decision"] else "open"
        out.append(
            f'<article class="finding"><small>{display(r["market"])} · {display(r["classification"])} · {display(label)}</small>'
        )
        cmp = r["comparison"]
        if cmp:
            scope = _context(s, r)
            if r.get("group_label"):
                out.append(f'<p class="window">{e(r["group_label"])}</p>')
            if r.get("mix_warning"):
                out.append(f'<p><strong>{e(r["mix_warning"])}</strong></p>')
            out.append(
                _comparison(cmp, scope, maxima[(cmp["metric"], scope["currency"])])
            )
        out.append(
            '<p class="next">'
            + e(r["question"])
            + "</p><details><summary>Inspect evidence</summary><code>"
            + e(r["signal_id"])
            + "</code>"
        )
        for key in r["evidence"]:
            v = s["evidence"][key]
            record = v["identity"]
            if key.startswith("fact-"):
                t = v["totals"]
                extra = f"{t['impressions']:,} impressions · {t['outbound_clicks']:,} outbound clicks · {e(v['scope']['currency'])} {t['spend']} spend"
            else:
                extra = " · ".join(
                    display(v[k] or "unclear") for k in ("need", "angle", "hook")
                )
            out.append(
                f"<p>{e(record['revision'])} · {display(record['format'])} · {extra}<br><code>{e(key)}</code></p>"
            )
        out.append("</details></article>")
    out.append(
        '</div></section><section class="box"><h2>Evidence by ad version</h2>'
        '<p class="intro">Feedback counts reviewer responses. Scopes count distinct reporting groups.</p>'
        + _inventory(s["revisions"])
        + '</section><section class="box"><h2>Decision history</h2>'
    )
    for d in s["decisions"]:
        out.append(
            f"<p>{e(d['recorded_on'])} · {display(d['decision'])} · {e(', '.join(d['revisions']))} · <code>{e(d['signal_id'])}</code></p>"
        )
    if not s["decisions"]:
        out.append("<p>No decisions recorded for this scope.</p>")
    out.append("</section><details><summary>Coverage and limits</summary>")
    for u in s["revisions"]:
        out.append(
            f"<p>{e(u['revision_id'])} · {display(', '.join(u['flags']) or 'no extra flags')}</p>"
        )
    out.append(
        f"<p>Unmatched scopes · {len(s['unmatched'])}. {display(', '.join(s['flags']))}</p><p>Comparison bars start at zero and share a scale for each metric and currency. A result never grants approval.</p></details>"
        + "<footer>Supplied rows only · "
        + e(s["context_id"])
        + "</footer></main></html>"
    )
    return "".join(out)
