"""A self-contained, read-only report for frozen pair comparisons."""

from base64 import b64encode
from hashlib import sha256
from html import escape

from .calibration import HASH

_NAMES = {
    "visual": ("Artwork", "Visual similarity"),
    "message": ("Message", "Supplied copy"),
    "joint": ("Whole ad", "Artwork and copy together"),
    HASH: ("Image reuse", "Closest pair of image fingerprints"),
}
_BADGES = {
    "abstain": "Abstain",
    "example_only": "Example only",
    "review": "Human review",
}
_ERRORS = {
    "miss": "Missed match",
    "false_alarm": "False alarm",
    "missing_score": "Missing score",
}

_STYLE = """
:root{--ink:#173b36;--dark:#0d332e;--muted:#506a62;--lime:#c0f578;--paper:#fffefa;--bg:#f5f5ef;--line:#d3ddd3;--teal:#0b7258;--rust:#914318}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.46 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
main,header>div{width:min(93%,1250px);margin:auto}
header{background:var(--dark);color:var(--paper)}
header>div,.spread,.word,.metrics,.metric,.heading{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header>div,.spread,.metric,.heading{justify-content:space-between}
header>div{min-height:64px;padding:14px 0}
.word{font-size:19px;font-weight:660;letter-spacing:-.5px}.word svg{color:var(--lime)}
.badge,.cap,.status{font:650 11px/1.4 ui-monospace,monospace;letter-spacing:1px;text-transform:uppercase}
.badge,.status{padding:4px 8px;border-radius:5px;background:var(--lime);color:var(--dark)}
.cap{color:var(--teal)}.status{color:#14583f;background:#dff1e2}
.abstain{color:var(--rust);background:#ffedd9}
h1,h2,p{margin:0}h1{font:400 clamp(37px,4.4vw,54px)/1.08 Georgia,serif;letter-spacing:-1.9px;margin-bottom:8px}
h2{font-size:23px;letter-spacing:-.65px}
main{padding:28px 0 45px}
.heading{align-items:end;gap:20px;margin-bottom:19px}
.metrics{gap:20px}.metrics div{font-size:13px;color:var(--muted);border-left:1px solid #c3d2c8;padding-left:14px}
.metrics b{display:block;font-size:28px;line-height:1.05;color:var(--ink);margin-bottom:4px;letter-spacing:-1px}
.note{border-radius:12px;background:#e4efe4;padding:13px 17px;margin:12px 0 17px}
.cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;align-items:start}
article,.method{border:1px solid var(--line);background:var(--paper);border-radius:15px;padding:17px 21px}
.muted,footer,small{color:var(--muted);font-size:13px}
.cut{margin-top:10px}.cut strong{font-size:22px;letter-spacing:-.5px}
.cut .cap{margin-right:10px}.cut>div{display:flex;align-items:center;flex-wrap:wrap}
table{width:100%;border-collapse:collapse;table-layout:fixed;text-align:left;margin:13px 0 9px}
th,td{padding:5px 8px;vertical-align:middle}
th:first-child{padding-left:0;width:26%}td:last-child{padding-right:0}
thead{border-bottom:1px solid var(--line)}
thead th{font-size:13px;color:var(--muted);font-weight:560}
tbody th{font-weight:550;font-size:14px}
.metric{font-size:14px;gap:2px}
.metric svg{width:100%;height:6px;display:block;margin:3px 0;border-radius:6px}
svg .track{fill:#e2e8e1}.score{fill:#42826d}.low{fill:#b75c29}
.summary{padding:10px 12px;background:#eef4ec;border-radius:8px;font-size:14px}
.caution{color:#80390f;background:#fff1e3}
details{border-top:1px solid var(--line);margin-top:13px;padding-top:11px}
summary{color:var(--teal);font-size:14px;font-weight:620;cursor:pointer}
summary:focus-visible{outline:3px solid #99520f;outline-offset:4px}
details p,li{margin:8px 0;font-size:14px}
ul{margin:6px 0;padding-left:18px}
.log{padding:9px 0;border-top:1px solid var(--line)}
.log p{margin:3px 0}.method{margin-top:17px}
code{font-size:.9em}footer{margin-top:15px}
@media(max-width:950px){.cards{grid-template-columns:1fr}main{max-width:700px}.heading{align-items:start}}
@media(max-width:530px){main{padding-top:21px}article,.method{padding:14px}.metrics{gap:12px}.metrics div{padding-left:8px;font-size:12px}.metrics b{font-size:23px}.metric small{font-size:12px}.metric{flex-direction:column;align-items:start}
th,td{padding:5px 4px}th:first-child{width:31%}thead th,tbody th{font-size:12px}.cut{gap:2px 12px}.cut strong{font-size:19px}.note{font-size:14px}.word{font-size:18px}}
@media print{.cards{display:block}article{margin:12px 0;break-inside:avoid}*{print-color-adjust:exact}}
"""


