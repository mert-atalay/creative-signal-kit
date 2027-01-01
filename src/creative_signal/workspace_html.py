"""Local workspace page. Treat the generated file like the underlying brand notes."""

import base64
import hashlib
from html import escape as e

from .contracts import NOT_SORTED, NOT_WRITTEN
from .workspace import ADVISERS, REVIEW_LEVELS, plain, split_name, summary

GUIDE = "https://github.com/mert-atalay/creative-signal-kit/blob/main/docs/"
STYLE = """
*{box-sizing:border-box} body{margin:0;background:#f5f5ef;color:#163a35;font:16px/1.48 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;overflow-wrap:anywhere}
header{background:#123831;color:white}main,header div{max-width:1120px;padding:20px 5%;margin:auto}
header div{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;font-size:18px;font-weight:660}
header small{background:#bef378;color:#143934;padding:5px 9px;border-radius:5px}
small{font:600 11px/1.5 ui-monospace,monospace;letter-spacing:.06em;text-transform:uppercase;color:#50716a}
h1{font:normal clamp(36px,5vw,60px)/1.05 Georgia,serif;letter-spacing:-.045em;margin:9px 0}h2{font-size:20px;letter-spacing:-.5px;margin:0 0 10px}h3{font-size:17px;margin:6px 0}
p{margin:7px 0}ul{margin:5px 0;padding-left:19px}li{margin:5px 0}a{color:#12564a}
section,details{border:1px solid #d7e2da;border-radius:15px;background:#fffefa;padding:22px;margin-top:15px}
section.key{background:#123831;color:white;border:0}section.key small{color:#bef378}section.key h2{font-size:25px}
section.key a{display:inline-block;margin:12px 18px 0 0;color:white;font-size:15px}
section.key a.go{padding:11px 16px;border-radius:8px;background:#bef378;color:#143934;font-weight:650;text-decoration:none}
a:focus-visible,summary:focus-visible{outline:3px solid #c28a31;outline-offset:3px}section.key a:focus-visible{outline-color:white}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 16px}
.chip{display:inline-block;border-radius:6px;background:#e9f0e5;font-size:13px;padding:4px 9px;margin:4px 3px 0 0}
small+div{margin-top:5px}.muted{color:#53706a;font-size:14px}
summary{cursor:pointer;font-weight:600}
.row{border-top:1px solid #e1e8df;padding-top:10px;margin-top:13px}
.steps{list-style:none;counter-reset:step;margin:0;padding:0}
.steps>li{counter-increment:step;position:relative;margin:0;padding:16px 0 16px 46px;border-top:1px solid #e1e8df}.steps>li:first-child{border:0}
.steps>li:before{content:counter(step);position:absolute;left:0;top:17px;width:29px;height:29px;border-radius:50%;background:#123831;color:white;font-size:14px;font-weight:650;line-height:29px;text-align:center}
.steps .chip{float:right;margin:3px 0 6px 12px}.steps .grid h3{font-size:15px;margin-bottom:2px}.steps .grid p{font-size:15px}
.steps details{border:0;background:none;padding:0;margin-top:9px}.steps summary{font-size:14px;font-weight:500;color:#12564a}
code{display:block;background:#eef3ea;border-radius:8px;padding:11px 13px;margin-top:8px;font:13px/1.5 ui-monospace,monospace;user-select:all}
kbd{font:13px/1.5 ui-monospace,monospace}
footer{padding:22px 0 32px}
@media(max-width:650px){.grid{grid-template-columns:1fr}section,details{padding:16px}.steps>li{padding-left:40px}.steps .chip{float:none;margin:0 0 6px}}
"""


def _start(choice, page):
    """The answer to "a new ad, or compare ads you ran?" decides the first button."""
    brief, form = page("brief.html"), page("campaign.html")
    first = {
        "new_ad": [
            (brief, "go", "Open the brief for your new ad →"),
            (form, "", "Or compare two ads you already ran"),
        ],
        "compare_ads": [
            (form, "go", "Compare two ads you already ran →"),
            (brief, "", "Or brief a new ad"),
        ],
    }.get(
        choice,
        [
            (brief, "go", "Brief a new ad →"),
            (form, "go", "Compare two ads you already ran →"),
        ],
    )
    return "".join(
        f'<a{f" class={kind!r}" if kind else ""} href="{e(href)}">{text}</a>'.replace(
            "'", '"'
        )
        for href, kind, text in first
    )


