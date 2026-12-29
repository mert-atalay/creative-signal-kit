"""What a person reads on My ads, in a real browser without a network. For tests."""

import json
import os
from shutil import which
from subprocess import run
from unittest import SkipTest

SCRIPT = """
let playwright;
try { playwright = require("playwright"); } catch { process.exit(9); }
const [page, ...routes] = process.argv.slice(2);
(async () => {
  const browser = await playwright.chromium.launch({channel: process.env.CHROME_CHANNEL || undefined})
    .catch(() => process.exit(9));
  const tab = await browser.newPage({offline: true});
  const errors = [], found = {};
  tab.on("pageerror", error => errors.push(error.message));
  for (const route of routes) {
    await tab.goto("about:blank");
    await tab.goto(require("node:url").pathToFileURL(page).href + "#" + route);
    await tab.waitForSelector("main h1");
    // Closed parts count too. A person can open them.
    await tab.evaluate(() => document.querySelectorAll("details").forEach(one => one.open = true));
    found[route] = await tab.locator("main").innerText();
  }
  await browser.close();
  console.log(JSON.stringify({found, errors}));
})().catch(error => { console.error(error); process.exit(1); });
"""


def read(page, *routes):
    """The words of these pages, such as `briefs` or `ad/ad-001`."""
    if not which("node"):
        raise SkipTest("Needs node")
    done = run(
        ["node", "-", str(page), *routes],
        input=SCRIPT,
        capture_output=True,
        encoding="utf8",
        env=os.environ,
    )
    if done.returncode == 9:
        raise SkipTest("Needs playwright with a browser")
    if done.returncode:
        raise AssertionError(done.stderr[-2000:])
    said = json.loads(done.stdout)
    if said["errors"]:
        raise AssertionError(said["errors"])
    return said["found"]
