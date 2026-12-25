"""What My ads works out in the browser, for tests. Node runs the page's own code."""

import json
from shutil import which
from subprocess import run
from unittest import SkipTest

from src.creative_signal.contracts import ROOT

SCRIPT = ROOT / "src/creative_signal/ads_numbers.js"


def looks(calls, groups=()):
    """The view for each pair of page data and choice.

    `groups` holds the groups to open, each as its page and its value.
    """
    if not which("node"):
        raise SkipTest("Node runs the page's own numbers")
    program = f"""{SCRIPT.read_text(encoding="utf8")}
const calls = {json.dumps(calls)}, groups = {json.dumps(groups)};
console.log(JSON.stringify(calls.map(([data, choice]) => {{
  const {{ads, detail, steps, advice, ...view}} = numbers.look(data, choice);
  const read = say => Object.fromEntries(ads.map(({{ad}}) => [ad, say(ad)]));
  const more = {{steps: read(steps), advice: read(advice)}};
  return {{...view, detail: groups.map(group => detail(...group)), ...more}};
}})));"""
    done = run(
        ["node", "-"], input=program, check=True, capture_output=True, encoding="utf8"
    )
    return json.loads(done.stdout)


def data_of(page):
    """The data of a page, or of that part of it."""
    if 'id="data">' in page:
        page = page.split('id="data">', 1)[1].split("</script>", 1)[0]
    return json.loads(page)


def view_of(page, **choice):
    """The view of one page, for its text or its data."""
    data = data_of(page) if isinstance(page, str) else page
    return looks([(data, choice)])[0]
