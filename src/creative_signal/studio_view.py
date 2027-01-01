"""Materialize one local decision board. No remote assets or live credentials."""

from html import escape
from . import adviser
from .operations import decode, now, require
from .studio_read import scope_view
from .creative_pair import _parts


# The optional suggestion has its own state. None of these says anything about the review.
ADVICE = {
    "waiting": "The suggestion is still to come.",
    "running": "Hermes is working on a suggestion.",
    "attached": "Hermes suggested a next test.",
    "failed": "Hermes gave no usable suggestion.",
    "unavailable": "The saved suggestion no longer fits this review.",
    "not_configured": "Hermes isn’t set up, so there is no suggestion.",
    "unreachable": "Hermes didn’t answer its local check, so there is no suggestion.",
    "not_permitted": "The suggestion isn’t permitted any more.",
    "reconcile": "The provider may have charged for the suggestion. Check the bill first.",
    "reconciled": "The charge is settled. The suggestion stays missing.",
    "cancelled": "The suggestion was cancelled.",
}


def fmt(s):
    return escape(str(s), quote=True)


def language(s):
    return fmt(str(s).replace("_", " "))


def note(label, value):
    return f'<div class="note"><small>{fmt(label)}</small><p>{fmt(value)}</p></div>'


def details(label, html):
    return f"<details><summary>{fmt(label)}</summary>{html}</details>"


def costs(currency, x):
    return "Unavailable" if x is None else f"{fmt(currency)} {x / 100:,.2f}"


def memory(data):
    ctx = data["current_memory"]
    header = "<h3>Current evidence</h3>"
    if data["history_changed"]:
        header += '<p class="warn">The source changed since this draft. Check the latest evidence below before reusing it.</p>'
    for row in ctx["observations"]:
        header += note(
            row["brief"] + " · " + row["ad_revision"] + " · " + row["outcome"],
            (sure["unclear"] + " " if (sure := row.get("certainty")) and not sure["clear"] else "")
            + f"{row['results']} {row['metric']} from {' to '.join(row['window'])}. Reported through {row['reported_through']}.",
        )
        header += note(
            "Scope and source",
            f"{data['scope']['location']} · {row['assignment']} · {row['source_revision'][:12]}. These results belong to an earlier assignment.",
        )
        header += f"<p>Cost per result <b>{costs(row['currency'], row['observed_cost_per_result_minor'])}</b> · Original target <b>{costs(row['currency'], row['original_target_minor'])}</b></p>"
    if not ctx["observations"]:
        header += "<p>No confirmed result was linked to this scope. Test the suggestion as a hypothesis.</p>"
    if ctx.get("excluded"):
        header += details(
            "Why evidence was excluded",
            "<p>" + language(", ".join(ctx["excluded"])) + "</p>",
        )
    if ctx.get("reviewed_guidance"):
        header += details(
            "Reviewed guidance",
            "".join(
                note(
                    x.get("decision", "Review"),
                    x.get("direction")
                    or x.get("classification")
                    or "Check the linked direction.",
                )
                for x in ctx["reviewed_guidance"]
            ),
        )
    at = data["review_time_memory"]
    frozen = note(
        "Review date",
        data.get("reviewed_at") or at.get("scope", {}).get("as_of", "Not recorded"),
    )
    frozen += note("Original evidence", at.get("snapshot", "Unknown")[:14])
    for item in at["observations"]:
        frozen += note(
            "Historical only",
            f"{item['results']} {item['metric']} through {item['reported_through']}",
        )
    if not at["observations"]:
        frozen += "<p>No linked outcome at the time of this review.</p>"
    return header + details("At review time", frozen)


