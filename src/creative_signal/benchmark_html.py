"""Readable offline model comparison. No inputs or raw labels in the page."""

import base64
import hashlib
from html import escape

from .metrics_html import _LOGO, _STYLE


def _rate(value):
    return "—" if value is None else f"{value:.1%}"


def _score(name, value):
    # Every score is a fraction of its own denominator. Unknowns get no bar.
    line = ""
    if value is not None:
        line = (
            '<svg aria-hidden="true" width="100%" height="5" viewBox="0 0 100 5" preserveAspectRatio="none">'
            '<rect width="100" height="5" fill="#dae6de"/>'
            f'<rect width="{value * 100:.4f}" height="5" fill="#22775f"/></svg>'
        )
    return f'<span class="score"><span>{name}</span>{_rate(value)}{line}</span>'


def _row(field, method, fmt, result, goal):
    def lowest(key):
        vals = [record[key] for record in result["runs"]]
        return None if None in vals else min(vals)

    gates = result["gates"]
    status = next((s for s in ("below", "pending") if s in gates.values()), "met")
    family_count = result["families"]
    families = "family" if family_count == 1 else "families"
    header = (
        f'<span class="test">{field}<span>{escape(method)} · {escape(fmt)} · {family_count} {families}</span></span>'
        f'<span class="badge {status}">{status.title()}</span>'
    )
    stats = [
        ("Coverage", lowest("coverage")),
        ("Label match", lowest("accuracy")),
        ("Human-supported", lowest("supported_accuracy")),
        ("Stable", result["stability"]),
    ]
    scores = "".join(_score(name, value) for name, value in stats)
    checks = "".join(
        f'<span class="badge {state}">{escape(k.replace("_", " "))} · {state}</span>'
        for k, state in gates.items()
    )
    trials = "".join(
        f"<li>{t['matching']} matched of {t['answerable']} answerable · {t['unchecked_matches']} awaiting evidence review · {t['missing']} missing · {t['malformed']} malformed</li>"
        for t in result["runs"]
    )
    return (
        f'<details class="trial"><summary>{header}{scores}</summary>'
        f'<div class="checks"><p>{escape(goal)}</p><div class="meter">{checks}</div>'
        f"<p>{result['stable']} stable · {result['changed']} changed · {result['incomplete']} incomplete</p>"
        f'<ol aria-label="Trials">{trials}</ol></div></details>'
    )


def show(report):
    css = (
        _STYLE
        + """
    .box h2+p{margin:6px 0 13px}
    .box+.box{margin-top:0}
    .trial:last-child:not([open]) summary{padding-bottom:14px}
    .guide span{overflow-wrap:normal}
    .trial summary .test{min-width:0}
    .badge{border-radius:6px;padding:4px 9px;font-size:13px;font-weight:600;display:inline-block}
    .pending{background:#fff1c4;color:#674300}.below{background:#ffdfce;color:#863408}.met{background:#dbf4c9;color:#19512f}
    .meter{display:flex;gap:6px;flex-wrap:wrap;margin:12px 0}
    .trial summary,.guide{display:grid;align-items:center;grid-template-columns:minmax(164px,2fr) repeat(4,minmax(128px,1fr)) 80px 18px;gap:clamp(10px,2vw,30px)}
    .guide{background:#edf1e9;border-radius:9px;padding:10px 12px;margin-top:18px;color:var(--muted);font-size:13px;font-weight:600}
    .trial:first-of-type{margin-top:8px;border:0}
    .trial summary{list-style:none;cursor:pointer;padding:14px 12px;font-variant-numeric:tabular-nums}
    .trial summary:hover,.trial[open] summary{background:#f1f5ee;border-radius:8px}
    .trial summary::after{content:"+";font-size:21px;color:var(--ink);text-align:center}
    .trial[open] summary::after{content:"−"}
    .trial summary .badge{grid-row:1;grid-column:6;justify-self:start}
    .test>span,.score>span{display:block;font:normal 13px/1.4 system-ui;color:var(--muted);margin-top:3px}
    .score{max-width:100%;min-width:0}.score svg{border-radius:5px;display:block;margin:4px 0}
    .score>span{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
    .checks{padding:10px 12px;font-size:14px}.checks ol{padding-left:22px;color:var(--muted);margin-bottom:0}
    section p{max-width:100ch}.hint{font-size:14px}
    @media(max-width:1110px){
      .guide{display:none}.trial:first-of-type{margin-top:14px;border-top:1px solid var(--line)}
      .trial summary{grid-template-columns:repeat(4,1fr);gap:10px 16px;padding:16px 4px}
      .trial summary .test{grid-area:1/1/2/3}
      .trial summary .badge{grid-area:1/3/2/5;justify-self:end;margin-right:32px}
      .trial summary::after{grid-area:1/4/2/5;justify-self:end}
      .score>span{position:static;clip-path:none;width:auto;height:auto;margin:0 0 3px}
    }
    @media(max-width:660px){
      .trial summary{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 14px}
      .trial summary .test{grid-column:1/3;padding-right:106px}
      .trial summary .badge,.trial summary::after{grid-column:2/3}
      .trial summary .badge{margin-right:24px}
      .score>span{font-size:12px}
      .checks{padding:8px 0}
    }
    """
    )
    digest = base64.b64encode(hashlib.sha256(css.encode()).digest()).decode()
    artificial = any(v["source"] == "synthetic" for v in report["methods"].values())
    rows = []
    for field, spec in report["criteria"]["fields"].items():
        if spec["kind"] != "judged":
            continue
        name = escape(
            field.split(".")[-1].replace("_", " ").capitalize().replace("cta", "CTA")
        )
        for method, info in report["methods"].items():
            for fmt, result in info["fields"].get(field, {}).items():
                rows.append(_row(name, method, fmt, result, spec["goal"]))
    measured = ""
    if report["measured"]:
        r = report["measured"]["geometry.text_area"]
        measured = f"""<section class="box"><h2>Measured text coverage</h2><p>{_rate(r["mean_area_fraction"])} mean area · {r["measured"]} images measured · {r["missing"]} missing. Human or layer bounds only. Overlapping areas count once.</p></section>"""
    body = (
        '<div class="guide" aria-hidden="true"><span>Field and method</span><span>Coverage</span><span>Label match</span><span>Human-supported</span><span>Stable</span><span>Checks</span></div>'
        + "".join(rows)
        if rows
        else "<p>No field results are available for this split.</p>"
    )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'sha256-{digest}'; base-uri 'none'">
    <title>Field benchmark · Creative Signal Kit</title><style>{css}</style></head><body>
    <header><div><strong>{_LOGO}Creative Signal Kit</strong><small>{"Synthetic trial" if artificial else "Private benchmark"}</small></div></header>
    <main><h1>Can we trust these tags?</h1>
    <p>{report["units"]} units · {escape(report["comparison"])} comparison · {escape(report["split"])} split · three trials per method</p>
    <section class="box"><h2>Field results</h2>
    <p>Select a row to inspect its checks. Scores use the weakest run. Stability requires agreement across all three trials.</p>
    {body}<p class="hint">Below means a target was missed. Pending means more evidence is needed. A dash means a run lacks a denominator.</p></section>
    {measured}<footer>Point estimates only. Check uncertainty and review the supporting evidence before adopting a method.</footer></main></body></html>"""
