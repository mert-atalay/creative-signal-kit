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
    const canReadVideo = execFileSync(python, ['-c', 'import shutil; print(int(bool(shutil.which("ffprobe"))))'], {encoding:"utf8"}).trim() === '1';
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
    const approved = join(home, "approved.json");
    await writeFile(approved, JSON.stringify({"brief-001": {headline: "Give them an afternoon with clay", pictures: ["ad-003"]}}));
    run("next-briefs", "--approve", approved);
    // Two new ads: one like an ad that ran, and one like none.
    for (const [name, headline, text] of [["vase-new", "Tall vases need grog.", "Ground, fired clay helps a tall wall stand up."], ["gift", "Give them an afternoon with clay.", "One class, one bowl, wrapped for you."]]) {
      const picture = join(root, "examples/many-ads/new-ads", name + ".png");
      const found = run("check-ad", picture, "--headline", headline, "--text", text, "--permission", "yes");
      assert.equal(found.answer, "One step left");
      run("check-ad", found.ad, "--labels", example("new-labels.json"), "--assistant", "example");
    }
    // Made-up signals of Meta, from long ago. So the page has to call them old.
    const page_py = join(root, "examples/many-ads");
    execFileSync(python, ["-c", "import sys, pathlib; sys.path.insert(0, sys.argv[1]); import page; page.signals(pathlib.Path(sys.argv[2]))", page_py, brand], {cwd: root});

    // Same fingerprint chain as test_look_alike.Views. The middle pair is close
    // but split across two groups. Only the data changes, leaving script checks intact.
    const splitPage = join(home, "two-groups.html");
    const report = await readFile(join(brand, "ads/index.html"), "utf8");
    await writeFile(splitPage, report.replace(/(<script type="application\/json" id="data">)(.*?)(<\/script>)/s, (_, start, json, end) => {
      const sample = JSON.parse(json);
      const marks = ["324d4d8e-4c4d4c30", "324d4d8e-4c4d4ccf", "324d4d8e-4c4db3cf", "324d4d8e-4cb2b3cf"];
      const ads = ["Seat", "Two clays", "Mug", "Vase"].map(title => sample.ads.find(ad => ad.title === title));
      ads.forEach((ad, i) => { ad.runs[0][1] = marks[i]; });
      ads[1].title = "Clay <b>set</b>";
      ads[2].title = "Mug & bowl";
      return start + JSON.stringify(sample).replaceAll("<", "\\u003c") + end;
    }));

    const table = async name => {
      const [head, ...lines] = (await readFile(join(folder, name), "utf8")).replace("\ufeff", "").trim().split(/\r?\n/);
      const cells = line => (line.match(/("([^"]|"")*"|[^,]*)(,|$)/g) || []).map(cell => cell.replace(/,$/, "").replace(/^"|"$/g, ""));
      const keys = cells(head).map(key => key.toLowerCase());
      return lines.map(line => Object.fromEntries(cells(line).map((cell, n) => [keys[n], cell])));
    };
    const results = (await table("results.csv")).map(row => ({id: row["ad id"], day: row.day, spend: row["amount spent (usd)"],
      seen: Number(row.impressions), clicks: Number(row["outbound clicks"]),
      plays: Number(row["3-second video plays"]), half: Number(row["video plays at 50%"])}));
    const campaigns = Object.fromEntries((await table("ads.csv")).map(row => [row["ad id"], row.campaign]));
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
        if (name !== "Compare two ads") await heading(name === "Overview" ? "My ads" : name);
      };

      // From the start page, one click away.
      await page.goto(pathToFileURL(join(brand, "index.html")).href);
      await page.getByRole("link", {name: "Open My ads"}).first().click();
      await page.evaluate(axe.source);
      await heading("My ads");
      assert.equal(await menu.isVisible(), !phone);

      const shortcuts = main.getByRole("region", {name: "Explore creative tags"}).locator("a");
      assert.equal(await shortcuts.count(), 8);
      await shortcuts.first().click();
      await heading("Themes");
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

      // Meta's view and the kit's are side by side, and a set's word stays with the set.
      await go("What Meta says");
      const meta = await main.innerText();
      for (const words of [/Old\. Meta’s signals|Old\. They were read on/, /MADE_UP_LOW/, /Meta doesn’t publish what counts as good/, /The kit sees in your loaded ads/, /Not available/]) assert.match(meta, words);
      assert.doesNotMatch(meta, /\d{14}/);
      await main.getByRole("link", {name: "Seat"}).first().click();
      await heading("Seat");
      const ofMeta = main.locator(".box", {has: page.getByRole("heading", {name: "What Meta says"})});
      assert.match(await ofMeta.innerText(), /SEEN_OFTEN[^]*The rating is about the set, not about this ad/);
      assert.doesNotMatch(await ofMeta.innerText(), /MADE_UP_LOW/);
      await check("an ad with a signal of its own");
      await ofMeta.getByRole("link", {name: "Harbour (First class)"}).click();
      await heading("What Meta says");
      assert.match(await main.innerText(), /MADE_UP_LOW/);
      assert.doesNotMatch(await main.innerText(), /MADE_UP_HIGH/);
      await check("one ad set");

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
      const edit = main.locator(".tag-edit");
      const corrected = edit.getByLabel("Corrected value");
      await corrected.selectOption({index: 1});
      assert.match(await edit.locator("code").innerText(), /save-labels --correct ad-\d+(-v\d+)?:[a-z_]+=[a-z_]+/);
      assert.equal(await edit.getByLabel("Tag to correct").locator('option[value="offer_type"]').count(), 0);
      assert.ok((await main.locator(".labels a[href^='#g/']").first().getAttribute("href")).split("/").length >= 3);
      await check("one ad");
      await page.goBack();
      await heading("Studio orientation");

      // How a group is doing comes with its rule, and what nobody tried stays closed.
      await go("Hooks");
      assert.match(await main.locator("a.card", {hasText: "How to"}).innerText(), /Too few ads[^]*1 ad: 1 works well\./);
      assert.match(await main.locator("a.card", {hasText: "Direct address"}).innerText(), /Too few ads[^]*2 ads: 1 costs more, 1 not clear yet\./);
      assert.equal(await main.locator("a.card", {hasText: "Needs your check"}).locator(".chip").count(), 1);
      await main.getByText("How the kit compares ads and groups").click();
      assert.match(await main.locator(".rule").innerText(), /Worth a test\. At least 5 of its ads[^]*Works well\. A result cost at least 20% less than in your other ads/);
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
      assert.match(await main.innerText(), /The cost changed[^]*(Little|High) spend at a (low|high) cost[^]*From Oct 5 to Nov 1\./);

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
      await page.getByLabel("Find an ad").fill("FINGERPRINT three");
      assert.equal(await seen(), 1);
      assert.match(await main.innerText(), /1 ad shown/);
      await page.getByLabel("Find an ad").fill("no such words");
      assert.equal(await seen(), 0);
      await check("nothing found");
      await page.getByLabel("Find an ad").fill("");
      await page.getByLabel("Sort by").selectOption({label: "Cost per result"});
      const costs = (await main.locator(".ad").allInnerTexts()).map(text => Number(text.match(/Cost per result\s+USD ([\d.]+)/)?.[1])).filter(Boolean);
      assert.deepEqual(costs, [...costs].sort((a, b) => a - b));

      // Days and filters: every number follows. The test adds up the file on its own.
      const spent = (first, last, ads) => results.filter(row => row.day >= first && row.day <= last && (!ads || ads.includes(row.id)))
        .reduce((all, row) => all + Math.round(Number(row.spend) * 100), 0) / 100;
      const dollars = (n, digits) => "USD " + n.toLocaleString("en", {minimumFractionDigits: digits, maximumFractionDigits: digits});
      const ranIn = (first, last, ads) => new Set(results.filter(row => row.day >= first && row.day <= last && ads.includes(row.id)).map(row => row.id)).size;
      const oneOf = name => page.getByRole("combobox", {name, exact: true});
      const pickDays = oneOf("Days"), shown = page.locator("#shown"), openBar = page.getByRole("button", {name: "Days and filters"});
      const tile = name => main.locator(".stats div", {hasText: name}).first();
      await go("Overview");
      assert.equal(await openBar.isVisible(), phone);
      if (phone) await openBar.click();
      assert.equal(await shown.innerText(), "All 12 ads · Oct 5 to Nov 1");
      assert.match(await main.innerText(), /The last 7 days[^]*Oct 26 to Nov 1 next to Oct 19 to Oct 25/);
      await pickDays.focus();
      await pickDays.selectOption({label: "Last 7 days"});
      const last = spent("2026-10-26", "2026-11-01"), before = spent("2026-10-19", "2026-10-25");
      const change = Math.round((last / before - 1) * 100);
      assert.match(await tile("Spend").innerText(), new RegExp(`${dollars(last, 0)}\\s+Up ${change}% from ${dollars(before, 0)}`));
      assert.equal(await shown.innerText(), "All 12 ads · Oct 26 to Nov 1");
      assert.equal(await page.evaluate(() => document.activeElement.id), "pick-days", "The choice keeps the focus");
      await check("last 7 days");
      await go("Top ads");
      assert.match(await main.locator(".rank").innerText(), /(Up|Down) \d+ places?/);
      await oneOf("Campaign").selectOption({label: "First class"});
      const first = Object.entries(campaigns).filter(([, name]) => name === "First class").map(([id]) => id);
      assert.equal(await main.locator(".rank li").count(), first.length);
      assert.equal(await shown.innerText(), `${first.length} of 12 ads · Oct 26 to Nov 1`);
      assert.equal(await menu.locator('a[data-to="ads"] span').textContent(), String(first.length));
      await go("Campaigns");
      assert.equal(await main.locator("h2").count(), 1);
      assert.match(await main.innerText(), new RegExp(`${dollars(spent("2026-10-26", "2026-11-01", first), 2)}[^]*100% of spend`));
      await go("All ads");
      await main.locator(".ad").first().click();
      await main.getByRole("heading", {name: "Results"}).waitFor();
      assert.match(await main.innerText(), /(Up|Down) \d+% from USD[^]*\d days of results\./);
      const address = page.url();

      // Own dates: a date someone types isn't lost, and days that aren't loaded don't count.
      await pickDays.selectOption({label: "Own dates"});
      await page.getByLabel("From", {exact: true}).fill("2026-10-08");
      assert.equal(await page.evaluate(() => document.activeElement.id), "pick-first");
      await page.getByLabel("to", {exact: true}).fill("2026-10-09");
      assert.equal(await shown.innerText(), `${ranIn("2026-10-08", "2026-10-09", first)} of 12 ads · Oct 8 to Oct 9`);
      await page.getByLabel("to", {exact: true}).fill("2027-01-09");
      assert.equal(await shown.innerText(), `${ranIn("2026-10-08", "2026-10-09", first)} of 12 ads · Oct 8 to Oct 9`);
      await page.getByLabel("to", {exact: true}).fill("2026-10-09");
      await check("own dates");
      await go("Overview");
      assert.match(await tile("Spend").innerText(), new RegExp(dollars(spent("2026-10-08", "2026-10-09", first), 0)));
      await page.getByLabel("From", {exact: true}).fill("2026-10-05");
      assert.match(await main.innerText(), /The 5 days before aren’t all loaded, so there is nothing to compare with/);
      assert.match(await main.innerText(), /This is a quick look at 5 days/);
      await oneOf("Kind").selectOption({label: "Carousel"});
      assert.equal(await shown.innerText(), "1 of 12 ads · Oct 5 to Oct 9");
      await oneOf("Campaign").selectOption({label: "Choose your clay"});
      await oneOf("Kind").selectOption({label: "Video"});
      assert.match(await main.innerText(), /No ad ran in these days, or none fits your choice/);
      await page.goto(address);
      await main.getByText("This ad didn’t run in these days, or it doesn’t fit your choice.").waitFor();
      await check("an ad out of view");
      await main.getByRole("button", {name: "Show everything"}).last().click();
      assert.equal(await shown.innerText(), "All 12 ads · Oct 5 to Nov 1");
      assert.equal(await page.evaluate(() => document.activeElement.id), phone ? "bar-button" : "pick-days");
      assert.match(await main.innerText(), /\d\d days of results/);
      if (phone) await openBar.click();
      assert.equal(await pickDays.isVisible(), !phone);

      // New ads: the test finds the first day of each ad in the file on its own.
      await go("New ads");
      const starts = {};
      for (const row of results) if (!(row.id in starts) || row.day < starts[row.id]) starts[row.id] = row.day;
      const fresh = Object.values(starts).filter(day => day > "2026-10-05");
      assert.ok(fresh.length >= 4 && fresh.length < 12);
      const weekly = main.getByRole("region", {name: "New ads per week"}).locator("tbody tr");
      const perWeek = ["2026-10-05", "2026-10-12", "2026-10-19", "2026-10-26"].map((day, n, all) =>
        fresh.filter(one => one >= day && (n === 3 || one < all[n + 1])).length);
      assert.deepEqual((await weekly.allInnerTexts()).map(text => Number(text.split("\t")[1])), perWeek);
      assert.equal(await main.getByRole("region", {name: "The new ads"}).locator("tbody tr").count(), fresh.length);
      assert.match(await main.innerText(), new RegExp(`${12 - fresh.length} ads aren’t counted, because they may have run before`));
      assert.match(await main.innerText(), /Too early to say[^]*Works well/);
      // The ad has enough spend, but its cost advantage could still be luck.
      const uncertain = main.getByRole("region", {name: "The new ads"}).getByRole("row").filter({hasText: "Test tiles"}).locator(".chip");
      assert.match(await uncertain.innerText(), /Not clear yet\s+Looks cheaper\s+72 in 100/);
      assert.match(await uncertain.getAttribute("title"), /USD 13\.20.+other ads cost USD 16\.05/);
      assert.equal(await uncertain.evaluate(e => e.classList.contains("good")), false);
      assert.match(await tile("Average or less").innerText(), /\d+\s+of the \d+ with enough spend/);
      assert.match(await main.innerText(), /Enough spend is USD \d+\.00\. The last number counts ads whose results cost your average of USD 15\.88 or less\./);
      if (phone) await openBar.click();
      await pickDays.selectOption({label: "Last 7 days"});
      assert.equal(await weekly.count(), 1);
      assert.equal(await tile("New ads").innerText().then(text => Number(text.match(/\d+/)[0])), perWeek[3]);
      assert.match(await main.innerText(), /This is a quick look at 7 days/);
      assert.equal(await main.getByText("Average or less").count(), 0, "Nothing is judged after a week");
      await check("new ads of a week");
      await main.getByRole("button", {name: "Show everything"}).click();
      if (phone) await openBar.click();

      // What to change first. The test works the numbers out from the file on its own.
      const sum = (id, key) => results.filter(row => row.id === id).reduce((all, row) => all + row[key], 0);
      const step = name => main.locator(".steps li", {hasText: name});
      const percent = part => (part * 100).toFixed(part < 0.1 ? 2 : 0) + "%";
      await page.evaluate(() => { location.hash = "#ad/ad-007"; });
      await heading("Mug");
      const mug = "99000000000007";
      assert.ok((await step("went to your page").innerText()).includes(percent(sum(mug, "clicks") / sum(mug, "seen"))));
      assert.match(await main.locator(".first").innerText(), /What to change first\s+Weakest step: Result\. People click, and then they don’t go on\. Your other ads lead to the same page/);
      assert.match(await step("of those who clicked").innerText(), /Lower than usual/);
      assert.equal(await main.getByText("How far people watched").count(), 0, "A picture has no plays");
      await main.getByText("How the kit compares").click();
      await check("what to change first");
      // An ad that changed: its results are of all days, and the advice is about now.
      await page.evaluate(() => { location.hash = "#ad/ad-001"; });
      await heading("Door");
      assert.match(await main.innerText(), /Results of all versions/);
      assert.match(await main.locator(".first").innerText(), /This is about version 2, the newest one\./);
      await check("changed ad");
      await page.evaluate(() => { location.hash = "#ad/ad-004"; });
      await heading("Wheel video");
      const film = "99000000000004";
      assert.match(await main.locator(".first").innerText(), /There isn’t enough to compare yet\. It takes 3 other ads of this kind with the same goal, and you have none/);
      // Plays at two points of a video are two counts, so nothing is worked out between them.
      assert.equal(await step("watched to the middle").count(), 0);
      assert.match(await main.innerText(), /Meta counts the plays at each point on its own/);
      assert.ok((await step("watched 3 seconds").innerText()).includes(percent(sum(film, "plays") / sum(film, "seen"))));
      assert.deepEqual(await main.locator(".far dt").allInnerTexts(), ["3 seconds", "A quarter", "Half", "Three quarters", "To the end"]);
      assert.ok((await main.locator(".far dd").first().innerText()).includes(sum(film, "plays").toLocaleString("en")));
      const wide = await main.locator(".track i").evaluateAll(all => all.map(bar => bar.offsetWidth));
      assert.ok(wide[0] > wide[2] && wide[2] > wide[4] && wide[4] > 0);
      await check("how far people watched");

      // One group in more detail: its parts add up, and only its own new ads count.
      await page.evaluate(() => { location.hash = "#g/messaging_theme/material_choices"; });
      await heading("Material choices");
      const usd = text => Number(text.match(/USD ([\d,.]+)/)[1].replace(/,/g, ""));
      const looks = main.getByRole("region", {name: "Visual formats in this group"}).locator("tbody tr");
      const parts = (await looks.allInnerTexts()).map(text => usd(text));
      assert.equal(parts.length, 2);
      const ofGroup = usd(await tile("Share of spend").innerText());
      assert.ok(Math.abs(parts[0] + parts[1] - ofGroup) < 0.011, `${parts} ${ofGroup}`);
      assert.match(await looks.first().innerText(), /Still scene\s+3 ads: 1 works well, 2 cost more\.\s+Too few ads/);
      // Each row says how its own ads do, and for how many of them.
      for (const line of await looks.allInnerTexts()) {
        const count = line.split("\t").at(2).trim();
        assert.ok(line.includes(count === "1" ? "1 ad: 1 " : count + " ads: "), line);
      }
      const monthly = main.getByRole("region", {name: "New ads in this group per month"}).locator("tbody tr");
      const own = ["99000000000006", "99000000000007", "99000000000008", "99000000000009"].filter(id => starts[id] > "2026-10-05");
      assert.deepEqual((await monthly.allInnerTexts()).map(text => Number(text.split("\t")[1])), [own.length, 0]);
      await check("one group");
      await looks.first().getByRole("link").click();
      await heading("Still scene");

      // Unsure labels, the variety check and the briefs a person chooses from.
      await go("Labels");
      assert.match(await main.innerText(), /Hooks: Result first[^]*save-labels --agree hook_tactic=result_first/);
      await go("Variety check");
      assert.doesNotMatch(await main.innerText(), /Close, but not in one group/);
      assert.match(await main.innerText(), /Do they look different\?[^]*Do they say something different\?[^]*How do I choose the clay for my project\?[^]*No ad for this yet[^]*Gift givers/);
      const table = main.getByRole("region", {name: "Who gets which answer"});
      assert.deepEqual(await table.locator("thead th").allInnerTexts(), ["Question", "First time visitors", "Returning makers", "Gift givers"]);
      assert.match(await table.locator("tbody tr").nth(1).innerText(), /Problem aware[^]*Solution aware 11%[^]*No ad/);

      // Ready questions, with the days a person chose in the command.
      await go("Overview");
      // The weekly note says what ask-ads week says, in the same order, and it is about
      // all ads, so the choices below don’t change it. These made-up days are long over.
      const week = main.getByRole("region", {name: "This week"}), note = run("ask-ads", "week");
      assert.deepEqual(await week.locator("dt").allInnerTexts(), note.lines.map(line => line.about));
      const weekly_ = (await week.innerText()).replace(/\s+/g, " ");
      for (const part of note.lines.flatMap(line => line.parts)) assert.ok(weekly_.includes(part.say), part.say);
      assert.match(weekly_, /more than a week ago. Load newer days/);
      await check("weekly note");
      const asks = main.getByRole("region", {name: "Ask your ads"});
      assert.equal(await asks.locator("li").count(), 10);
      assert.match(await asks.innerText(), /“Which ads should I stop\?”[^]*ask-ads$/);
      if (await openBar.isVisible() && !await pickDays.isVisible()) await openBar.click();
      await pickDays.selectOption({label: "Last 7 days"});
      assert.match(await asks.innerText(), /ask-ads --from 2026-10-26 --to 2026-11-01$/);
      await oneOf("Campaign").selectOption({label: "First class"});
      await oneOf("Kind").selectOption({label: "Image"});
      assert.match(await asks.innerText(), /--to 2026-11-01 --campaign ['"]First class['"] --kind image$/);
      await oneOf("Campaign").selectOption({label: "All campaigns"});
      await oneOf("Kind").selectOption({label: "All kinds"});
      await pickDays.selectOption({label: "All 28 days"});
      await go("Variety check");

      // An ad that somebody edited is one ad, however many versions it has.
      assert.match(await main.getByRole("table").filter({hasText: "Step sequence"}).innerText(), /Studio orientation[^]*USD 1,126 · 2 ads/);
      await go("Themes");
      await main.getByRole("link", {name: "Studio orientation"}).first().click();
      assert.match(await main.getByRole("region", {name: "Visual formats in this group"}).innerText(), /Still scene\s+2 ads: 1 works well, 1 costs more\.\s+Too few ads\s+2\s+USD 1,126\.00/);
      await go("Variety check");

      // Which message works with which look: an empty box next to a good one is an idea.
      const byLook = main.getByRole("region", {name: "Which message works with which look"});
      const firstPot = byLook.locator("tbody tr", {hasText: "First pot"});
      assert.match(await firstPot.innerText(), /Too few ads\s+USD 9\.57\s+USD 593 · 1 ad\s+1 works well\./);
      assert.match(await main.locator(".ideas li").first().innerText(), /First pot as [^\n]+\s+“First hour” works well\. It’s about First pot, made as Step sequence, and cost USD 9\.57 per result\./);
      assert.equal(await main.locator(".ideas li").count(), 5);
      const against = (await main.locator(".ideas li").allInnerTexts()).map(text => / But “[^”]+” costs more\. /.test(text));
      assert.deepEqual(against, [...against].sort((a, b) => a - b), "What speaks against an idea puts it last");
      assert.match(await main.innerText(), /keeps the message or the look of an ad that works well and changes the other/);
      await check("message by look");
      await byLook.getByRole("link", {name: "Step sequence"}).click();
      await heading("Step sequence");
      await go("Headlines");
      const same = main.getByRole("region", {name: "Same post text"}).locator("tbody tr");
      assert.equal(await same.count(), 1);
      assert.match(await same.innerText(), /Stoneware forgives a slow start[^]*2 ads: [^]*Too few ads\s+2\s/);
      assert.equal(await same.locator(".strip a").count(), 2);
      await check("same words");
      await go("Labels");
      const text = await main.innerText();
      assert.match(text, /Easy: your AI assistant\s+You use this[^]*Advanced: your own vision agent[^]*save-labels --with hosted/);
      assert.match(text, /Look-alike ads with different labels[^]*On the screen[^]*save-labels --same ad-001-v2:visual_device=/);
      await go("Check a new ad");
      // No claims are approved in this made-up studio, so each draft has one sentence on it.
      const promised = main.locator(".claims");
      assert.equal(await promised.count(), 2);
      assert.match(await promised.first().innerText(), /No approved claims are saved yet/);
      assert.equal(await promised.locator("li").count(), 0);
      const checked = new Set(names.filter(name => labels[name].axes.need).map(name => name.slice(0, 6))).size;
      // The answer comes first. Nobody has read these drafts next to the ads yet, so it stays open.
      assert.deepEqual(await main.locator("article h2").allInnerTexts(), ["Insufficient evidence", `No match in ${checked} of 12 ads`, "Insufficient evidence", "Same picture, other words. The labels match"]);
      const firstPair = main.locator("article").nth(1).locator(".pair").first();
      assert.deepEqual(await firstPair.locator(":scope > dl > dt").allInnerTexts(), ["Look", "Offer", "Proof", "Audience"]);
      await firstPair.getByText("Compare labels and evidence").click();
      assert.match(await firstPair.innerText(), /Reference → your draft/);
      await check("pair detail");
      for (const detail of await main.locator("article details.reason").all()) {
        if (!(await detail.evaluate(el => el.open))) await detail.locator("summary").click();
      }
      assert.match(await main.locator("article").first().innerText(), /couldn’t be checked: [^]*Shelf[^]*next to your 12 uploaded ads/);
      assert.match(await main.locator("article").nth(1).innerText(), /nearly the same as in “Vase”\. It has the same question, audience and reason too\.[^]*didn’t check if both promise the same[^]*The closest ads[^]*Vase[^]*USD/);
      assert.match(await main.locator("article").nth(1).innerText(), /Picture\s+Nearly the same picture\.\s+Nearly the same\s+Words\s+The headline and the post text differ\.[^]*Different\s+Proof[^]*Not known\s+As a test[^]*Next: Read both\./);
      assert.match(await main.innerText(), /It isn’t a score from Meta/);
      assert.ok(await main.locator("article img").first().evaluate(img => img.naturalWidth > 0));
      await main.locator("article .card").first().click();
      await heading("Vase");
      await go("Briefs");
      assert.deepEqual(await main.locator("article h2").allInnerTexts(), ["Two hands, one bowl", "Ask the teacher anything", "Your first pot, before and after"]);
      assert.match(await main.innerText(), /Chosen[^]*Choose brief-002[^]*Dropped[^]*In development/);
      const lines = await main.locator(".finish").allInnerTexts();
      assert.equal(lines.length, 3);
      assert.match(lines[0], /Click rate\s+When\s+At least 8 days and USD 158\.00 of spend, about what 10 results cost\.\s+Good\s+1\.\d\d% or more\. Your usual is 1\.\d\d%\.\s+Not good[^]*In between\s+Wait or test it again\.[^]*Also check the cost\s+A result for USD 12\.70 or less[^]*If it fails\s+Keep the picture/);
      assert.match(lines[2], /Cost per result[^]*USD 12\.70 or less\. Your average is USD 15\.88\.[^]*USD 19\.06 or more, or no result[^]*Clear or luck\s+At USD 158\.00, 1\d results or more are clearly good, \d or fewer clearly bad\.[^]*A result is\s+Class bookings \(7-day click\)/);
      if (process.env.SHOTS) await page.screenshot({fullPage: true, path: join(process.env.SHOTS, `briefs-${width}.png`)});

      // Sharing a brief is on hold. The person still sees what they approved, and its picture.
      const give = main.locator(".give");
      assert.equal(await give.count(), 1, "Only a chosen brief shows it");
      assert.match(await give.innerText(), /What you approved so far[^]*Give them an afternoon with clay[^]*Sharing a brief with a designer is on hold/);
      assert.equal(await give.locator("img").evaluateAll(all => all.filter(img => img.naturalWidth > 0).length), 1);
      assert.equal(await main.locator("a[download]").count(), 0);
      assert.equal(await main.getByRole("button", {name: /copy as text|download/i}).count(), 0);
      await check("briefs");

      // A page from an older kit can hold a finished sheet. This one doesn’t show it.
      const old = await (await browser.newContext({viewport: {width, height: 860}, offline: true})).newPage(), path = join(home, `old-${width}.html`);
      const html = await readFile(new URL(page.url().split("#")[0]), "utf8");
      await writeFile(path, html.replace(/(<script type="application\/json" id="data">)(.*?)(<\/script>)/s, (all, open, json, close) => {
        const shown = JSON.parse(json);
        for (const brief of shown.briefs) brief.sheet = {name: "old.html", text: "An old sheet", html: "<h1>An old sheet</h1>"};
        return open + JSON.stringify(shown).replaceAll("<", "\\u003c") + close;
      }));
      await old.goto(pathToFileURL(path).href + "#briefs");
      await old.locator(".give").waitFor();
      assert.doesNotMatch(await old.locator("body").innerText(), /An old sheet/);
      assert.equal(await old.locator(".give").getByRole("button").count(), 0);
      await old.context().close();

      // A link to a page that isn’t there, then the board and the way back.
      await page.evaluate(() => { location.hash = "#g/nothing"; });
      await main.getByRole("link", {name: "Go to the first page"}).click();
      await heading("My ads");
      await go("Compare two ads");
      await page.locator(".card").first().waitFor();
      assert.match(await page.innerText("#caption"), /Campaign Choose your clay|Campaign First class/);
      await page.getByRole("link", {name: "My ads"}).click();
      await heading("My ads");

      await page.goto(pathToFileURL(splitPage).href);
      await go("Variety check");
      assert.equal(await main.locator("h1").innerText(), "Variety check");
      assert.ok((await main.innerText()).includes("Close, but not in one group: Clay <b>set</b> and Mug & bowl."));
      assert.deepEqual(errors, []);
      await page.close();
    }

    // An account with a week that nobody loaded, no word on which ads run, and results
    // that cost less than a cent.
    const gaps = join(home, "gaps");
    await cp(join(root, "examples/many-ads/my-ads"), gaps + "-ads", {recursive: true});
    execFileSync(python, ["-c", `
import csv, sys
from pathlib import Path
folder = Path(sys.argv[1])
def change(name, how):
    with (folder / name).open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    rows = [row for row in rows if how(row) is not False]
    with (folder / name).open("w", encoding="utf-8", newline="") as file:
        table = csv.DictWriter(file, list(rows[0]))
        table.writeheader()
        table.writerows(rows)
def results(row):
    count = "Results (Class bookings, 7-day click)"
    row[count] = row[count] and str(int(row[count]) * 10000)
    return not "2026-10-19" <= row["Day"] <= "2026-10-25"
change("ads.csv", lambda row: row.pop("Status") and None)
change("results.csv", results)
`, gaps + "-ads"]);
    execFileSync(python, [join(root, "kit.py"), "onboard", gaps, "--answers", join(root, "examples/many-ads/studio.json")], {cwd: root});
    const first = kit("--workspace", gaps, "add-ads", gaps + "-ads");
    kit("--workspace", gaps, "add-ads", gaps + "-ads", "--confirm", first.confirmation);
    {
      const page = await browser.newPage({viewport: {width: 1366, height: 860}, offline: true});
      const errors = [], main = page.locator("main");
      page.on("pageerror", error => errors.push(error.message));
      page.setDefaultTimeout(5000);
      const open = async (hash, title) => {
        await page.goto(pathToFileURL(join(gaps, "ads/index.html")).href + hash);
        await page.locator("h1", {hasText: title}).waitFor();
        return main.innerText();
      };
      const home = await open("#home", "My ads");
      assert.match(home, /There are no numbers for Oct 19 to Oct 25\. If ads ran then, load those days too\./);
      assert.match(home, /Running now\s+–\s+Your files don’t say/);
      assert.match(home, /Cost per result\s+USD 0\.001\d+/);
      assert.equal(await page.getByRole("combobox", {name: "Running"}).count(), 0);
      const still = await open("#moved", "What moved");
      assert.match(still, /There are no numbers for Oct 19 to Oct 25\. If ads ran then, load those days\. Until then, there is nothing to compare with\./);
      assert.doesNotMatch(still, /14 days or more/);
      assert.doesNotMatch(await open("#top", "Top ads"), /Not running/);
      assert.doesNotMatch(await open("#g/format/static", "Image"), /\d running/);
      await page.getByRole("combobox", {name: "Campaign", exact: true}).selectOption({label: "First class"});
      await main.getByText("How the kit compares ads and groups").click();
      assert.match(await main.locator(".rule").innerText(), /less than in the other ads you see, [^]*USD 0\.01 is what 5 results cost on average in the ads you see\./);
      await page.evaluate(() => { location.hash = "#ad/ad-003"; });
      await page.locator("h1", {hasText: "First hour"}).waitFor();
      assert.match(await main.locator(".stands").innerText(), /A result cost USD 0\.00\d+\. A result in the other ads you see cost USD 0\.00\d+\./);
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

    // Four weeks, but only the last three days have a number of results.
    {
      const shop = join(home, "shop-few");
      execFileSync(python, [join(root, "tests/results_folder.py"), shop + "-ads", "28"], {cwd: root});
      const sheet = join(shop + "-ads", "results.csv");
      const [head, ...rows] = (await readFile(sheet, "utf8")).trim().split(/\r?\n/);
      const day = row => row.match(/\d{4}-\d\d-\d\d/)[0], last = [...new Set(rows.map(day))].sort().slice(-3);
      const first = rows[0].split(",")[0];
      await writeFile(sheet, [head, ...rows.filter(row => last.includes(day(row)) || row.startsWith(first + ","))
        .map(row => last.includes(day(row)) ? row : row.replace(/,[^,]*$/, ","))].join("\n") + "\n");
      const load = (...words) => kit("--workspace", shop, "load-ads", ...words);
      load("--confirm", load("--route", "files").confirmation);
      const page = await browser.newPage({viewport: {width: 1366, height: 860}, offline: true});
      page.setDefaultTimeout(5000);
      await page.goto(pathToFileURL(join(shop, "ads/index.html")).href);
      assert.match(await page.innerText("main"), /Only 3 of 28 days have a number of results\. That’s too short to pick a winner\./);
      await page.goto(pathToFileURL(join(shop, "ads/board.html")).href);
      await page.locator(".card").first().waitFor();
      assert.equal(await page.inputValue("#sort"), "spend");
      await page.selectOption("#range", "28");
      await page.selectOption("#sort", "cpl");
      assert.match(await page.innerText("#quick"), /look at 3 days with a number of results\. That’s too short/);
      assert.equal(await page.locator(".stamp").count(), 0);
      // The clicks are there for all four weeks.
      await page.selectOption("#sort", "ctr");
      assert.equal(await page.locator("#quick").isVisible(), false);
      assert.equal(await page.locator(".stamp").count(), 3);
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
    // Mug has rows without any number, and Door has a day without spend. That's never 0.
    const holes = join(home, "holes"), empty = join(home, "holes-ads"), file = join(empty, "results.csv");
    await cp(example("my-ads"), empty, {recursive: true});
    const lines = (await readFile(file, "utf8")).split("\n").map(line => {
      const cells = line.split(",");
      if (line.startsWith("99000000000007,")) return cells.map((cell, n) => n < 2 ? cell : "").join(",");
      if (line.startsWith("99000000000001,2026-10-31,")) return cells.map((cell, n) => n === 2 ? "" : cell).join(",");
      return line;
    });
    await writeFile(file, lines.join("\n"));
    execFileSync(python, [join(root, "kit.py"), "onboard", holes, "--answers", example("studio.json")], {cwd: root});
    const partly = (...words) => kit("--workspace", holes, ...words);
    partly("add-ads", empty, "--confirm", partly("add-ads", empty).confirmation);
    partly("save-topics", example("topics.json"));
    partly("save-labels", "--with", "assistant");
    partly("save-labels", "--labels", given, "--assistant", "example");
    for (const width of [1366, 390]) {
      const page = await browser.newPage({viewport: {width, height: 860}, offline: true});
      page.setDefaultTimeout(5000);
      const at = pathToFileURL(join(holes, "ads/index.html")).href, main = page.locator("main");
      const read = async to => {
        await page.goto(at + "#" + to);
        await page.locator("h1").waitFor();
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), to);
        return (await main.innerText()).replace(/\s+/g, " ");
      };
      await read("");
      const all = await page.locator("#menu a[data-to]").evaluateAll(links => links.map(a => a.dataset.to).filter(to => to !== "board"));
      for (const to of all) assert.doesNotMatch(await read(to), /\d% of spend|\b0% of|Share of spend \d|null|NaN|undefined/, to);
      assert.match(await read(""), /Spend At least USD [\d,]+ .* Class bookings At least \d+ .* Click rate [\d.]+% At least [\d,]+ clicks/);
      assert.match(await read(""), /29 ad days have no number for spend\. So the spend is at least what you see\./);
      assert.match(await read(""), /Incomplete rate\. Only days with impressions and clicks count\./);
      assert.match(await read(""), /Click rate [\d.]+% \(partial\) Not compared/);
      const mug = await page.evaluate(() => data.ads.find(ad => ad.title === "Mug").ad);
      const door = await page.evaluate(() => data.ads.find(ad => ad.title === "Door").ad);
      assert.match(await read("ad/" + mug), /Spend Not known Class bookings Not known Cost per result – Click rate – Impressions Not known/);
      assert.match(await read("ad/" + door), /Spend At least USD [\d.,]+ Class bookings \d+ /);
      assert.match(await read("g/format"), /Share of the known spend/);
      assert.match(await read("g/format"), /\d+% of the known spend/);
      if (process.env.SHOTS) for (const [name, to] of [["home", ""], ["mug", "ad/" + mug], ["formats", "g/format"], ["variety", "variety"], ["campaigns", "campaigns"], ["time", "time"]]) {
        await read(to);
        await page.screenshot({fullPage: true, path: join(process.env.SHOTS, `holes-${name}-${width}.png`)});
      }
      await page.close();
    }

    // Three offers in one row of shared headlines. The row names what differs.
    const offers = join(home, "offers"), three = join(home, "offers-ads"), sheet = join(three, "ads.csv");
    await cp(example("my-ads"), three, {recursive: true});
    const priced = ["Save $20 on your first class", "Save 20% on your first class", "Save $200 on your first class"];
    const heads = (await readFile(sheet, "utf8")).split("\n").map((line, n) => {
      if (n < 2 || n > 4) return line; // The first two rows are one ad.
      const cells = line.split(",");
      return [...cells.slice(0, 5), priced[n - 2], ...cells.slice(6)].join(",");
    });
    // Two towns: Door ran in one, and Apron with nearly its picture in the other. Mug has a card of First hour.
    const placed = heads.map((line, n) => line.trim() && line.trimEnd().replace(",mug.png,", ",mug.png|hour-2.png,") + "," + (n === 0 ? "Market" : n < 3 ? "hillside" : "harbour"));
    await writeFile(sheet, placed.join("\n"));
    execFileSync(python, [join(root, "kit.py"), "onboard", offers, "--answers", example("studio.json")], {cwd: root});
    const place = join(offers, "brand.json"), studio = JSON.parse(await readFile(place, "utf8"));
    studio.locations.hillside = studio.locations.harbour;
    await writeFile(place, JSON.stringify(studio));
    const load = (...words) => kit("--workspace", offers, "add-ads", three, ...words);
    load("--confirm", load().confirmation);
    const tested = kit("--workspace", offers, "check-ad", join(three, "media/vase.png"), "--headline", "A short vase wants none.", "--text", "Grog is ground, fired clay. It helps a tall wall stand up.", "--permission", "yes", "--market", "harbour", "--button", "See the studio", "--testing", "headline");
    assert.match(tested.answer, /^A test of the headline, next to “Vase”/);
    for (const width of [1366, 390]) {
      const page = await browser.newPage({viewport: {width, height: 860}, offline: true});
      page.setDefaultTimeout(5000);
      await page.goto(pathToFileURL(join(offers, "ads/index.html")).href + "#g/headline_tactic");
      const row = page.getByRole("region", {name: "Same headline"}).locator("tbody tr");
      await row.first().waitFor();
      const said = (await row.first().innerText()).replace(/\s+/g, " ");
      assert.match(said, /^Save \S+ on your first class 3 ads: 2 work well, 1 costs more\. Not the same in each ad: “\S+” instead of “\S+” in “[^”]+”; “\S+” instead of “\S+” in “[^”]+”\./);
      for (const amount of ["$20", "20%", "$200"]) assert.ok(said.includes(`“${amount}”`) || said.startsWith(`Save ${amount} on`), amount);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      if (process.env.SHOTS) await page.screenshot({fullPage: true, path: join(process.env.SHOTS, `offers-${width}.png`)});
      const open = async to => {
        await page.goto(pathToFileURL(join(offers, "ads/index.html")).href + "#" + to);
        await page.locator("h1").waitFor();
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), to);
        if (process.env.SHOTS) await page.screenshot({fullPage: true, path: join(process.env.SHOTS, `places-${to}-${width}.png`)});
        return (await page.locator("main").innerText()).replace(/\s+/g, " ");
      };
      const variety = await open("variety");
      // A missing decoder leaves one clip out of the visual evidence, not out of the portfolio.
      const start = canReadVideo ? '11 in 12 ads' : '10 in 12 ads 1 not checked';
      assert.ok(variety.includes('Different first pictures ' + start + ' 2 ads share nearly the same first picture '));
      assert.match(variety, /2 ads share nearly the same first picture [^.]*of spend They ran in Harbour and Hillside\. The same ad in two places is no repeat, unless the same people see both\./);
      assert.match(variety, /2 ads share a picture in their cards They start with different pictures/);
      await open("new");
      for (const detail of await page.locator("main article details.reason").all()) {
        if (!(await detail.evaluate(el => el.open))) await detail.locator("summary").click();
      }
      const fresh = (await page.locator("main").innerText()).replace(/\s+/g, " ");
      assert.match(fresh, /A test of the headline, next to “Vase”[^]*Picture The same file\. Same Words The headline differs\.[^]*Proof Nobody checked it on both ads\.[^]*As a test You test the headline, and only that differs\.[^]*Next: [^]*next to your 11 uploaded ads in Harbour, and 1 elsewhere/);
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
