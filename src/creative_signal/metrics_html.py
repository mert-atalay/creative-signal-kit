"""Offline, script-free delivery comparisons. Keep scopes and unknowns separate."""

import base64
import hashlib
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from html import escape

_DELIVERY = (
    ("Days", "days"),
    ("Spend", "spend"),
    ("Impressions", "impressions"),
    ("Outbound clicks", "outbound_clicks"),
    ("Outbound CTR", "outbound_ctr_pct"),
    ("CPM", "cpm"),
    ("Cost per click", "cost_per_outbound_click"),
)
_OUTCOMES = (
    ("Inquiries", "inquiries"),
    ("Per 100 clicks", "inquiries_per_100_clicks"),
    ("Cost per inquiry", "cost_per_inquiry"),
    ("Qualified", "qualified_inquiries"),
    ("Qualified share", "qualification_pct"),
    ("Cost per qualified inquiry", "cost_per_qualified_inquiry"),
)
_WEEK = _DELIVERY[:5] + (("CTR change", "outbound_ctr_change_pp"),)
_TITLES = {field: name for name, field in _DELIVERY + _OUTCOMES}
_TITLES["qualified_inquiries"] = "Qualified inquiries"
_MONEY = {
    "spend",
    "cpm",
    "cost_per_outbound_click",
    "cost_per_inquiry",
    "cost_per_qualified_inquiry",
}

# These labels come from the fixed column definitions, never from the input report.
_MOBILE_LABELS = "\n".join(
    f'.{kind} td:nth-child({i})::before{{content:"{name}"}}'
    for kind, columns in (
        ("delivery", _DELIVERY),
        ("outcomes", _OUTCOMES),
        ("weekly", _WEEK),
    )
    for i, (name, _) in enumerate(columns, 2)
)