def full(log, row, data):
    plan = decode(row["plan"])
    job, rows = scope_view(log, plan, historical=True)
    v = data["diversity"]
    context = v["semantic_diversity"]
    body = f'<h2>{fmt(v["title"])}</h2><p class="lead">{fmt(v["summary"])}</p>'
    body += (
        '<div class="facts">'
        + note("Visual opening", language(v["visual_diversity"]))
        + note("Opening promise", language(context["opening_promise"]))
        + note(
            "Lead benefit · evidence cards"
            if plan.get("evidence_first")
            else "Full message",
            language(context["full_message"]),
        )
        + "</div>"
    )
    parts = list(_parts(plan["folder"], job, rows))
    body += '<div class="pair">'
    for i, side in enumerate(("left", "right")):
        art = parts[i * 2 + 1]
        proof = v["evidence"].get(side, {})
        require(art["mime_type"] == "image/png", "Expected PNGs.")
        body += f'<section><figure><img src="data:image/png;base64,{art["data"]}" alt="{fmt(side)} creative"></figure><h3>{fmt(job[side]["headline"] or side.title())}</h3>'
        if proof.get("gain"):
            body += f"<p>{fmt(proof['gain'])}</p>"
        if proof.get("detail"):
            body += f'<p class="quiet">{fmt(proof["detail"])}</p>'
        body += details(
            "Read full copy",
            f'<p class="lines">{fmt(job[side]["text"] or "Unknown")}</p><p>Button · {fmt(job[side]["button"] or "Unknown")}</p>',
        )
        if label := data["labels"].get(side):
            box = "<p>Model interpretation only. No commercial approval.</p>"
            if plan.get("evidence_first"):
                box += note("Proposed lead", label["gain"]) + note(
                    "Model support check", label.get("lead_support", "unclear")
                )
            box += note(
                "Matched text" if label["source_matched"] else "Needs evidence",
                label["quote"] or "Unverified",
            )
            box += (
                "<dl>"
                + "".join(
                    f"<dt>{language(k)}</dt><dd>{language(t)}</dd>"
                    for k, t in label["tags"].items()
                )
                + "</dl>"
            )
            body += details("Tags and evidence", box)
        body += "</section>"
    body += "</div>"
    body += (
        '<section class="draft"><small>Next test · Draft</small>'
        + f"<h3>{fmt(data['draft']['action'])}</h3><p>{fmt(data['draft']['keep'])}</p>"
    )
    if agent := data["coordinator"]:
        body += note("Optional assistant suggestion", agent["suggestion"])
    if selected := data.get("assistant"):
        body += note("Your assistant’s selection", selected["suggestion"])
    body += "</section>"
    body += details(
        "Changes and test eligibility",
        note("Changed surfaces", ", ".join(v["changed"]) or "None observed")
        + note("Test status", v["test_reason"])
        + note("Market scope", v["scope"])
        + note(
            "Unresolved checks",
            " · ".join(v["quality_checks"] + v["blockers"])
            or "None recorded. Verify before use.",
        ),
    )
    if data["opinion"]:
        o = data["opinion"]
        body += details(
            "Second opinion on the whole ad",
            note(
                "Full-ad differences",
                ", ".join(o["disagreements"]) or "No opposing choices",
            )
            + note("Unclear", ", ".join(o["unresolved"]) or "None")
            + "<p>This opinion does not override the opening decision.</p>",
        )
    if s := data["search"]:
        box = note("Source · " + s["engine"], s["note"])
        for side, lanes in s["ranks"].items():
            box += f"<h4>{side.title()} · nearest candidates</h4><dl>"
            for lane, scores in lanes.items():
                box += (
                    "<dt>"
                    + fmt(lane)
                    + "</dt><dd>"
                    + ", ".join(
                        fmt(x["source"]) + " (" + fmt(x["similarity"]) + ")"
                        for x in scores
                    )
                    + "</dd>"
                )
            box += "</dl>"
        body += details("Visual, message and joint search", box)
    return body + memory(data)


