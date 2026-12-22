"""A local setup receipt with no remote calls, hostnames or credentials."""

from html import escape


def render_setup(report):
    local = report["local"]
    choices = report["optional_settings"]

    def item(name, status, text, guide, ok=False):
        tone = "ready" if ok else "optional"
        return (
            f'<article><h3>{escape(name)}</h3><span class="{tone}">{escape(status)}</span>'
            f"<p>{escape(text)}</p><code>{escape(guide)}</code></article>"
        )

    def provider(key, name, text, guide):
        missing = choices[key]["missing"]
        if missing:
            text += " Missing settings — " + ", ".join(missing) + "."
        return item(name, "Setup needed" if missing else "Access untested", text, guide)

    setup = report["workspace"] == "validated"
    tasks = [
        item(
            "Explore the demo",
            "Files present" if report["demo"] else "Files missing",
            "Open the sample campaign in your browser. Keep the example folder together.",
            "python kit.py launch",
            report["demo"],
        ),
        item(
            "Review a draft",
            "Workspace validated" if setup else "No workspace selected",
            "Check the image and copy against your own rules. Use a workspace or supply your brand and brief files.",
            "docs/first-ad.md",
            setup,
        ),
        item(
            "Measure and reuse",
            "File import",
            "Match a creative inventory to daily CSV results. Keep a dated history locally in SQLite. Warehouse sync is external.",
            "docs/connectors.md",
            True,
        ),
    ]
    optional = [
        item(
            "Competitor watch",
            "Local files",
            "Compare dated observations with a separate research inbox. A running listener can refresh these reports.",
            "docs/watch.md",
            True,
        ),
        provider(
            "meta_archive",
            "EU listing discovery",
            "Optional read-only search for one authorized Page and country. The adapter collects listing aliases only.",
            "docs/archive-export.md",
        ),
        provider(
            "gemini",
            "AI tagging and ad drafts",
            "Select a supported model, inspect the inputs and confirm permission before an upload.",
            "docs/gemini.md",
        ),
        provider(
            "meta",
            "Meta Insights",
            "Read one mapped ad at a time or bring a CSV. Check API version, timezone and reporting currency.",
            "docs/meta.md",
        ),
        item(
            "Figma",
            "Plugin present" if local["figma_plugin_files"] else "Files missing",
            "Install the development plugin and choose your design JSON in Figma. Check fonts and layout.",
            "docs/figma.md",
        ),
        item(
            "Editable deck",
            "Package present" if local["pptx_dependency"] else "Install python-pptx",
            "Install requirements-design.txt in the project environment. Export the deck locally for PowerPoint or Canva.",
            "docs/canva.md",
        ),
        provider(
            "canva_upload",
            "Canva upload",
            "Use a manual deck import or authorize the Connect adapter for one file.",
            "docs/canva.md",
        ),
        item(
            "Video metadata",
            "ffprobe found" if local["video_probe"] else "Install ffprobe",
            "The CLI reads duration and dimensions from MP4 files. A person still checks playback, sound and motion.",
            "docs/workflow.md",
        ),
    ]
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Local setup · Creative Signal Kit</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f5ef;color:#113934;font:16px/1.46 Arial,sans-serif}
main{max-width:1100px;margin:auto;padding:32px 4%}
header{padding:25px;background:#113934;color:#fffefa;border-radius:16px}
header strong{color:#bcf684;font:600 14px monospace}h1{font:normal 40px/1.12 Georgia;margin:13px 0}
header p{margin:0;max-width:75ch}h2{font-size:21px;margin:25px 0 12px}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(255px,100%),1fr));gap:13px}
article{background:#fffefa;border:1px solid #d4dfd6;padding:20px;border-radius:14px;overflow-wrap:anywhere}
h3{margin:0 0 10px;font-size:19px}span{font-size:13px;display:inline-block;border-radius:7px;padding:4px 9px;font-weight:600}
.ready{background:#d2f2d7}.optional{background:#eef0e8}article p{color:#405e57;font-size:15px}
code{font-size:13px;color:#17614e}footer{margin-top:18px;color:#405e57;font-size:14px}
</style><main><header><strong>CREATIVE SIGNAL KIT / LOCAL SETUP</strong>
<h1>What can I use here?</h1>
<p>Start with the files you have. This snapshot checks local tools and settings only. No credentials were sent or displayed.</p></header>
<h2>Local workflows</h2><section>"""
        + "".join(tasks)
        + "</section><h2>Optional tools</h2><section>"
        + "".join(optional)
        + """</section>
<footer>Guide paths start at the project folder. Run doctor again with a new output path after changing settings. Provider access and billing remain unverified.</footer></main></html>"""
    )