_STYLE = (
    """
:root{--dark:#0d332e;--ink:#153b36;--muted:#50685f;--lime:#c0f578;--line:#d6ded4;--paper:#fffefa;--green:#0f745d;--bg:#f5f5ef}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
main,header div{width:min(93%,1240px);margin:auto}
header{background:var(--dark);color:var(--paper)}
header div,.scope,.box-title,.label,summary{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
header div{padding:15px 0;min-height:65px}
header strong{display:flex;align-items:center;gap:10px;font-size:19px;letter-spacing:-.55px}
header svg{color:var(--lime)}
small{font:600 12px/1.4 ui-monospace,monospace;letter-spacing:.06em;text-transform:uppercase}
header small{background:var(--lime);color:var(--dark);font-size:11px;padding:5px 10px;border-radius:6px}
h1{font:normal clamp(34px,4.4vw,53px)/1.12 Georgia,serif;letter-spacing:-.035em;margin:31px 0 8px}
h2{font-size:21px;line-height:1.2;letter-spacing:-.45px;margin:0}
h3{font-size:19px;line-height:1.25;letter-spacing:-.35px;margin:0}
p,footer{margin:4px 0;color:var(--muted)}
section{margin:19px 0 35px;border-top:1px solid var(--line)}
.scope{padding:17px 0}.scope small{display:block;color:var(--green);margin-bottom:5px}
.scope p{margin:0;font-size:14px;text-align:right}.scope time{display:block}
.kpis,.plots{display:grid;gap:13px;grid-template-columns:repeat(4,minmax(0,1fr))}
.kpi,figure,.box{background:var(--paper);border:1px solid var(--line);border-radius:15px;min-width:0}
.kpi{padding:17px 19px;color:var(--muted);font-size:14px;font-weight:550;display:flex;flex-direction:column;justify-content:space-between}
.kpi b{display:block;font-size:clamp(22px,2.25vw,31px);color:var(--dark);letter-spacing:-.9px;line-height:1.16;margin-top:10px}
.kpi:first-child{background:var(--dark);color:#eaf4ed;border-color:var(--dark)}
.kpi:first-child b{color:var(--lime)}
.plots{grid-template-columns:repeat(2,minmax(0,1fr));margin-top:13px}
figure{margin:0;padding:18px 20px}
figcaption{margin-bottom:12px;font-weight:650;font-size:16px}
.label{font-size:14px;margin-bottom:6px;gap:2px 9px}
.label span{font-weight:560}.label b{color:var(--dark)}
.track{display:block;width:100%;height:10px;margin-bottom:12px;border-radius:3px;overflow:hidden;background:#e8eee7;color:var(--green)}
.track:last-of-type{margin-bottom:0}
figure:nth-child(2) .track{color:#946021}
figure p,.hint{font-size:13px}
figure p{margin:12px 0 0}
.box{margin-top:16px;padding:19px 20px}
.box-title{margin-bottom:13px}
.box-title .hint{margin:0}
.scroll{overflow:auto}
table{border-collapse:separate;border-spacing:0;width:100%;font-size:14px}
th,td{padding:11px 12px;text-align:right;border-bottom:1px solid var(--line)}
th{font-weight:600}
td{white-space:nowrap}
thead th{font-size:13px;background:#edf2eb;vertical-align:bottom;overflow-wrap:normal}
thead th:first-child{border-top-left-radius:8px}
thead th:last-child{border-top-right-radius:8px}
th:first-child{text-align:left;max-width:245px;min-width:110px}
tbody th{background:var(--paper)}
tbody tr:hover td,tbody tr:hover th{background:#f2f7ef}
tfoot th,tfoot td{font-weight:650;background:#e2efde;border-bottom:0}
tfoot th{border-radius:0 0 0 8px}tfoot td:last-child{border-bottom-right-radius:8px}
summary{font-weight:600;cursor:pointer;list-style:none;padding:14px 3px}
summary::-webkit-details-marker{display:none}
summary:hover{color:var(--green)}
summary::after{content:"+";font-size:20px;line-height:1;color:var(--green)}
details[open] summary::after{content:"−"}
details{border-top:1px solid var(--line)}
details[open]{padding-bottom:9px}
details:last-child:not([open]) summary{padding-bottom:0}
summary .hint{margin-left:auto;font-weight:450;color:var(--muted)}
:focus-visible{outline:3px solid #a95a13;outline-offset:-3px}
footer{padding-bottom:32px;font-size:14px}
@media(max-width:960px){
.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}
.scope p{text-align:left}.scope{align-items:start;flex-direction:column}
.scope time{display:inline}.scope time::before{content:" · "}
section{margin-top:14px}
.box{padding:15px}.box-title{gap:5px}
table,thead,tbody,tfoot{display:block}
thead{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
tbody,tfoot{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
tbody tr:only-child,tfoot tr{grid-column:1/-1}
tr{display:block;min-width:0}
tbody tr{background:#f3f6ef;border-radius:9px}
th:first-child{display:block;max-width:none;min-width:0}
tbody th,tbody tr:hover td,tbody tr:hover th{background:transparent}
tbody th,tfoot th{padding:10px 12px;border-bottom:1px solid var(--line);font-size:15px}
td{display:flex;flex-wrap:wrap;gap:2px 10px;justify-content:space-between;white-space:normal;padding:5px 12px;border:0}
td::before{color:var(--muted);font-size:13px;font-weight:450}
th+td{padding-top:9px}td:last-child{padding-bottom:11px}
tfoot{margin-top:10px}tfoot th:first-child{border-radius:9px 9px 0 0}
tfoot td:last-child{border-radius:0 0 9px 9px}
"""
    + _MOBILE_LABELS
    + """
}
@media(max-width:620px){
main,header div{width:92%}h1{margin-top:21px}
header strong{font-size:17px}header small{font-size:10px}
.kpis,.plots,tbody{gap:9px}.plots{margin-top:9px}
.kpi{padding:12px;font-size:13px}.kpi b{font-size:clamp(19px,5.4vw,25px);letter-spacing:-.6px}
.plots,tbody{grid-template-columns:1fr}
figure{padding:14px}figcaption{margin-bottom:8px}
.scope{gap:7px;padding:15px 0}.scope time{display:block}.scope time::before{content:""}
section{margin-bottom:21px}.box{margin-top:10px;padding:13px}
summary{padding:13px 0;gap:5px}.box-title h3{font-size:18px}
}
@media print{
body{background:#fff;font-size:10pt}main,header div{width:100%}
thead,table thead{display:table-header-group;position:static;clip-path:none;width:auto;height:auto}
table{display:table}tbody{display:table-row-group}tfoot{display:table-footer-group}
tr{display:table-row}table th:first-child,td,th{display:table-cell;padding:4px;font-size:8pt}
td::before,summary::after{display:none}.scroll{overflow:visible}.kpi,figure,tr{break-inside:avoid}
header,header small,.kpi:first-child,.kpi:first-child b{color:var(--dark);background:white}
details::details-content{display:block;content-visibility:visible}
}
"""
)

