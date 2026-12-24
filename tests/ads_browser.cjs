// Bring in the made-up ads as a person does, then use My ads in a real browser.
const { chromium } = require("playwright");
const axe = require("axe-core");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { cp, mkdtemp, readFile, rm, writeFile } = require("node:fs/promises");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const { pathToFileURL } = require("node:url");

const root = resolve(__dirname, "..");
const python = process.env.PYTHON || "python";
const kit = (...words) => JSON.parse(execFileSync(python, [join(root, "kit.py"), ...words], {encoding: "utf8", cwd: root}));

(async () => {
  const home = await mkdtemp(join(tmpdir(), "many-ads-"));
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL || undefined});
  try {
    const brand = join(home, "brand"), folder = join(home, "my-ads");
    await cp(join(root, "examples/many-ads/my-ads"), folder, {recursive: true});
    execFileSync(python, [join(root, "kit.py"), "onboard", brand, "--answers", join(root, "examples/many-ads/studio.json")], {cwd: root});
    const look = kit("--workspace", brand, "add-ads", folder);
    kit("--workspace", brand, "add-ads", folder, "--confirm", look.confirmation);
    const example = name => join(root, "examples/many-ads", name);
    const run = (...words) => kit("--workspace", brand, ...words);
    // Without ffprobe the kit can’t read the video, so that ad waits and has no labels.
    run("save-topics", example("topics.json"));
    const names = run("save-labels", "--with", "assistant").to_label.map(ad => ad.ad);
    const labels = JSON.parse(await readFile(example("labels.json"), "utf8"));
    const given = join(home, "labels.json");
    await writeFile(given, JSON.stringify(Object.fromEntries(names.map(name => [name, labels[name]]))));
    run("save-labels", "--labels", given, "--assistant", "example");
    run("next-briefs", "--briefs", example("briefs.json"), "--assistant", "example");
    run("next-briefs", "--choose", "brief-001", "--drop", "brief-003");
    // Two new ads: one like an ad that ran, and one like none.
    for (const [name, headline] of [["vase-new", "Tall vases need grog."], ["gift", "Give them an afternoon with clay."]]) {
      const picture = join(root, "examples/many-ads/new-ads", name + ".png");
      const found = run("check-ad", picture, "--headline", headline, "--text", "none", "--permission", "yes");
      assert.equal(found.answer, "One step left");
      run("check-ad", found.ad, "--labels", example("new-labels.json"), "--assistant", "example");
    }

    for (const width of [1366, 390]) {
      const page = await browser.newPage({viewport: {width, height: 860}, offline: true});
      const errors = [];
      page.on("pageerror", error => errors.push(error.message));
      page.on("console", message => message.type() === "error" && errors.push(message.text()));
      page.on("request", request => /^https?:/.test(request.url()) && errors.push("Unexpected network request"));
      page.setDefaultTimeout(5000);
      const check = async name => {
        const found = await page.evaluate(async () => {
          const tags = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
          const report = await window.axe.run(document, {runOnly: {type: "tag", values: tags}});
          return report.violations.map(rule => [rule.id, rule.nodes.map(node => node.target)]);
        });
        assert.deepEqual(found, [], name);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name);
      };
      const phone = width < 600, menu = page.locator("#menu"), main = page.locator("main");
      const heading = words => page.locator("h1", {hasText: words}).waitFor();
      const go = async name => {
        if (phone) await page.getByRole("button", {name: "Menu"}).click();
        const more = menu.locator("details:not([open]) summary");
        const link = menu.getByRole("link", {name, exact: false}).first();
        if (await more.count() && !(await link.isVisible())) await more.click();
        await link.click();
        if (name !== "Compare two ads") await heading(name);
      };

      // From the start page, one click away.
      await page.goto(pathToFileURL(join(brand, "index.html")).href);
      await page.getByRole("link", {name: "Open My ads"}).first().click();
      await page.evaluate(axe.source);
      await heading("My ads");
      assert.equal(await menu.isVisible(), !phone);

      // Every page of the menu opens, has one heading and nothing sticking out.
      const more = menu.locator("details");
      assert.equal(await more.getAttribute("open"), null, "The extra pages stay out of the way");
      const pages = await menu.locator("a[data-to]").evaluateAll(all => all.map(a => a.dataset.to).filter(to => to !== "board"));
      assert.ok(pages.length >= 26);
      for (const to of pages) {
        if (phone) await page.getByRole("button", {name: "Menu"}).click();
        const link = menu.locator(`a[data-to="${to}"]`);
        if (!(await link.isVisible())) await more.locator("summary").click();
        await link.click();
        await page.waitForFunction(() => document.activeElement.id === "main");
        assert.equal(await page.locator("h1").count(), 1, to);
        assert.equal(await menu.locator(`a[data-to="${to}"]`).getAttribute("aria-current"), "page", to);
        assert.equal(await menu.locator("[aria-current]").count(), 1, to);
        if (phone) assert.equal(await menu.isVisible(), false, "The menu closes after a choice");
        await check(to);
      }

      if (phone) {
        await page.getByRole("button", {name: "Menu"}).click();
        await menu.locator("[aria-current]").click();
        assert.equal(await menu.isVisible(), false, "It also closes on the page that is open");
      }

      // Groups: all ads are in one of them, and a group shows its own.
      await go("Themes");
      const chips = await main.locator(".card .chip").allInnerTexts();
      const sizes = chips.map(text => text.match(/^(\d+) ads?$/)).filter(Boolean).map(found => Number(found[1]));
      assert.equal(sizes.reduce((a, b) => a + b, 0), 12);
      await main.locator("a.card", {hasText: "Studio orientation"}).click();
      await heading("Studio orientation");
      assert.equal(await main.locator(".ad").count(), 2);
      assert.match(await main.innerText(), /hint for your next test\. It isn’t\s+proof/);
      await check("one group");
      await main.locator(".ad", {hasText: "Door"}).click();
      await heading("Door");
      for (const more of await main.locator("summary:visible").all()) await more.click();
      assert.match(await main.innerText(), /The red door is ours\.[^]*2 versions[^]*Your first class starts here\./);
      await check("one ad");
      await page.goBack();
      await heading("Studio orientation");

      // How a group is doing comes with its rule, and what nobody tried stays closed.
      await go("Hooks");
      assert.match(await main.locator("a.card", {hasText: "How to"}).innerText(), /Works well/);
      assert.match(await main.locator("a.card", {hasText: "Direct address"}).innerText(), /Costs more/);
      assert.equal(await main.locator("a.card", {hasText: "Needs your check"}).locator(".chip").count(), 1);
      await main.getByText("How the kit decides what works well").click();
      assert.match(await main.locator(".rule").innerText(), /USD 7\d\.00 is what 5 results cost[^]*minimum-spend 250/);
      assert.equal(await main.getByText("Starts with a customer’s own words.").isVisible(), false);
      await main.getByText(/^\d+ ideas$/).click();
      assert.equal(await main.getByText("Starts with a customer’s own words.").isVisible(), true);
      await check("hooks, all open");

      // A landing page has slashes in its name. An ad leads there and back.
      await go("Landing pages");
      await main.locator("a.card", {hasText: "/classes/first-visit"}).click();
      await heading("/classes/first-visit");
      assert.equal(await main.locator(".ad").count(), 2);
      await main.locator(".ad", {hasText: "Apron"}).click();
      await heading("Apron");
      await main.getByRole("link", {name: "harbour.kilnleaf.example/classes/first-visit"}).click();
      await heading("/classes/first-visit");
      await go("What moved");
      assert.match(await main.innerText(), /Spend is growing[^]*First hour[^]*USD 127\.40 → USD 169\.08/);

      // All ads: choices, sorting and a search that also reads the post text.
      await go("All ads");
      const seen = () => main.locator(".ad:visible").count();
      const choose = name => main.getByRole("button", {name}).click();
      assert.equal(await seen(), 12);
      await choose(/^Ready/);
      assert.equal(await seen(), look.ready);
      await choose(/^Needs something/);
      assert.equal(await seen(), 12 - look.ready);
      assert.equal(await main.getByRole("button", {name: /^Needs something/}).getAttribute("aria-pressed"), "true");
      assert.match(await main.innerText(), /Add the picture for card 3\./);
      await choose(/^All/);
      await page.getByLabel("Find an ad").fill("FINGERPRINT porcelain");
      assert.equal(await seen(), 1);
      assert.match(await main.innerText(), /1 ad shown/);
      await page.getByLabel("Find an ad").fill("no such words");
      assert.equal(await seen(), 0);
      await check("nothing found");
      await page.getByLabel("Find an ad").fill("");
      await page.getByLabel("Sort by").selectOption({label: "Cost per result"});
      const costs = (await main.locator(".ad").allInnerTexts()).map(text => Number(text.match(/Cost per result\s+USD ([\d.]+)/)?.[1])).filter(Boolean);
      assert.deepEqual(costs, [...costs].sort((a, b) => a - b));

      // Unsure labels, the variety check and the briefs a person chooses from.
      await go("Labels");
      assert.match(await main.innerText(), /Hooks: Result first[^]*save-labels --agree hook_tactic=result_first/);
      await go("Variety check");
      assert.match(await main.innerText(), /Do they look different\?[^]*Do they say something different\?[^]*How do I choose the clay for my project\?[^]*No ad for this yet[^]*Gift givers/);
      const table = main.getByRole("region", {name: "Who gets which answer"});
      assert.deepEqual(await table.locator("thead th").allInnerTexts(), ["Question", "First time visitors", "Returning makers", "Gift givers"]);
      assert.match(await table.locator("tbody tr").nth(1).innerText(), /Problem aware[^]*Solution aware 17%[^]*No ad/);
      await go("Labels");
      const text = await main.innerText();
      assert.match(text, /Easy: your AI assistant\s+You use this[^]*Advanced: your own vision agent[^]*save-labels --with hosted/);
      assert.match(text, /Look-alike ads with different labels[^]*On the screen[^]*save-labels --same ad-001-v2:visual_device=/);
      await go("Check a new ad");
      assert.deepEqual(await main.locator("article h2").allInnerTexts(), ["New idea", "Almost the same ad"]);
      assert.match(await main.locator("article").nth(1).innerText(), /nearly the same as in “Vase”\. It also says the same[^]*The closest ads[^]*Vase[^]*USD/);
      assert.match(await main.innerText(), /It isn’t a score from Meta/);
      assert.ok(await main.locator("article img").first().evaluate(img => img.naturalWidth > 0));
      await main.locator("article .card").first().click();
      await heading("Vase");
      await go("Briefs");
      assert.deepEqual(await main.locator("article h2").allInnerTexts(), ["Two hands, one bowl", "Ask the teacher anything", "Your first mug, both ways"]);
      assert.match(await main.innerText(), /Chosen[^]*Choose brief-002[^]*Dropped[^]*In development/);
      if (process.env.SHOTS) await page.screenshot({fullPage: true, path: join(process.env.SHOTS, `briefs-${width}.png`)});

      // A link to a page that isn’t there, then the board and the way back.
      await page.evaluate(() => { location.hash = "#g/nothing"; });
      await main.getByRole("link", {name: "Go to the first page"}).click();
      await heading("My ads");
      await go("Compare two ads");
      await page.locator(".card").first().waitFor();
      assert.match(await page.innerText("#caption"), /Campaign Choose your clay|Campaign First class/);
      await page.getByRole("link", {name: "My ads"}).click();
      await heading("My ads");
      assert.deepEqual(errors, []);
      await page.close();
    }

    // Purchases with their cost, on a week and on a month.
    for (const days of [7, 28]) for (const width of [1366, 390]) {
      const shop = join(home, `shop-${days}-${width}`);
      execFileSync(python, [join(root, "tests/results_folder.py"), shop + "-ads", String(days)], {cwd: root});
      const load = (...words) => kit("--workspace", shop, "load-ads", ...words);
      const found = load("--route", "files");
      load("--confirm", found.confirmation);
      const page = await browser.newPage({viewport: {width, height: 860}, offline: true});
      const errors = [];
      page.on("pageerror", error => errors.push(error.message));
      page.on("console", message => message.type() === "error" && errors.push(message.text()));
      page.setDefaultTimeout(5000);
      const check = async name => {
        await page.evaluate(axe.source);
        const wrong = await page.evaluate(async () => (await window.axe.run()).violations.map(rule => rule.id));
        assert.deepEqual(wrong.filter(id => !["region", "landmark-unique", "heading-order"].includes(id)), [], name);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name);
      };
      await page.goto(pathToFileURL(join(shop, "ads/index.html")).href + "#ads");
      const cards = await page.locator(".ad").allInnerTexts();
      assert.deepEqual(cards.map(text => text.match(/Headline \d/)[0]), ["Headline 3", "Headline 2", "Headline 1"]);
      assert.match(cards[2], /Website purchases\s+\d+\s+Cost per result\s+USD 5\.00/);
      assert.match(cards[0], /Website purchases\s+0\s+Cost per result\s+–/);
      assert.match(await page.innerText("main"), /7-day click[^]*can still rise/);
      assert.equal(await page.getByText("too short to pick a winner").count(), days === 7 ? 1 : 0);
      await check("results");
      // The one with another picture in stories shows both on its own page.
      const shown = page.getByAltText("Picture of this ad in other placements");
      for (const n of [0, 1, 2]) {
        await page.locator(".ad").nth(n).click();
        await page.locator(".ad").first().waitFor({state: "detached"});
        if (await shown.count()) break;
        await page.goBack();
        await page.locator(".ad").first().waitFor();
      }
      if (!await shown.isVisible()) await page.getByText("Picture in other placements").click();
      assert.equal(await shown.isVisible(), true);
      await check("another picture");
      await page.goto(pathToFileURL(join(shop, "ads/board.html")).href);
      await page.locator(".card").first().waitFor();
      assert.match(await page.innerText("#kpis"), /Website purchases[^]*Cost \/ result/i);
      await page.selectOption("#sort", "cpl");
      assert.match(await page.locator(".card").first().innerText(), /Made-up ad 1/);
      assert.equal(await page.locator("#quick").isVisible(), days === 7);
      assert.equal(await page.locator(".stamp").count(), days === 7 ? 0 : 3);
      if (days === 28) {
        await page.selectOption("#range", "7");
        assert.equal(await page.locator(".stamp").count(), 0);
        assert.match(await page.innerText("#quick"), /look at 7 days/);
        await page.selectOption("#range", "28");
        assert.equal(await page.locator("#quick").isVisible(), false);
      }
      for (const n of [0, 1]) await page.locator(".pick").nth(n).click();
      await page.locator("#compare").click();
      const compared = await page.locator("#dialog").innerText();
      if (days === 7) assert.match(compared, /too short to pick a winner/);
      assert.equal(/Clear gap|Too close to call/.test(compared), days !== 7);
      assert.deepEqual(errors, []);
      if (process.env.SHOTS) await page.screenshot({path: join(process.env.SHOTS, `board-${days}-${width}.png`)});
      await page.close();
    }

    // Two ads left out for their story picture, until a person says it's one idea.
    const ideas = join(home, "ideas");
    execFileSync(python, [join(root, "tests/results_folder.py"), ideas + "-ads", "14", "2"], {cwd: root});
    const again = (...words) => kit("--workspace", ideas, "load-ads", ...words);
    const asked = again("--route", "files");
    assert.match(asked.ask.join(), /In 2 ads/);
    again("--confirm", asked.confirmation);
    for (const answered of [false, true]) {
      if (answered) again("--confirm", again("--same-idea", "yes").confirmation, "--same-idea", "yes");
      const page = await browser.newPage({viewport: {width: 1366, height: 860}, offline: true});
      page.setDefaultTimeout(5000);
      await page.goto(pathToFileURL(join(ideas, "ads/index.html")).href + "#ads");
      assert.equal(await page.getByText("Not compared", {exact: true}).count(), answered ? 0 : 2);
      const every = await page.locator(".ad").evaluateAll(all => all.map(ad => ad.getAttribute("href")));
      let confirmed = 0;
      for (const one of every) {
        await page.goto(pathToFileURL(join(ideas, "ads/index.html")).href + one);
        await page.getByRole("link", {name: "← All ads"}).waitFor();
        confirmed += await page.getByText("You confirmed that the pictures").count();
      }
      assert.equal(confirmed, answered ? 2 : 0);
      if (process.env.SHOTS) await page.screenshot({fullPage: true, path: join(process.env.SHOTS, `idea-${answered}.png`)});
      await page.goto(pathToFileURL(join(ideas, "ads/board.html")).href);
      await page.locator(".card").first().waitFor();
      assert.equal(await page.locator("#notice").isVisible(), !answered);
      if (!answered) assert.equal(await page.innerText("#notice"), "2 ads aren’t compared here. They spent USD 1,260.00.");
      await page.close();
    }
    const html = await readFile(join(brand, "ads/index.html"), "utf8");
    assert.doesNotMatch(html, /99000000000/);
    console.log("My ads: menu, groups, search, labels, briefs, results, board and accessibility at 2 widths");
  } finally {
    await browser.close();
    await rm(home, {recursive: true, force: true});
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