def _welcome(page, ads):
    """The first screen of a workspace that began with loading ads."""
    if not ads:
        return ""
    say = (
        "See which themes, hooks and formats your money goes to, and what to make next."
        if ads["labelled"]
        else "See your ads and results now. Labels are next: they put your ads in groups,"
        " such as themes and hooks."
    )
    return (
        '<section class="key"><small>Your ads</small>'
        f"<h2>{ads['ads']} ad{'s' * (ads['ads'] != 1)}, {ads['ready']} ready to compare</h2>"
        f'<p>{say}</p><a class="go" href="{e(page("ads/index.html"))}">Open My ads →</a>'
        "</section>"
    )


def _ads_steps(page, command, ads):
    """What to do with loaded ads. Every step opens its own page of My ads."""
    my_ads = lambda place, words: (
        f'<a href="{e(page("ads/index.html"))}#{place}">{words}</a>'
    )
    steps = [
        (
            "Load newer ads",
            f"<p>{my_ads('ads', 'See all your ads')}. Say “Load my ads” to your assistant"
            " to bring in new ads and newer results. Nothing is saved before you say yes."
            "</p>" + command("load-ads"),
        ),
        (
            "Label what each ad shows",
            f'<span class="chip">{ads["labelled"]} of {ads["ads"]} ads have labels</span>'
            "<p>Say “Label my ads” to your assistant. It asks once who labels them: your"
            " assistant, which is easy, or a vision agent of your own. "
            f"{my_ads('labels', 'See both ways, and the labels to check')}.</p>"
            + command("save-labels"),
        ),
        (
            "Look at the groups",
            f"<p>Your ads by {my_ads('g/messaging_theme', 'theme')}, "
            f"{my_ads('g/need', 'customer question')}, {my_ads('g/hook_tactic', 'hook')} "
            f"and {my_ads('g/visual_format', 'format')}. "
            f"{my_ads('variety', 'The variety check')} shows ads that say or look the"
            " same.</p>",
        ),
        (
            "Choose what to make next",
            "<p>Say “Suggest my next briefs” to your assistant. It writes creative"
            f" briefs from your groups. {my_ads('briefs', 'You choose which ones')} to"
            " make.</p>" + command("next-briefs"),
        ),
        (
            "Check a new ad before you publish it",
            "<p>Say “Check my new ad” to your assistant, with the picture and the words."
            f" {my_ads('new', 'See if it’s really different')} from the ads you have."
            "</p>",
        ),
    ]
    return (
        '<section><h2>What to do next</h2><ol class="steps">'
        + "".join(f"<li><h3>{name}</h3>{body}</li>" for name, body in steps)
        + '</ol><p class="muted">Your assistant runs these commands for you. To run one'
        " yourself, open a terminal in the kit folder. If you use uv, type <kbd>uv run"
        " --locked kit.py</kbd> in place of <kbd>python kit.py</kbd>. "
        f'<a href="{GUIDE}many-ads.md">Read the guide</a></p></section>'
    )


def _many(page, command, ads, quick):
    """Many ads at once, or the page with the ones that are here."""
    line = command(
        "load-ads" if quick else "add-ads private/my-ads",
        "The first run saves nothing. It shows what it found and what is missing.",
    )
    guide = f'<a href="{GUIDE}many-ads.md">See what goes in the folder</a>'
    if ads:
        return (
            f'<p><b><a href="{e(page("ads/index.html"))}">Open My ads</a></b> · '
            f"{ads['ads']} ad{'s' * (ads['ads'] != 1)}, {ads['ready']} ready. To add more ads or newer results, "
            f"use the same command. {guide}</p>{line}"
        )
    return (
        "<p><b>Many ads you ran.</b> Put their words, pictures and results in one folder "
        f"and bring them in together. {guide}</p>{line}"
    )