_LOGO = """<svg aria-hidden="true" width="32" height="23" viewBox="0 0 32 22">
<path d="M2 10v2m5-7v12m6-16v20m6-17v14m6-11v8m5-5v2" stroke="currentColor" stroke-width="2.8" stroke-linecap="round"/></svg>"""


def _display(key, value):
    if value is None:
        return "—"
    precision = 6 if 0 < abs(Decimal(str(value))) < Decimal("0.001") else 3
    if key == "outbound_ctr_change_pp":
        return f"{value:+,.{precision}f} pp"
    if key.endswith("_pct"):
        return f"{value:,.{precision}f}%"
    if key in _MONEY:
        amount = Decimal(str(value))
        if 0 < amount < Decimal("0.01"):
            return f"{amount:,.6f}".rstrip("0")
        return f"{amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"
    if isinstance(value, int):
        return f"{value:,}"
    return f"{value:,.2f}"


def _number(key, value, currency):
    text = escape(_display(key, value))
    return f"{currency} {text}" if value is not None and key in _MONEY else text


def _name(name):
    return escape(name[:1].upper() + name[1:].replace("_", " "))


def _table(label, columns, rows, kind, totals=None):
    def row(name, values):
        cells = "".join(
            f"<td>{escape(_display(key, values[key]))}</td>" for _, key in columns
        )
        return (
            f'<tr><th scope="row" title="{escape(name)}">{_name(name)}</th>{cells}</tr>'
        )

    headers = "".join(f'<th scope="col">{title}</th>' for title, _ in columns)
    body = "".join(row(name, values) for name, values in rows)
    foot = f"<tfoot>{row('All rows', totals)}</tfoot>" if totals else ""
    return (
        f'<div class="scroll" role="region" aria-label="{escape(kind.capitalize())} by {escape(label)}" tabindex="0"><table>'
        f'<thead><tr><th scope="col">{escape(label)}</th>{headers}</tr></thead>'
        f"<tbody>{body}</tbody>{foot}</table></div>"
    )


def _plots(groups, volume, cost, currency):
    """Only compare identified groups. Missing outcomes cannot stand for zero."""
    mapped = [
        g
        for g in groups
        if g["status"] == "mapped"
        and g["value"] not in (None, "unclear", "inapplicable")
    ]
    if len(mapped) < 2:
        return ""
    # Limit the visual summary to the highest spend. Tables always keep every row.
    chosen = sorted(mapped, key=lambda g: -Decimal(g["totals"]["spend"]))[:5]
    caption = "Highest spend first" if len(mapped) <= 5 else "Five highest-spend groups"

    def chart(key, note):
        values = [group["totals"][key] for group in chosen]
        maximum = max((v for v in values if v is not None), default=None)
        items = []
        for group, value in zip(chosen, values):
            items.append(
                f'<div class="label"><span>{_name(group["value"])}</span>'
                f"<b>{_number(key, value, currency)}</b></div>"
            )
            if value is not None:
                width = 100 * value / maximum if maximum else 0
                items.append(
                    '<svg aria-hidden="true" class="track">'
                    f'<rect width="{width:.5f}%" height="10" fill="currentColor"/></svg>'
                )
            else:
                items.append('<svg class="track" aria-hidden="true"></svg>')
        return f"<figure><figcaption>{_TITLES[key]}</figcaption>{''.join(items)}<p>{note}</p></figure>"

    costs = [group["totals"][cost] for group in chosen]
    explanation = (
        "No recorded result to divide spend by"
        if all(value is None for value in costs)
        else "Spend divided by " + _TITLES[volume].lower()
    )
    return (
        f'<div class="plots">{chart(volume, caption)}{chart(cost, explanation)}</div>'
    )