def advice_note(obj):
    """Say what happened to the suggestion, why, and whether only this step can be repeated."""
    kind = obj.get("advisory_status")
    if kind in (None, "not_requested", "attached"):
        return ""
    step = obj.get("advice") or {}
    words = ["The review is saved and complete.", ADVICE.get(kind, "")]
    if step.get("reason"):
        words.append(step["reason"])
    if step.get("manual_resume"):
        words.append("You can repeat only this step with harness resume.")
    return f'<p class="warn">{fmt(" ".join(filter(None, words)))}</p>'


def adviser_line(log):
    """Only for a workspace with cloud work. Easy never needs to read about Hermes."""
    if not log.profile.get("project"):
        return ""
    ready = adviser.readiness(log, adviser.cloud_state(log))
    return f"<p>Adviser · {fmt(ready['adviser'])} · {language(ready['state'])}. {fmt(ready['means'])}</p>"


def usage(trace):
    """One row per approved step. Counters and money only."""
    if trace is None:
        return (
            '<p class="warn">A saved receipt can’t be read, so the steps and costs of'
            " this review aren’t listed.</p>"
        )
    rows = ""
    for t in trace:
        units = (
            f"{t['input_tokens']} in, {t.get('output_tokens', 0)} out"
            if "input_tokens" in t
            else f"{t['bytes_billed']} bytes"
            if "bytes_billed" in t
            else "not known"
            if t["started"]
            else "none"
        )
        cost = (
            f"{t['settled_usd']:.6f}"
            if t["settled_usd"] is not None
            else f"up to {t['reserved_usd']:.6f}"
        )
        took = "" if t["seconds"] is None else f"{t['seconds']} s"
        rows += (
            "<tr>"
            + "".join(
                f"<td>{x}</td>"
                for x in (
                    fmt(t["step"]),
                    language(t["state"]),
                    fmt(t["model"] or "none"),
                    fmt(units),
                    fmt(cost),
                    fmt(took),
                )
            )
            + "</tr>"
        )
        if t["why"]:
            rows += f'<tr><td></td><td colspan="5">{fmt(t["why"])}</td></tr>'
    if not rows:
        return ""
    head = "".join(
        f"<th>{x}</th>" for x in ("Step", "State", "Model", "Tokens", "USD", "Time")
    )
    return f'<div class="scroll" tabindex="0" role="region" aria-label="Steps and cost"><table><tr>{head}</tr>{rows}</table></div>'


def render(log, current):
    status = log.status()
    cards = []
    links = []
    for task in status["jobs"]:
        k = task["run"]
        obj = current(log, k)
        state = language(obj["state"])
        if obj.get("core_ready") and obj["state"] != "completed":
            state = "Analysis saved · " + (
                "check billing" if state == "reconcile" else "advice " + state
            )
        elif obj.get("advisory_status") not in (None, "not_requested", "attached"):
            state += " · no suggestion"
        links.append(f'<a href="#{fmt(k)}"><b>{fmt(obj["intent"])}</b><br>{state}</a>')
        content = f'<div class="top"><small>{fmt(obj["intent"])}</small><span>{state}</span></div>'
        if obj.get("core_ready"):
            if not obj["current_contract"]:
                content += '<p class="warn">Historical review. Read again before using the old recommendation.</p>'
            content += advice_note(obj)
            if obj["state"] != "completed" and obj.get("reason"):
                content += note("Task status", obj["reason"])
            content += full(log, log.record(k), obj["result"])
        else:
            text = obj.get("reason") or (
                "Finish the " + obj["stage"] + " reading."
                if "stage" in obj
                else "Inspect this run for the next step."
            )
            content += f"<h2>{state.title()}</h2><p>{fmt(text)}</p>"
        content += details(
            "Task and receipts",
            note("Run", k)
            + f"<p>Reserved USD {obj['reserved_usd']:.6f} · This is a safety hold, not an invoice. Use the budget command for evidence and estimates. Uncertain steps stay on hold.</p>"
            + usage(obj["trace"]),
        )
        cards.append(f'<article id="{fmt(k)}">{content}</article>')
    if not cards:
        cards.append(
            "<article><h2>No comparisons yet</h2><p>Preview two PNG files and copy.csv to begin.</p></article>"
        )
    page = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>Creative Signal Kit · Review desk</title>
