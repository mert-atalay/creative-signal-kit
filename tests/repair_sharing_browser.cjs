// While sharing is on hold, a brief is only something to read. Independent cases for A1 to A4.
// A real browser opens the page, clicks everything on it, and reads what left the page.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { cp, mkdtemp, readFile, rm, writeFile } = require("node:fs/promises");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const { pathToFileURL } = require("node:url");

const root = resolve(__dirname, "..");
const python = process.env.PYTHON || "python";
const kit = (...words) => JSON.parse(execFileSync(python, [join(root, "kit.py"), ...words], {encoding: "utf8", cwd: root, stdio: ["ignore", "pipe", "pipe"]}));

// A private note in the topic, and one that somebody approved for internal use.
const NOTE = "Is the workshop a good gift? Internal ad spend was two thousand dollars.";
const HEADLINE = "Nur intern: eine Buchung kostete uns einundvierzig Euro.";
const LEGACY = {text: "LEGACY-SHEET-TEXT", page: "<!doctype html><p>LEGACY-SHEET-PAGE</p>", name: "legacy-sheet.html", missing: ["LEGACY-SHEET-MISSING"], left: ["LEGACY-SHEET-LEFT"]};

(async () => {
  const home = await mkdtemp(join(tmpdir(), "on-hold-"));
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL || undefined});
  const failed = [];
  // Every case runs, so one failure doesn't hide the next.
  const step = async (name, run) => {
    try { await run(); console.log("ok   " + name); }
    catch (error) { failed.push(name); console.log("FAIL " + name + "\n     " + String(error.message).split("\n").filter(Boolean).slice(0, 14).map(line => line.slice(0, 160)).join("\n     ")); }
  };
  try {
    const brand = join(home, "brand"), folder = join(home, "my-ads"), example = name => join(root, "examples/many-ads", name);
    await cp(example("my-ads"), folder, {recursive: true});
    execFileSync(python, [join(root, "kit.py"), "onboard", brand, "--answers", example("studio.json")], {cwd: root});
    const run = (...words) => kit("--workspace", brand, ...words);
    run("add-ads", folder, "--confirm", run("add-ads", folder).confirmation);
    const topics = JSON.parse(await readFile(example("topics.json"), "utf8")), topicsFile = join(home, "topics.json");
    run("save-topics", example("topics.json"));
    // Without ffprobe the kit can’t read the video, so that ad waits and has no labels.
    const names = run("save-labels", "--with", "assistant").to_label.map(ad => ad.ad);
    const labels = JSON.parse(await readFile(example("labels.json"), "utf8")), given = join(home, "labels.json");
    await writeFile(given, JSON.stringify(Object.fromEntries(names.map(name => [name, labels[name]]))));
    run("save-labels", "--labels", given, "--assistant", "example");
    topics.needs.private_note = NOTE;
    await writeFile(topicsFile, JSON.stringify(topics));
    run("save-topics", topicsFile);
    const briefs = JSON.parse(await readFile(example("briefs.json"), "utf8")), briefsFile = join(home, "briefs.json");
    briefs.briefs[0].question = "private_note";
    await writeFile(briefsFile, JSON.stringify(briefs));
    run("next-briefs", "--briefs", briefsFile, "--assistant", "example");
    run("next-briefs", "--choose", "brief-001", "--drop", "brief-003");
    const approved = join(home, "approved.json");
    await writeFile(approved, JSON.stringify({"brief-001": {headline: HEADLINE, pictures: ["ad-007"]}}));
    run("next-briefs", "--approve", approved);
    const page_ = join(brand, "ads/index.html"), saved = await readFile(page_, "utf8");

    // Opens a page and keeps a list of everything that tries to leave it.
    const open = async (path, width) => {
      const context = await browser.newContext({viewport: {width, height: 860}, offline: true, acceptDownloads: true});
      await context.grantPermissions(["clipboard-read", "clipboard-write"]);
      const page = await context.newPage(), out = [];
      page.setDefaultTimeout(5000);
      page.on("download", file => out.push("download " + file.suggestedFilename()));
      page.on("pageerror", error => out.push("error " + error.message));
      page.on("popup", () => out.push("popup"));
      page.on("request", request => /^https?:/.test(request.url()) && out.push("network " + request.url()));
      await page.exposeFunction("leaving", words => { out.push(words); });
      await page.addInitScript(() => {
        const say = (kind, words) => window.leaving(kind + " " + String(words).slice(0, 200));
        const make = URL.createObjectURL.bind(URL);
        URL.createObjectURL = one => { say("object", one.type); return make(one); };
        const clipboard = navigator.clipboard;
        if (clipboard) for (const name of ["writeText", "write"]) {
          const old = clipboard[name].bind(clipboard);
          clipboard[name] = words => { say("clipboard", words); return old(words); };
        }
        const command = document.execCommand.bind(document);
        document.execCommand = (name, ...rest) => { say("command", name); return command(name, ...rest); };
        // Also a copy or a drag that the page fills itself.
        for (const name of ["copy", "cut"]) document.addEventListener(name, () => say(name, getSelection()));
        const share = navigator.share && navigator.share.bind(navigator);
        if (share) navigator.share = what => { say("share", JSON.stringify(what)); return Promise.resolve(); };
      });
      await page.goto(pathToFileURL(path).href + "#briefs");
      await page.locator("h1", {hasText: "Briefs"}).waitFor();
      return {page, out, main: page.locator("main"), close: () => context.close()};
    };

    // No control that shares, and nothing leaves when somebody clicks all there is.
    const silent = async ({page, main, out}) => {
      const controls = await main.locator("a, button, [role=button], summary, input").evaluateAll(all => all.map(one => [one.innerText || one.value || "", one.getAttribute("aria-label") || "", one.title || "", one.hasAttribute("download") ? "download" : ""].join(" ").trim()));
      assert.equal(await main.locator("iframe, object, embed, a[download], a[href^='blob:'], a[href^='data:']").count(), 0);
      for (const one of await main.locator("summary").all()) if (await one.isVisible()) await one.click();
      for (const one of await main.locator("button").all()) if (await one.isVisible()) await one.click();
      await page.waitForTimeout(300);
      const sharing = controls.filter(words => /\b(copy|download|save|send|share|export|print)\b/i.test(words));
      const selected = await page.evaluate(() => String(getSelection()));
      assert.deepEqual({left: [...new Set(out)], sharing, selected}, {left: [], sharing: [], selected: ""});
    };

    for (const width of [1366, 390]) {
      await step(`A1 control: the operator reads the whole brief (${width})`, async () => {
        const shown = await open(page_, width), brief = shown.main.locator("article", {hasText: "brief-001"});
        const words = await brief.innerText();
        for (const said of [NOTE, "Two hands, one bowl", "Give an afternoon they’ll remember", "Does the studio sell a class as a gift?"]) assert.ok(words.includes(said), said);
        assert.match(words, /Chosen/);
        assert.equal(await shown.main.locator("article").count(), 3);
        assert.ok(await shown.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        await shown.close();
      });

      await step(`A1, A2 no copy, no download and no selection of a brief (${width})`, async () => {
        const shown = await open(page_, width);
        await silent(shown);
        await shown.close();
      });

      await step(`A2 control: the operator reads what was approved (${width})`, async () => {
        const shown = await open(page_, width), brief = shown.main.locator("article", {hasText: "brief-001"});
        for (const one of await brief.locator("summary").all()) if (await one.isVisible()) await one.click();
        assert.ok((await brief.innerText()).includes(HEADLINE), "The operator can’t read what was approved");
        await shown.close();
      });

      await step(`A4 the operator sees which picture was approved (${width})`, async () => {
        const data = JSON.parse(saved.split('id="data">')[1].split("</script>")[0]);
        const {private: own} = data.briefs.find(brief => brief.id === "brief-001");
        assert.ok(own, "The page has no private view of the approvals");
        const {pic} = own.pictures.find(one => one.ad === "ad-007"), shown = await open(page_, width);
        const sources = await shown.main.locator("article", {hasText: "brief-001"}).locator("img").evaluateAll(all => all.map(img => img.src));
        assert.ok(sources.includes(data.pics[pic] || pic), "The picture isn’t in the brief");
        await shown.close();
      });
    }

    await step("A3 the page holds no finished sheet and no old approval", async () => {
      const data = JSON.parse(saved.split('id="data">')[1].split("</script>")[0]);
      for (const brief of data.briefs) for (const key of ["sheet", "approved"]) assert.ok(!(key in brief), `${brief.id} has ${key}`);
      assert.deepEqual(saved.match(/createObjectURL|Download the brief|two-hands-one-bowl\.html/g) || [], []);
    });

    // An old page can have a finished sheet in its data. The page of now doesn't look at it.
    const legacy = async (name, sheet) => {
      const path = join(home, name);
      await writeFile(path, saved.replace(/(<script type="application\/json" id="data">)(.*?)(<\/script>)/s, (all, open_, json, close) => {
        const data = JSON.parse(json);
        for (const brief of data.briefs) brief.sheet = sheet;
        return open_ + JSON.stringify(data).replaceAll("<", "\\u003c") + close;
      }));
      return path;
    };
    for (const [name, sheet] of [["finished", LEGACY], ["stopped", {stops: ["LEGACY-SHEET-STOP. Approve other words."]}]])
      await step(`A3 a ${name} sheet in old data is ignored`, async () => {
        const shown = await open(await legacy(name + ".html", sheet), 1366);
        const inside = await shown.page.evaluate(() => [...document.body.children].filter(one => one.tagName !== "SCRIPT").map(one => one.outerHTML).join(""));
        assert.deepEqual([...new Set(inside.match(/LEGACY-SHEET-\w+|legacy-sheet/g) || [])], [], "Words of the old sheet are on the page");
        await silent(shown);
        await shown.close();
      });

    if (failed.length) throw new Error(failed.length + " cases failed");
    console.log("On hold: a brief can be read, and nothing of it leaves the page");
  } finally {
    await browser.close();
    await rm(home, {recursive: true, force: true});
  }
})().catch(error => { console.error(String(error.message).split("\n")[0]); process.exitCode = 1; });