def _steps(choice, page, command, labels, learned, inbox, ads, quick, title=None):
    form = f'<a href="{e(page("campaign.html"))}">two-ad form</a>'
    new_ad = (
        "When the new ad is finished, check it against your brand rules. "
        "You get a page that says what to fix.</p>"
        + command("first-ad private/new-ad.png --output private/new-ad-check")
    )
    pair = (
        f"Fill in the {form} and download your answers. You can label the ads there "
        "too, as step 2 says. The command then matches the file to your two pictures and "
        "says what to fix.</p>"
        + command(
            "first-campaign private/campaign.json --media private/a.png private/b.png "
            "--output private/pair"
        )
    )
    ready = {"new_ad": "<p>" + new_ad, "compare_ads": "<p>" + pair}.get(
        choice, f"<p><b>A new ad.</b> {new_ad}<p><b>Two ads you ran.</b> {pair}"
    )
    if not title and (choice != "new_ad" or ads):
        many = _many(page, command, ads, quick)
        ready = many + ready if ads else ready + many
    # The later commands continue with the file that the first one saved.
    draft, pictures = "private/pair/draft.json", "private/a.png private/b.png"
    if choice == "new_ad":
        draft, pictures = "private/new-ad-check/draft.json", "private/new-ad.png"
    count = (
        f'<span class="chip">{labels["labelled"]} of {labels["ads"]} ads have labels</span>'
        if labels
        else ""
    )
    ways = [
        (
            "An AI chat",
            f"For two ads, in the {form}. Copy the prompt and paste the answer back before "
            "you download. No API key. The picture, the ad’s words and your lists of "
            "audiences, needs and themes go to that company.",
        ),
        (
            "By hand",
            f"For two ads, in the same {form}, before you download. You need nothing, and "
            "nothing leaves this computer.",
        ),
        (
            "Your assistant",
            "For one ad or many, if it can open your files, like Claude Code or Codex. No "
            "API key. The pictures and words go to that company."
            + (command("save-labels", "For the ads in My ads.") if ads else "")
            + command(
                f"save-labels {draft} --media {pictures}",
                "For the ads in one batch file." if ads else "",
            ),
        ),
        (
            "Gemini",
            "For one ad or many, 20 ads at a time. You need your own API key, documented "
            "image rights and your approval to upload the pictures and words. "
            f'<a href="{GUIDE}tag-batch.md">See how</a>',
        ),
    ]
    memory = (
        f'<p><a href="{e(page("learning/index.html"))}">Open what you’ve learned so far</a></p>'
        if learned
        else ""
    )
    later = (
        f"put the new file in <kbd>{e(inbox)}</kbd> and run this.</p>"
        + command("learn sync")
        if inbox
        else "do step 3 again with the new file and a new folder name, such as "
        "<kbd>private/result-2</kbd>. Days you already added count once.</p>"
    )
    steps = [
        ("Check the ad" if choice == "new_ad" else "Bring in your ads", ready),
        (
            "Label what each ad shows",
            count
            + "<p>Labels say which question an ad answers and how it opens. With them you "
            "can compare ideas; without labels you can only compare numbers. Pick one way:</p>"
            + '<div class="grid">'
            + "".join(f"<div><h3>{name}</h3><p>{text}</p></div>" for name, text in ways)
            + "</div>",
        ),
        (
            "Add your results",
            (
                "<p>The results of the ads in My ads come in with them.</p>"
                if ads
                else ""
            )
            + f"<p>{'For other ads, open' if ads else 'Open'} "
            f'<a href="{e(page("import.html"))}">Import results</a> with a daily CSV '
            "from your ad account. Then check which row belongs to which ad.</p>"
            + command(
                f"match {draft} private/delivery.csv --status active --output private/result",
                "If the ads have ended, type <kbd>recent</kbd> in place of <kbd>active</kbd>. "
                "The first run saves nothing. It lists the ads, days and spend it found. If "
                "they’re right, run it again with <kbd>--confirm</kbd> and the code it shows. "
                "If your assistant or Gemini labelled the ads, use the new file it saved in "
                f"place of <kbd>{draft}</kbd>.",
            )
            + f'<p class="muted">Want them straight from Meta? <a href="{GUIDE}meta.md">See the ways and their limits</a></p>',
        ),
        (
            "See what to test next",
            memory
            + "<p>Your results land on a learning page that says what to compare and what is "
            "still missing. For later results, " + later,
        ),
    ]
    return (
        ("" if title else "<section><h2>What to do next</h2>")
        + '<ol class="steps">'
        + "".join(f"<li><h3>{name}</h3>{body}</li>" for name, body in steps)
        + '</ol><p class="muted">Run a command in the kit folder, with your own file names, '
        "or ask your assistant to do the step. If you use uv, type <kbd>uv run --locked "
        "kit.py</kbd> in place of <kbd>python kit.py</kbd>. "
        f'<a href="{GUIDE}first-campaign.md">Read the full guide</a></p>'
        + ("" if title else "</section>")
    )