<style>
*{box-sizing:border-box}body{font:16px/1.55 -apple-system,BlinkMacSystemFont,Arial,sans-serif;background:#f7f6f1;color:#193932;margin:0;overflow-wrap:anywhere}
header{background:#112f29;color:white;padding:25px 0 36px}header small{color:#f4ca7c}header p{color:#e0e7df}main,.wrap{width:min(1180px,93%);margin:auto}
h1,h2,h3{font-family:Georgia,serif;font-weight:400;line-height:1.15;letter-spacing:-.03em}h1{font-size:clamp(32px,4vw,54px);margin:16px 0 10px}
h2{font-size:clamp(30px,3.1vw,45px);margin:20px 0 4px}h3{font-size:24px;margin:16px 0 5px}p{margin:5px 0 12px}small{font:600 12px/1.45 ui-monospace,monospace;letter-spacing:.09em;text-transform:uppercase;color:#286957}
main{display:grid;grid-template-columns:minmax(150px,19%) minmax(0,1fr);gap:24px;padding:24px 0}
nav{align-self:start;position:sticky;top:20px;max-height:86vh;overflow:auto}nav a{display:block;padding:12px;color:#245a4d;border-bottom:1px solid #cbd7d1;text-decoration:none}nav a:hover{background:#dfece6}article{background:white;border:1px solid #d5ded7;border-radius:14px;padding:clamp(15px,3vw,34px);margin-bottom:24px}
article:target{border-color:#246b59}.pair,.facts{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:18px 0}section{min-width:0}.facts{grid-template-columns:repeat(3,1fr);padding:14px 16px;background:#eef3ee;border-radius:8px;gap:10px}.facts p{font-weight:650;margin:2px 0;text-transform:capitalize}figure{margin:0;background:#f5f5f0;border-radius:8px;overflow:hidden}img{display:block;object-fit:contain;aspect-ratio:1;width:100%}.top{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}.top span{background:#fbeaba;border-radius:18px;padding:4px 12px;font-size:14px}.lead{font-size:18px}.quiet,.note p,details{color:#476159}.lines{white-space:pre-wrap}.draft{border-left:4px solid #18634e;background:#ebf3ee;padding:16px 20px;margin:18px 0}.draft h3{margin-top:8px}details{border-top:1px solid #dae2dd;padding:13px 0}summary{cursor:pointer;color:#174e42;font-weight:620}dl{display:grid;grid-template-columns:1fr 1.4fr;gap:6px}dt{text-transform:capitalize}dd{margin:0;font-weight:600}.warn{background:#fbedcd;padding:10px}.scroll{overflow-x:auto}table{border-collapse:collapse;font-size:14px}th,td{text-align:left;white-space:nowrap;padding:5px 12px 5px 0;border-bottom:1px solid #dae2dd;vertical-align:top}td[colspan]{white-space:normal;min-width:260px}
@media(max-width:780px){main{display:block}nav{position:static;margin-bottom:14px;max-height:190px}.pair{grid-template-columns:1fr}.facts{display:block}.facts div+div{margin-top:10px}.wrap,main{width:94%}article{padding:15px}}
</style></head><body>"""
    count = status["count"]
    noun = "comparison" if count == 1 else "comparisons"
    page += f'<header><div class="wrap"><small>Creative Signal Kit · Private snapshot</small><h1>Review desk</h1><p>{count} {noun} · {now()[:10]} UTC · Saved snapshot. Refresh after changes. No ad has been launched.</p>{adviser_line(log)}</div></header>'
    return (
        page
        + '<main><nav aria-label="Runs">'
        + "".join(links)
        + "</nav><div>"
        + "".join(cards)
        + "</div></main></body></html>"
    ).encode()
