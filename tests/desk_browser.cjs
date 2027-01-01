// Drop a new ad on My ads in a real browser, next to a real server process.
const { chromium } = require("playwright");
const axe = require("axe-core");
const assert = require("node:assert/strict");
const { execFileSync, spawn } = require("node:child_process");
const { mkdtemp, readFile, rm } = require("node:fs/promises");
const { readdirSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const { pathToFileURL } = require("node:url");

const root = resolve(__dirname, ".."), python = process.env.PYTHON || "python", shots = process.env.SHOTS;
const SERVE = "import sys; sys.path.insert(0, sys.argv[1]); from src.creative_signal.desk import serve; serve(sys.argv[2], open_page=lambda _: True)";

function start(brand) {
  const server = spawn(python, ["-B", "-c", SERVE, root, brand], {stdio: ["ignore", "pipe", "inherit"]});
  return new Promise((done, failed) => {
    let said = "";
    server.stdout.on("data", part => { said += part; if (said.endsWith("\n}\n")) done({server, url: JSON.parse(said).url}); });
    server.on("exit", code => failed(new Error("The desk ended: " + code)));
  });
}

(async () => {
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL || undefined});
  for (const width of [1280, 390]) {
    const home = await mkdtemp(join(tmpdir(), "desk-"));
    let running;
    try {
      const brand = execFileSync(python, ["-B", join(root, "tests/desk_workspace.py"), home], {encoding: "utf8"}).trim();
      const {server, url} = running = await start(brand);
      const origin = new URL(url).origin, errors = [], cards = [1, 2, 3].map(n => join(home, "new", `card-${n}.png`));
      const drafts = () => readdirSync(join(brand, "ads/new")).filter(name => /^new-\d+\.json$/.test(name));
      const draft = async id => JSON.parse(await readFile(join(brand, "ads/new", id + ".json"), "utf8"));
      const open = async () => {
        const page = await browser.newPage({viewport: {width, height: 900}});
        page.setDefaultTimeout(60000);
        page.on("pageerror", error => errors.push(error.message));
        page.on("request", one => { if (/^https?:/.test(one.url()) && !one.url().startsWith(origin)) errors.push("Left this computer: " + one.url()); });
        await page.goto(url);
        return page;
      };
      const page = await open(), form = page.locator("form.desk");
      const shot = async name => shots && page.screenshot({path: join(shots, `${name}-${width}.png`), fullPage: true});
      const scan = async name => {
        await page.evaluate(axe.source);
        const found = await page.evaluate(async () => (await axe.run(document, {runOnly: {type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}})).violations.map(rule => [rule.id, rule.nodes.map(node => node.target)]));
        assert.deepEqual(found, [], name);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name + " is too wide");
        const small = await page.evaluate(() => [...document.querySelectorAll(".desk button, .desk select, .desk label.tick, .drop label, .ask button, #new-headline, #new-button")]
          .filter(one => one.offsetParent && one.getBoundingClientRect().height < 43.9).map(one => one.textContent));
        assert.deepEqual(small, [], name + " has small targets");
      };
      const drop = files => page.evaluate(async files => {
        const data = new DataTransfer();
        for (const {name, type, text, size, bytes} of files) data.items.add(new File([bytes ? Uint8Array.from(atob(bytes), one => one.charCodeAt(0)) : text ?? new Uint8Array(size)], name, {type}));
        for (const name of ["dragenter", "dragover", "drop"]) document.querySelector(".drop").dispatchEvent(new DragEvent(name, {dataTransfer: data, bubbles: true, cancelable: true}));
      }, files);
      const picture = async n => ({name: `card-${n}.png`, type: "image/png", bytes: (await readFile(cards[n - 1])).toString("base64")});
      const problem = form.getByRole("alert"), names = () => form.locator(".files .name").allInnerTexts();
      const send = () => form.getByRole("button", {name: /^(Check this ad|Save and check again)$/});
      const answered = async id => { await page.waitForURL("**/#new/" + id); await page.locator("#card-" + id).waitFor(); };

      await form.waitFor();
      assert.equal(await page.locator("#menu [data-to=board]").count(), 0);
      assert.doesNotMatch(await page.innerText("main"), /say “Open My ads/);
      await scan("empty form");

      // What can go wrong says so, and the person can go on.
      await send().click();
      assert.match(await problem.innerText(), /Add a picture or a video first/);
      assert.ok(await problem.evaluate(one => one === document.activeElement));
      await drop([{name: "plan.pdf", type: "application/pdf", text: "x"}]);
      assert.match(await problem.innerText(), /“plan.pdf” doesn’t work here/);
      await drop([{name: "huge.png", type: "image/png", size: 31 * 1048576}]);
      assert.match(await problem.innerText(), /“huge.png” is over 30 MB/);
      await drop([]);
      assert.match(await problem.innerText(), /That was no file/);
      assert.equal(await form.locator(".files li").count(), 0);

      // A text file with the name of a picture gets as far as the server, and no further.
      await drop([{name: "words.png", type: "image/png", text: "Just some words."}]);
      await form.getByLabel("Yes. I made it").check();
      await page.fill("#new-headline", "A table for two");
      await send().click();
      await problem.filter({hasText: "isn’t a PNG, JPEG, WebP or MP4"}).waitFor();
      assert.equal(await page.inputValue("#new-headline"), "A table for two");
      assert.deepEqual(drafts(), []);
      await scan("problem"); await shot("problem");
      await form.getByRole("button", {name: "Remove words.png"}).click();

      // Three cards, put in order with the keyboard only.
      await page.locator("#new-files").focus();
      // Chrome can ignore a key right after a change of focus, also on an empty page. A person
      // presses it again.
      let chooser;
      for (let n = 0; n < 5 && !chooser; n++) {
        const opened = page.waitForEvent("filechooser", {timeout: 3000}).catch(() => null);
        await page.keyboard.press("Enter");
        chooser = await opened;
      }
      assert.ok(chooser, "Enter opens the file picker");
      await chooser.setFiles(cards);
      assert.deepEqual((await names()).map(name => name.slice(0, 6)), ["card-1", "card-2", "card-3"]);
      await form.getByRole("button", {name: "Move card 3 earlier"}).focus();
      await page.keyboard.press("Enter");
      assert.equal(await page.evaluate(() => document.activeElement.getAttribute("aria-label")), "Move card 2 earlier");
      assert.match(await form.getByRole("status").first().innerText(), /Card 3 is card 2 now/);
      await page.keyboard.press("Enter");
      assert.deepEqual((await names()).map(name => name.slice(0, 6)), ["card-3", "card-1", "card-2"]);
      await page.evaluate(() => { location.hash = "home"; }); await page.evaluate(() => { location.hash = "new"; });
      assert.equal(await form.locator(".files li").count(), 3);  // A look at another page keeps it.
      await form.getByLabel("This ad has no post text").check();
      assert.ok(await page.isDisabled("#new-text"));
      await page.selectOption("#new-market", "hillside");
      await shot("filled"); await scan("filled form");
      await page.locator("#new-headline").focus(); await page.keyboard.press("Enter");  // Return sends it too.
      await answered("new-001");
      const first = await draft("new-001");
      assert.equal(first.parts.length, 3);
      assert.equal(first.parts[1].sha256, require("node:crypto").createHash("sha256").update(await readFile(cards[0])).digest("hex"));
      assert.deepEqual([first.headline, first.text, first.market, first.permission], ["A table for two", "(no post text)", "hillside", "documented"]);
      const card = page.locator("#card-new-001");
      assert.ok(await card.evaluate(one => one === document.activeElement));
      assert.match(await card.innerText(), /Your assistant’s turn[^]*Go on with new-001[^]*Insufficient evidence/);
      await scan("answer"); await shot("answer");

      // Loading the page again saves nothing again.
      await page.reload(); await card.waitFor();
      assert.deepEqual(drafts(), ["new-001.json"]);

      // Two tabs. The older one can't undo what the newer one saved.
      const other = await open();
      await other.getByRole("button", {name: "Change new-001"}).click();
      await page.getByRole("button", {name: "Change new-001"}).click();
      assert.equal(await page.inputValue("#new-headline"), "A table for two");
      assert.ok(await page.isDisabled("#new-text"));
      await page.fill("#new-headline", "A table for four");
      await shot("change"); await send().click(); await answered("new-001"); await page.waitForLoadState();
      await page.waitForFunction(() => document.querySelector("#card-new-001").innerText.includes("A table for four"));
      await other.fill("#new-headline", "A table for six");
      await other.getByRole("button", {name: "Save and check again"}).click();
      await other.getByRole("alert").filter({hasText: "changed since you opened this page"}).waitFor();
      assert.equal(await other.inputValue("#new-headline"), "A table for six");
      assert.equal((await draft("new-001")).headline, "A table for four");
      await other.evaluate(() => dispatchEvent(new Event("focus")));
      await other.getByText("There is something new on this page. What you typed below goes away").waitFor();
      await other.close();

      // Another picture needs its own answer about the rights.
      await page.getByRole("button", {name: "Change new-001"}).click();
      assert.ok(await form.getByLabel("Yes. I made it").isChecked());
      await drop([await picture(2)]);
      assert.equal(await form.getByLabel("Yes. I made it").isChecked(), false);
      await send().click();
      assert.match(await problem.innerText(), /Answer if you may use it/);
      await form.locator("input[name=rights][value='']").check();
      await send().click();
      await page.waitForFunction(() => document.querySelector("#card-new-001")?.innerText.includes("Say if you may use this picture"));
      const changed = await draft("new-001");
      assert.deepEqual([changed.parts.length, changed.permission], [1, ""]);
      assert.match(await card.innerText(), /Your turn[^]*Hidden until you say you may use it/);

      // The assistant changes something while the page is open.
      execFileSync(python, ["-B", join(root, "kit.py"), "--workspace", brand, "check-ad", "new-001", "--permission", "yes"], {cwd: root, stdio: "ignore"});
      await page.evaluate(() => dispatchEvent(new Event("focus")));
      await page.getByText("There is something new on this page.").waitFor();
      await scan("something new"); await shot("something-new");
      await page.getByRole("button", {name: "Show it"}).click();
      await page.waitForFunction(() => document.querySelector("#card-new-001")?.innerText.includes("Your assistant’s turn"));

      // It stops, and the page says so and keeps what was typed.
      await page.fill("#new-headline", "Keep me");
      running = null;
      const ended = new Promise(done => server.once("exit", done)); server.kill("SIGTERM"); await ended;
      await page.evaluate(() => dispatchEvent(new Event("focus")));
      await page.getByText("My ads doesn’t answer. Ask your assistant to open it again").first().waitFor();
      assert.equal(await page.inputValue("#new-headline"), "Keep me");
      await shot("stopped");

      // The file itself works as before, and says how to get the form.
      await page.goto(pathToFileURL(join(brand, "ads/index.html")).href + "#new");
      await page.getByText("say “Open My ads to drop a new ad” to your assistant").waitFor();
      assert.equal(await page.locator("form, .ask, .changed").count(), 0);
      await scan("file"); await shot("file");
      assert.deepEqual(errors, []);
      await page.close();
    } finally {
      if (running) running.server.kill();
      await rm(home, {recursive: true, force: true});
    }
  }
  await browser.close();
})().catch(error => { console.error(error); process.exit(1); });
