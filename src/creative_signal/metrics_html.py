"""Static, script-free rendering of the local delivery report."""

import base64
import hashlib
from decimal import Decimal
from html import escape

_STYLE = """
:root{--ink:#133936;--muted:#536962;--lime:#c1f175;--line:#dcded6;--paper:#fffefa}
*{box-sizing:border-box}
body{margin:0;background:#f3f2ea;color:var(--ink);font:15px/1.5 system-ui,sans-serif;overflow-wrap:anywhere}
main,header div{width:min(92%,1210px);margin:auto}
header{background:var(--ink);color:var(--paper)}
header div{padding:18px 0;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
strong{font-size:18px;letter-spacing:-.5px}
small{font:600 12px/1.4 ui-monospace,monospace;letter-spacing:.08em;text-transform:uppercase}
header small{background:var(--lime);color:var(--ink);padding:5px 11px;border-radius:6px}
h1{font:normal clamp(34px,5vw,68px)/1.1 Georgia,serif;letter-spacing:-.05em;margin:38px 0 10px}
h2{font-size:23px;letter-spacing:-.6px;margin:4px 0}
h3{font-size:17px;margin:22px 0 7px}
p,footer{margin:4px 0;color:var(--muted)}
section{margin:24px 0;padding:clamp(16px,2.5vw,32px);border:1px solid var(--line);border-radius:20px;background:var(--paper)}
.scroll{overflow:auto}
table{border-collapse:separate;border-spacing:0;width:100%;font-variant-numeric:tabular-nums;font-size:14px}
th,td{padding:11px 10px;text-align:right;border-bottom:1px solid var(--line)}
th{font-weight:600}
td{white-space:nowrap}
thead th{font-size:13px;background:#eef1e9;vertical-align:bottom}
th:first-child{text-align:left;position:sticky;left:0;min-width:128px;max-width:240px}
tbody th{background:var(--paper)}
tfoot th,tfoot td{font-weight:650;background:#e1f5c9}
summary{padding:12px 0;font-weight:600;cursor:pointer}
details{border-top:1px solid var(--line)}
details:first-of-type{margin-top:12px}
details[open]{padding-bottom:14px}
:focus-visible{outline:3px solid #b45b06;outline-offset:2px}
footer{padding-bottom:32px}
@media print{body{background:white}table,thead th{font-size:9pt}td,th{padding:4px}.scroll{overflow:visible}}
"""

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


def _display(key, value):
    if value is None:
        return "—"
    if key == "outbound_ctr_change_pp":
        return f"{value:+,.3f} pp"
    if key.endswith("_pct"):
        return f"{value:,.3f}%"
    if key == "spend":
        return f"{Decimal(value):,f}"
    if isinstance(value, int):
        return f"{value:,}"
    return f"{value:,.4f}"


def _table(label, columns, rows, totals=None):
    def row(name, values):
        cells = "".join(
            f"<td>{escape(_display(key, values[key]))}</td>" for _, key in columns
        )
        return f'<tr><th scope="row">{escape(name)}</th>{cells}</tr>'

    headers = "".join(f'<th scope="col">{title}</th>' for title, _ in columns)
    body = "".join(row(name, values) for name, values in rows)
    foot = f"<tfoot>{row('All rows', totals)}</tfoot>" if totals else ""
    return (
        '<div class="scroll" tabindex="0"><table>'
        f'<thead><tr><th scope="col">{escape(label)}</th>{headers}</tr></thead>'
        f"<tbody>{body}</tbody>{foot}</table></div>"
    )


def _section(scope, label, zone):
    currency = escape(scope["currency"])
    groups = scope["groups"]
    rows = [
        (
            g["value"]
            if g["value"] is not None
            else "• " + g["status"].replace("_", " "),
            g["totals"],
        )
        for g in groups
    ]
    parts = [
        f"<section><small>{escape(scope['platform'])} · {escape(scope['account_ref'])}</small>",
        f"<h2>{escape(scope['first_day'])} to {escape(scope['last_day'])} · {currency}</h2>",
        f"<p>{escape(scope['objective'])} · {escape(scope['attribution'])} · "
        f"Data through {escape(scope['data_through'])} {escape(zone)}</p>",
        f"<h3>Delivery · {currency}</h3>",
        _table(label, _DELIVERY, rows, scope["totals"]),
        f"<h3>Outcomes · {currency}</h3>",
        _table(label, _OUTCOMES, rows, scope["totals"]),
        f"<h3>Weekly delivery · {currency}</h3>",
        "<p>CTR changes compare consecutive weeks with the same mapped uses and "
        "seven days per use. Changes are in percentage points.</p>",
    ]
    if "primary_result" in scope:
        primary = scope["primary_result"]
        key = primary["metric"]
        shown = (
            _display(key, primary["value"])
            if primary["value"] is not None
            else "Unavailable"
        )
        title = escape(key.replace("_", " ").replace("pct", "%").capitalize())
        parts.insert(3, f"<p><strong>{title} · {escape(shown)}</strong></p>")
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
            f"<details{opened}><summary>{escape(rows[i][0])}</summary>"
            + _table("Week starting", _WEEK, weekly)
            + "</details>"
        )
    return "".join(parts) + "</section>"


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
<body><header><div><strong>Creative Signal Kit</strong><small>Local report</small></div></header>
<main><h1>Performance by {escape(label)}</h1>
<p>Supplied rows only. Coverage and attribution are unverified. Each reporting scope stands alone.</p>
<p>A dash means a measure or comparison is unavailable. Costs use the currency shown in each table.</p>
{sections}
<footer>Duplicate rows excluded · {escape(str(report["duplicate_rows"]))}. Rates use summed counts.
Differences in delivery mix can affect comparisons.</footer></main></body></html>
"""