def _pct(value):
    if value is None:
        return "Unknown"
    return f"{value * 100:.1f}".removesuffix(".0") + "%"


def _cell(row, key):
    if row is None:
        return '<td class="muted">Sealed</td>'
    rate = row[key]
    good = row["true_positive"]
    denominator = (
        good + row["false_positive"]
        if key == "precision"
        else row["positive"]["labelled"]
    )
    cls = "low" if key in row["failed_checks"] else "score"
    bar = (
        ""
        if rate is None
        else (
            '<svg aria-hidden="true" viewBox="0 0 100 6" preserveAspectRatio="none">'
            '<rect class="track" width="100" height="6"/>'
            f'<rect class="{cls}" width="{rate * 100:.5f}" height="6"/></svg>'
        )
    )
    count = f"{good} / {denominator}" if denominator else "No cases"
    return f'<td><div class="metric"><b>{_pct(rate)}</b><small>{count}</small></div>{bar}</td>'


def _counts(row):
    if not row:
        return "Sealed"
    pos, neg = row["positive"], row["negative"]
    return f"{pos['scored'] + neg['scored']} / {pos['labelled'] + neg['labelled']}"


def _diagnosis(row):
    if row is None:
        return "No development cutoff passed. Test results stay sealed."
    flags = []
    for key, label in (
        ("false_positive", "false alarm"),
        ("false_negative", "missed match"),
    ):
        count = row[key]
        if count:
            flags.append(
                f"{count} {label}"
                + ("" if count == 1 else "es" if label.endswith("match") else "s")
            )
    missing = sum(
        row[k]["labelled"] - row[k]["scored"] for k in ("positive", "negative")
    )
    if missing:
        flags.append(f"{missing} missing score" + ("s" if missing != 1 else ""))
    if not flags:
        flags.append("no errors among scored pairs")
    if row["failed_checks"]:
        flags.append("checks failed")
    return "Held-out test · " + " · ".join(flags)


def _log(title, row):
    checks = ", ".join(escape(name.replace("_", " ")) for name in row["failed_checks"])
    issues = []
    for pair in row.get("review_pairs", ()):
        reason = _ERRORS[pair["reason"]]
        expected = "match" if pair["expected_match"] else "different"
        score = "unknown" if pair["score"] is None else str(pair["score"])
        issues.append(
            f"<li>{reason} · <code>{escape(pair['left'])}</code> and "
            f"<code>{escape(pair['right'])}</code> · expected {expected} · score {escape(score)}</li>"
        )
    positive, negative = row["positive"], row["negative"]
    return (
        f'<div class="log"><b>{title} · cutoff {escape(str(row["threshold"]))}</b>'
        f"<p>Precision {_pct(row['precision'])} · Recall {_pct(row['recall'])} · "
        f"False alarm rate {_pct(row['false_positive_rate'])} · Error cost {row['cost']}</p>"
        f'<p class="muted">{positive["scored"]} of {positive["labelled"]} matches scored '
        f"({positive['families']} families), {negative['scored']} of {negative['labelled']} "
        f"nonmatches scored ({negative['families']} families). Unlabelled pairs · {row['unlabelled']}</p>"
        + (f"<p>Checks missed · {checks}</p>" if checks else "")
        + ("<ul>" + "".join(issues) + "</ul>" if issues else "")
        + "</div>"
    )


