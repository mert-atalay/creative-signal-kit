"""Script-free, self-contained summary of a private evidence snapshot."""

import hashlib
import base64
from html import escape as e
from .metrics_html import _STYLE


def display(x):
    return e(str(x).replace("outbound_ctr_pct", "outbound CTR").replace("_", " "))


def render(s, items):
    css = (
        _STYLE
        + """
    .grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
    article{background:var(--paper);border:1px solid var(--line);padding:18px;border-radius:15px}
    main>.grid{margin-top:16px}article b{font-size:34px;display:block;letter-spacing:-1px}
    article:last-child{background:var(--ink);color:var(--lime)}
    header small{color:#133936}.finding{padding:18px 0;border-top:1px solid var(--line)}
    .pill{color:#185544;background:#e1f3d8;border-radius:8px;padding:4px 9px;display:inline-block}
    h3{margin:10px 0}p{max-width:88ch}code{font-size:12px}details p{margin:10px 0}
    @media(max-width:670px){.grid{grid-template-columns:1fr 1fr;gap:8px}article:last-child{grid-column:span 2}}
    """
    )
    digest = base64.b64encode(hashlib.sha256(css.encode()).digest()).decode()
    out = [
        f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'sha256-{digest}'; base-uri 'none'">
    <title>Creative context</title><style>{css}</style>
    <header><div><strong>Creative Signal Kit</strong><small>{e(items[0])}</small></div></header>
    <main><h1>Creative context</h1><p>{e(items[1])} · {e(s["location_filter"] or "All markets")}</p>
    <div class="grid"><article><small>With delivery</small><b>{sum(bool(r["scopes"]) for r in s["revisions"])}</b></article>
    <article><small>Decisions</small><b>{len(s["decisions"])}</b></article>
    <article><small>Open suggestions</small><b>{sum(not r["decision"] for r in s["suggestions"])}</b></article></div>
    <section><h2>What to check next</h2><p>These comparisons describe observed differences. Test one change at a time. No result grants approval.</p>"""
    ]
    if not s["suggestions"]:
        out.append(
            "<p>There are no eligible suggestions. Check missing evidence, comparable windows and input scope.</p>"
        )
    for r in s["suggestions"]:
        label = r["decision"]["decision"] if r["decision"] else "open"
        out.append(
            f'<div class="finding"><small>{display(r["market"])} · {display(r["classification"])} · {display(label)}</small>'
        )
        cmp = r["comparison"]
        if cmp:
            context = next(
                s["evidence"][k] for k in r["evidence"] if k.startswith("fact-")
            )["scope"]
            suffix = "%" if cmp["metric"].endswith("pct") else " " + context["currency"]
            out.append(
                f"<h3>{display(cmp['reference'])} {cmp['reference_value']:.2f}{e(suffix)} vs {display(cmp['peer'])} {cmp['peer_value']:.2f}{e(suffix)}</h3><p>{display(cmp['metric'])} · {context['first_day']} to {context['last_day']} · data through {context['data_through']} · {e(context['timezone'])}</p>"
            )
        out.append(
            "<p>"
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
                f"<p>{display(record['revision'])} · {display(record['format'])} · {extra}<br><code>{e(key)}</code></p>"
            )
        out.append("</details></div>")
    out.append(
        '</section><section><h2>Evidence by revision</h2><div class="scroll"><table><thead><tr><th>Revision</th><th>Location</th><th>Status</th><th>Need</th><th>Angle</th><th>Events</th><th>Scopes</th></tr></thead><tbody>'
    )
    for row in s["revisions"]:
        value = lambda k: row["tags"].get(k, {}).get("value", "unknown")
        fields = [
            row["location_id"],
            row["status"],
            value("need"),
            value("angle"),
            sum(row["feedback"].values()),
            len(row["scopes"]),
        ]
        out.append(
            "<tr><th>"
            + display(row["revision_id"])
            + "</th>"
            + "".join("<td>" + display(v) + "</td>" for v in fields)
            + "</tr>"
        )
    out.append("</tbody></table></div><details><summary>Coverage and limits</summary>")
    for u in s["revisions"]:
        out.append(
            f"<p>{display(u['revision_id'])} · {display(', '.join(u['flags']) or 'no extra flags')}</p>"
        )
    out.append(
        f"<p>Unmatched scopes · {len(s['unmatched'])}. {display(', '.join(s['flags']))}</p></details></section><section><h2>Decision history</h2>"
    )
    for d in s["decisions"]:
        out.append(
            f"<p>{d['recorded_on']} · {display(d['decision'])} · {display(', '.join(d['revisions']))} · <code>{e(d['signal_id'])}</code></p>"
        )
    if not s["decisions"]:
        out.append("<p>No decisions recorded for this scope.</p>")
    out.append(
        "</section><footer>Private export · Supplied rows only · "
        + e(s["context_id"])
        + "</footer></main></html>"
    )
    return "".join(out)
