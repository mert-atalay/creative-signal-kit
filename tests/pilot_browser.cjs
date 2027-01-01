// Fill in the pilot form with made-up answers, and add up the file it saves.
const { chromium } = require("playwright");
const axe = require("axe-core");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { mkdtemp, readFile, rm, writeFile } = require("node:fs/promises");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const { pathToFileURL } = require("node:url");

const root = resolve(__dirname, ".."), python = process.env.PYTHON || "python";
(async () => {
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL || undefined}), home = await mkdtemp(join(tmpdir(), "pilot-"));
  try {
    const html = join(home, "form.html");
    await writeFile(html, execFileSync(python, ["-B", "-c", "import sys; from tools.pilot import form; sys.stdout.buffer.write(form().encode())"], {cwd: root}));
    for (const width of [1280, 390]) {
      const page = await browser.newPage({viewport: {width, height: 900}, offline: true}), errors = [];
      page.on("pageerror", error => errors.push(error.message)); page.on("console", one => { if (one.type() === "error") errors.push(one.text()); });
      await page.goto(pathToFileURL(html).href);
      const scan = async () => {
        await page.evaluate(axe.source);
        assert.deepEqual(await page.evaluate(async () => (await axe.run(document, {runOnly: {type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}})).violations.map(rule => [rule.id, rule.nodes.map(node => node.target)])), []);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      };
      await scan();
      await page.click("#save");
      assert.match(await page.innerText("#said"), /Still open: your number, which time it is, the questions/);
      await page.fill("#person", "3"); await page.getByLabel("The first time").check();
      await page.fill("#minutes", "7"); await page.locator("input[name=help][value=no]").check(); await page.locator("input[name=private][value=no]").check();
      for (const [n, name, value] of [[1, "repeat", "vase"], [2, "evidence", "unsure"], [3, "change", "first"]]) {
        const part = page.locator("#questions section").nth(n - 1);
        assert.ok(await part.locator("fieldset").isHidden());  // The time starts with the question.
        await part.getByRole("button", {name: "Show the question"}).click();
        await part.locator(`input[name=${name}][value=${value}]`).check();
        await part.getByRole("button", {name: "That’s my answer"}).click();
      }
      await scan();
      if (process.env.SHOTS) await page.screenshot({path: join(process.env.SHOTS, `pilot-${width}.png`), fullPage: true});
      const [file] = await Promise.all([page.waitForEvent("download"), page.click("#save")]);
      assert.equal(file.suggestedFilename(), "pilot-3-first.json");
      const saved = join(home, width + ".json"); await file.saveAs(saved);
      assert.deepEqual(Object.values(JSON.parse(await readFile(saved, "utf8")).tasks).map(one => one.answer), ["vase", "unsure", "first"]);
      const done = JSON.parse(execFileSync(python, ["-B", "tools/pilot.py", "count", saved], {cwd: root, encoding: "utf8"}));
      assert.deepEqual([done.decision, done.people, done.first.evidence.right], ["too few people", 1, "0 of 1"]);
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally { await browser.close(); await rm(home, {recursive: true, force: true}); }
})().catch(error => { console.error(error); process.exit(1); });