def _card(channel, values):
    title, description = _NAMES[channel]
    state = values["status"]
    badge = _BADGES[state]
    test = values.get("test")
    current = values["current_development"]
    dev = values.get("development", current)
    title_dev = "Development" if test else "Current rule"
    operator = "≤" if channel == HASH else "≥"
    unit = " bits" if channel == HASH else ""
    candidate = values["candidate"]
    cutoff = "None" if candidate is None else f"{operator} {candidate}{unit}"
    cls = "caution" if state == "abstain" else ""
    explanation = (
        f"<p>{escape(values['space'])} · {values['dimensions']} dimensions</p>"
        if "space" in values
        else ""
    )
    if test:
        explanation += _log("Held-out test", test) + _log("Development", dev)
        explanation += _log("Current rule on the same test", values["current_test"])
    else:
        explanation += "<p>The table shows the existing development rule. No candidate qualified.</p>"
        explanation += _log("Current rule on development", current)
    return f"""<article>
    <div class="spread"><h2>{title}</h2><span class="status {state}">{badge}</span></div>
    <p class="muted">{description}</p>
    <div class="spread cut"><div><span class="cap">Candidate</span><strong>{escape(cutoff)}</strong></div>
    <small>Current {operator} {escape(str(current["threshold"]))}{unit}</small></div>
    <table aria-label="{title} comparison">
    <thead><tr><th scope="col">Measure</th><th scope="col">{title_dev}</th><th scope="col">Held-out test</th></tr></thead>
    <tbody><tr><th scope="row">Precision</th>{_cell(dev, "precision")}{_cell(test, "precision")}</tr>
    <tr><th scope="row">Recall</th>{_cell(dev, "recall")}{_cell(test, "recall")}</tr>
    <tr><th scope="row">Pairs scored</th><td>{_counts(dev)}</td><td>{_counts(test)}</td></tr></tbody>
    </table><p class="summary {cls}">{_diagnosis(test)}</p>
    <details><summary>Inspect pairs and the current rule</summary>{explanation}</details>
    </article>"""


def render_calibration(result):
    """Render the frozen comparison locally, with no adjustable test controls."""
    synthetic = result["synthetic"]
    badge = "Synthetic example" if synthetic else "Private calibration"
    text = (
        "<strong>Practice data.</strong> These fingerprints, scores and labels are invented. "
        "Do not copy the cutoffs into a live workflow."
        if synthetic
        else "<strong>Review before use.</strong> Check independent source families and sample uncertainty. "
        "No rule has changed."
    )
    counts = result["pair_counts"]
    criteria = result["criteria"]
    abstain = sum(v["status"] == "abstain" for v in result["channels"].values())
    cards = "".join(_card(key, value) for key, value in result["channels"].items())
    style = b64encode(sha256(_STYLE.encode()).digest()).decode()
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'sha256-{style}'">
<title>Similarity cutoffs · Creative Signal Kit</title><style>{_STYLE}</style></head>
<body><header><div><div class="word"><svg width="32" height="23" viewBox="0 0 32 22" aria-hidden="true">
<path d="M2 10v2m5-7v12m6-16v20m6-17v14m6-11v8m5-5v2" stroke="currentColor" stroke-width="2.8" stroke-linecap="round"/></svg>
Creative Signal Kit</div><span class="badge">{badge}</span></div></header>
<main><div class="heading"><div><h1>Similarity cutoffs</h1>
<p>Choose a cutoff on development pairs. Check it once on unseen pairs.</p></div>
<div class="metrics"><div><b>{counts["development"]}</b>Development pairs</div><div><b>{counts["test"]}</b>Test pairs</div>
<div><b>{abstain} / {len(result["channels"])}</b>Abstentions</div></div></div>
<p class="note">{text}</p><div class="cards">{cards}</div>
<details class="method"><summary>Read the measures and decision rules</summary>
<p><strong>Precision</strong> shows how many flagged pairs were true matches. <strong>Recall</strong> shows how many known matches were flagged. A missing score on a match reduces recall. Unlabelled pairs are set aside.</p>
<p><strong>Abstain</strong> means at least one check failed. Review the errors and missing evidence before planning a new study. Retire this test set if it informs a change.</p>
<p>Each class needs {criteria["min_pairs_per_class"]} scored pairs from at least {criteria["min_families_per_class"]} source families, covering {_pct(criteria["min_class_coverage"])} of its labels. Minimum precision {_pct(criteria["min_precision"])} · minimum recall {_pct(criteria["min_recall"])} · maximum false alarm rate {_pct(criteria["max_false_positive_rate"])}.</p>
<p>Among eligible development cutoffs, the one with the lowest weighted error cost advances. A false alarm costs {criteria["false_alarm_cost"]} and a missed match costs {criteria["miss_cost"]} in relative units. The held-out test never chooses a cutoff.</p>
</details>
<footer>Workspace · {escape(result["workspace_id"])} &nbsp; / &nbsp; Data through {escape(result["as_of"])} &nbsp; / &nbsp; Rubric · {escape(result["rubric_version"])}<br>
Input digest · <code>{escape(result["input_digest"])}</code> · Policy unchanged</footer>
</main></body></html>"""