def _section(scope, label, zone):
    from .metrics import group_label

    suffix = " · " + escape(group_label(scope)) if group_label(scope) else ""
    currency = escape(scope["currency"])
    groups = scope["groups"]
    totals = scope["totals"]
    rows = [
        (
            g["value"]
            if g["value"] is not None
            else "• " + g["status"].replace("_", " "),
            g["totals"],
        )
        for g in groups
    ]
    # Show only outcomes with complete denominators for this reporting scope.
    if totals["qualified_inquiries"] is not None:
        volume, cost = "qualified_inquiries", "cost_per_qualified_inquiry"
    elif totals["inquiries"] is not None:
        volume, cost = "inquiries", "cost_per_inquiry"
    else:
        volume, cost = "outbound_clicks", "cost_per_outbound_click"
    primary = scope.get("primary_result", {}).get("metric", cost)
    kpis = list(
        dict.fromkeys(
            (primary, "spend", "outbound_ctr_pct", volume, cost, "impressions")
        )
    )[:4]
    cards = "".join(
        f'<div class="kpi">{_TITLES[key]}<b>{_number(key, totals[key], currency)}</b></div>'
        for key in kpis
    )
    first, last = (date.fromisoformat(scope[k]) for k in ("first_day", "last_day"))
    parts = [
        '<section><div class="scope">',
        f"<div><small>{escape(scope['platform'])} · {escape(scope['account_ref'])}{suffix}</small>",
        f"<h2>{first.day} {first:%b %Y} – {last.day} {last:%b %Y}</h2></div>",
        f"<p>{escape(scope['objective'])} · {escape(scope['attribution'])}"
        f"""<time datetime="{escape(scope["data_through"])}">Data through {escape(scope["data_through"])} {escape(zone)}</time></p></div>""",
        f'<div class="kpis">{cards}</div>',
        _plots(groups, volume, cost, currency),
    ]
    for kind, title, columns in (
        ("delivery", "Delivery", _DELIVERY),
        ("outcomes", "Outcomes", _OUTCOMES),
    ):
        parts.append(
            f'<div class="box {kind}"><div class="box-title"><h3>{title} · {currency}</h3></div>'
            + _table(label, columns, rows, kind, totals)
            + "</div>"
        )
    parts.append(
        f'<div class="box weekly"><div class="box-title"><h3>Weekly delivery · {currency}</h3>'
        '<p class="hint">CTR change is in percentage points for matching uses in consecutive full weeks.</p></div>'
    )
    for i, group in enumerate(groups):
        weekly = [
            (
                week["monday"] + ("" if week["balanced"] else " · partial"),
                dict(
                    week["totals"],
                    outbound_ctr_change_pp=week["outbound_ctr_change_pp"],
                ),
            )
            for week in group["weeks"]
        ]
        opened = " open" if i == 0 else ""
        parts.append(
            f'<details{opened}><summary>{_name(rows[i][0])}<span class="hint">{len(weekly)} week{"s" if len(weekly) != 1 else ""}</span></summary>'
            + _table("Week starting", _WEEK, weekly, "weekly")
            + "</details>"
        )
    return "".join(parts) + "</div></section>"


def render_metrics(report: dict) -> str:
    """Escape all dynamic labels. The only permitted embedded resource is the CSS."""
    digest = base64.b64encode(hashlib.sha256(_STYLE.encode()).digest()).decode()
    label = report["split"].replace("_", " ")
    sections = "".join(
        _section(scope, label.capitalize(), report["timezone"])
        for scope in report["scopes"]
    )
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'sha256-{digest}'">
<title>Creative Signal Kit · Delivery</title>
<style>{_STYLE}</style></head>
<body><header><div><strong>{_LOGO}Creative Signal Kit</strong><small>Local report</small></div></header>
<main><h1>Performance by {escape(label)}</h1>
<p>All supplied rows contribute to the totals. Coverage and attribution are unverified. Each scope stands alone.</p>
{sections}
<footer>Duplicate rows excluded · {escape(str(report["duplicate_rows"]))}. A dash means unavailable. Rates use summed counts. Costs use the table currency. The mix of ads can affect comparisons.</footer></main></body></html>
"""
