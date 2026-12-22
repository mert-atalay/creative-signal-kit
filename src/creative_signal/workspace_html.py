"""Local workspace summary. Treat the generated file like the underlying brand notes."""

import base64, hashlib
from html import escape
from .workspace import summary

STYLE = """
*{box-sizing:border-box} body{margin:0;background:#f5f5ef;color:#163a35;font:16px/1.48 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;overflow-wrap:anywhere}
header{background:#123831;color:white}main,header div{max-width:1120px;padding:20px 5%;margin:auto}
header div{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;font-size:18px;font-weight:660}
header small{background:#bef378;color:#143934;padding:5px 9px;border-radius:5px}
small{font:600 11px/1.5 ui-monospace,monospace;letter-spacing:.06em;text-transform:uppercase;color:#50716a}
h1{font:normal clamp(36px,5vw,60px)/1.05 Georgia,serif;letter-spacing:-.045em;margin:9px 0}h2{font-size:20px;letter-spacing:-.5px;margin:0 0 10px}h3{font-size:17px;margin:6px 0}
p{margin:7px 0}ul{margin:5px 0;padding-left:19px}li{margin:5px 0}
section,details{border:1px solid #d7e2da;border-radius:15px;background:#fffefa;padding:22px;margin-top:15px}
section.key{background:#123831;color:white;border:0}section.key small{color:#bef378}section.key h2{font-size:25px}
section.key a{display:inline-block;margin-top:10px;padding:11px 16px;border-radius:8px;background:#bef378;color:#143934;font-size:15px;font-weight:650;text-decoration:none}
section.key a:focus-visible{outline:3px solid white;outline-offset:3px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 16px}
.chip{display:inline-block;border-radius:6px;background:#e9f0e5;font-size:13px;padding:4px 9px;margin:4px 3px 0 0}
small+div{margin-top:5px}.muted{color:#53706a;font-size:14px}
summary{cursor:pointer;font-weight:600}summary:focus-visible{outline:3px solid #c28a31}
.row{border-top:1px solid #e1e8df;padding-top:10px;margin-top:13px}
footer{padding:22px 0 32px}
@media(max-width:650px){.grid{grid-template-columns:1fr}section,details{padding:16px}}
"""


def render_workspace(brand, tax, cfg, brief, criteria):
    s = summary(brand, tax, cfg, brief, criteria)
    e = escape

    def pretty(v):
        return e(v.replace("_", " ").capitalize())

    def bullets(rows):
        return (
            "<ul>" + "".join("<li>" + e(r) + "</li>" for r in rows) + "</ul>"
            if rows
            else '<p class="muted">Nothing recorded.</p>'
        )

    def chips(rows):
        return "".join('<span class="chip">' + pretty(r) + "</span>" for r in rows if r)

    def fold(title, content):
        return "<details><summary>" + e(title) + "</summary>" + content + "</details>"

    digest = base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()
    f = s["focus"]
    focus = chips([f["location"]])
    for field in ("audience", "theme"):
        label = f.get(field + "_label")
        focus += (
            f'<span class="chip" dir="auto">{e(label)}</span>'
            if label
            else chips([f[field]])
        )
    focus += chips([f["objective"]])
    from .context import HINTS
    help_text = ("This metric supports comparisons when enough data is available."
                 if s["reporting"]["primary_metric"] in HINTS else
                 "This metric reports volume. Choose outbound CTR or cost per result to suggest tests.")
    h = [
        f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'sha256-{digest}'; base-uri 'none'; form-action 'none'">
<title>{e(brand["brand_name"])} · Brand workspace</title><style>{STYLE}</style></head>
<body><header><div>Creative Signal Kit<small>Private setup · Offline</small></div></header><main>
<small>Brand workspace &nbsp; / &nbsp; {e(brand["version"])}</small>
<h1>{e(brand["brand_name"])}</h1>
<p>{e(cfg["product"] or f["location"])}</p>
<div>{focus}</div>
<section class="key"><small>Customer question</small><h2>{e(f["question"])}</h2>
<small>Message to test</small><p>{e(cfg["message"] or brief["intent"]["hypothesis"])}</p><a href="campaign.html">Prepare two ads →</a></section>
<div class="grid"><section><small>Creative direction</small><h3>{e(cfg["decision"] or "First decision")}</h3>
<p>{e(brief["intent"]["hypothesis"])}</p><div>{chips([brief["placement"]])} <span class="chip">{e(brief["copy"]["cta"])}</span></div></section>
<section><small>Performance</small><h3>{pretty(s["reporting"]["primary_metric"])}</h3>
<p>Group results by {pretty(s["reporting"]["report_by"][0]).lower()}.</p>
<p class="muted">{"Selected during setup." if s["metric_explicit"] else "Suggested from the objective. Please confirm."} {help_text}</p></section>
<section><small>Creative memory</small><h2>What informs the next ad?</h2><p>Map your daily results in examples/import.html. Check which ads ran, confirm inventory coverage and run learn sync. Open learning/index.html to see what qualifies and why.</p><p class="muted">Follow docs/first-campaign.md in the kit folder. Everything starts offline.</p></section>
<section><small>Before first use</small><h2>Open decisions</h2>{bullets(s["open_items"])}</section>
<section><small>Human review</small><h2>What to look for</h2>{bullets(cfg["visual_rules"] + cfg["manual_checks"])}</section></div>"""
    ]
    h.append(
        fold(
            "Voice and wording",
            bullets(brand["voice"])
            + "<h3>Style examples</h3>"
            + bullets(cfg["voice_examples"])
            + "<h3>Terms to flag</h3>"
            + bullets(brand["forbidden_terms"]),
        )
    )
    vocabulary = ""
    for field, title in (("audience_labels", "Audiences"), ("theme_labels", "Themes")):
        if brand.get(field):
            vocabulary += f"<h3>{title}</h3>" + bullets(
                [f"{label} · {key}" for key, label in brand[field].items()]
            )
    if vocabulary:
        h.append(fold("Display names and tag IDs", vocabulary))
    refs = "".join(
        f'<div class="row"><small>{e(r["basis"])} · {e(r["kind"])} · {e(r["as_of"])}</small><p>{e(r["note"])}</p><p class="muted">{e(r["id"])}</p></div>'
        for r in cfg["references"]
    )
    h.append(
        fold(
            "Source notes · " + str(len(cfg["references"])),
            (refs or "<p>No source notes supplied.</p>")
            + '<p class="muted">Source notes are local context. They never grant permission or approve a claim.</p>',
        )
    )
    h.append(
        fold(
            "Tagging and evaluation",
            f"<p>{len(tax['axes'])} whole-ad fields · {len(tax['frames'])} visual fields</p><h3>What to evaluate</h3>"
            + bullets([v["goal"] for v in criteria["fields"].values()]),
        )
    )
    h.append(
        fold(
            "Local files and tools",
            "<p>Open the folder containing this snapshot. Review brief.json, replace starter copy and verify claim scope and media rights. Use the checklist to configure placement checks.</p>"
            + chips(cfg["integrations"])
            + "<p>Connector choices are reminders. No accounts are connected by setup.</p>",
        )
    )
    return (
        "".join(h)
        + '<footer class="muted">Internal working snapshot. No publication approval. Regenerate after edits.</footer></main></body></html>'
    )