def render_workspace(
    folder,
    brand,
    tax,
    cfg,
    brief,
    criteria,
    *,
    base="",
    labels=None,
    learned=False,
    inbox=None,
    ads=None,
):
    """`folder` is what a person types in a command. `base` leads from a copy of this
    page back to the workspace. `labels` counts the ads that have results. `inbox` takes
    later results once there is a list of the ads they belong to."""
    s = summary(brand, tax, cfg, brief, criteria)

    def page(name):
        return base + name

    def command(text, note=""):
        line = e(f"python kit.py --workspace {folder} {text}")
        note = f'<p class="muted">{note}</p>' if note else ""
        return f"<details><summary>The command</summary><code>{line}</code>{note}</details>"

    def bullets(rows):
        return (
            "<ul>" + "".join("<li>" + e(r) + "</li>" for r in rows) + "</ul>"
            if rows
            else '<p class="muted">Nothing recorded.</p>'
        )

    def chips(rows):
        return "".join(
            '<span class="chip">' + e(plain(r)) + "</span>" for r in rows if r
        )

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

    # Made by the first load of ads. It stays simple until someone writes the brief.
    quick = brief["intent"]["need"] == NOT_SORTED or bool(
        ads and brief["intent"]["hypothesis"] == NOT_WRITTEN
    )

    more = "Compare only two ads, or check a new one"
    simple = quick and ads  # The steps for loaded ads come first, the others wait.
    todo = _steps(
        None if simple else s["start_with"],
        *(page, command, None if simple else labels, learned, inbox),
        *(None if simple else ads, quick, more if simple else None),
    )
    if simple:
        todo = _ads_steps(page, command, ads) + fold(more, todo)
    if "review_level" in cfg:
        level = cfg["review_level"]
        todo = (
            fold(
                f"Review two ads · {level.title()} setup",
                f"<p>{e(REVIEW_LEVELS[level])}</p>"
                + (f"<p>{e(ADVISERS[cfg['adviser']])}</p>" if "adviser" in cfg else "")
                + '<p class="muted">This preference grants no access. Find the guides '
                "in the kit folder. You can choose another approach for each pair.</p>",
            )
            + todo
        )
    help_text = (
        "This metric supports comparisons when enough data is available."
        if s["reporting"]["primary_metric"] in HINTS
        else "This metric reports volume. Choose outbound CTR or cost per result to suggest tests."
    )
    h = [
        f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'sha256-{
            digest
        }'; base-uri 'none'; form-action 'none'">
<title>{e(brand["brand_name"])} · Brand workspace</title><style>{STYLE}</style></head>
<body><header><div>Creative Signal Kit<small>Private setup · Offline</small></div></header><main>
<small>Brand workspace &nbsp; / &nbsp; {e(brand["version"])}</small>
<h1>{e(brand["brand_name"])}</h1>
{"<p>" + e(cfg["product"]) + "</p>" if cfg["product"] else ""}
{"" if quick else f"<div>{focus}</div>"}
{
            _welcome(page, ads)
            if quick
            else f'''<section class="key"><small>Customer question</small><h2>{e(f["question"])}</h2>
<small>Message to test</small><p>{e(cfg["message"] or brief["intent"]["hypothesis"])}</p>{_start(s["start_with"], page)}</section>'''
        }
{todo}
{
            ""
            if quick
            else f'''<div class="grid"><section><small>Creative direction</small><h3>{e(cfg["decision"] or "First decision")}</h3>
<p>{e(brief["intent"]["hypothesis"])}</p><div>{chips([brief["placement"]])} <span class="chip">{e(brief["copy"]["cta"])}</span></div></section>
<section><small>Performance</small><h3>{e(plain(s["reporting"]["primary_metric"]))}</h3>
<p>Compare results by {e(split_name(s["reporting"]["report_by"][0]))}.</p>
<p class="muted">{"Selected during setup." if s["metric_explicit"] else "Suggested from the objective. Please confirm."} {help_text}</p></section>
<section><small>Before first use</small><h2>Open decisions</h2>{bullets(s["open_items"])}</section>
<section><small>Human review</small><h2>What to look for</h2>{bullets(cfg["visual_rules"] + cfg["manual_checks"])}</section></div>'''
        }"""
    ]
    voice = [line for line in brand["voice"] if line != NOT_WRITTEN]
    if voice or cfg["voice_examples"] or brand["forbidden_terms"] or not quick:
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
    if refs or not quick:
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
            "Files and changes",
            "<p>Your copy and checks are in brief.json, your brand rules in brand.json and "
            "your choices in workspace.json. After a change, build these pages again:</p>"
            + command("pages")
            + chips(cfg["integrations"])
            + "<p>Connector choices are reminders. Setup connects no accounts.</p>",
        )
    )
    return (
        "".join(h)
        + '<footer class="muted">Internal working page. It doesn’t approve or publish anything.</footer></main></body></html>'
    )
