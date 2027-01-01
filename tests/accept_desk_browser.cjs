// People at the drop form: keyboard only, a phone, a screen reader's names, and problems.
// With "pilot" it fills in the pilot form, and every file that one saves has to count.
const { chromium } = require("playwright");
const axe = require("axe-core");
const assert = require("node:assert/strict");
const { execFileSync, spawn } = require("node:child_process");
const { mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const { pathToFileURL } = require("node:url");

const root = resolve(__dirname, ".."), python = process.env.PYTHON || "python";
const MAKE = "import sys, shutil; sys.path[:0] = [sys.argv[1] + '/tests', sys.argv[1]]; import test_accept_desk as t; t.Case.setUpClass(); shutil.copytree(t.Case.start, sys.argv[2] + '/made'); t.Case.doClassCleanups()";
const SERVE = "import sys; sys.path.insert(0, sys.argv[1]); import kit; from src.creative_signal.desk import serve; serve(sys.argv[2], open_page=lambda _: True, explain=kit.reason)";
const RULES = {runOnly: {type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}};
const failures = [];
async function step(name, run) {
  try { await run(); } catch (error) { failures.push(name + "\n" + (error.stack || error)); }
}
async function usable(page, name) {
  await page.evaluate(axe.source);
  const found = await page.evaluate(async rules => (await axe.run(document, rules)).violations.map(rule => [rule.id, rule.nodes.map(node => node.target)]), RULES);
  assert.deepEqual(found, [], name);
  const wide = await page.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
  assert.ok(wide[0] <= wide[1], `${name} is ${wide[0]} wide on ${wide[1]}`);
}

function start(studio) {
  const server = spawn(python, ["-B", "-c", SERVE, root, studio], {stdio: ["ignore", "pipe", "inherit"]});
  return new Promise((done, failed) => {
    let said = "";
    server.stdout.on("data", part => { said += part; if (said.endsWith("\n}\n")) done({server, url: JSON.parse(said).url}); });
    server.on("exit", code => failed(new Error("The server ended: " + code)));
  });
}
const ended = server => new Promise(done => { server.exitCode !== null || server.signalCode ? done() : server.on("exit", done); server.kill("SIGINT"); });

async function desk(browser, home) {
  execFileSync(python, ["-B", "-c", MAKE, root, home]);
  const studio = join(home, "made/studio"), picture = n => join(home, "made/drop", n + ".png");
  const draft = id => JSON.parse(readFileSync(join(studio, "ads/new", id + ".json"), "utf8"));
  const saved = () => { try { return readdirSync(join(studio, "ads/new")).filter(name => /^new-\d+\.json$/.test(name)); } catch { return []; } };
  const check = (...words) => execFileSync(python, ["-B", join(root, "kit.py"), "--workspace", studio, "check-ad", ...words], {encoding: "utf8"});
  const {server, url} = await start(studio), errors = [];
  const open = async options => {
    const page = await (await browser.newContext(options)).newPage();
    page.setDefaultTimeout(20000);
    page.on("pageerror", error => errors.push(error.message));
    page.on("dialog", one => { errors.push("A dialog: " + one.message()); one.dismiss(); });
    page.on("request", one => { if (/^https?:/.test(one.url()) && !one.url().startsWith(new URL(url).origin)) errors.push("It left: " + one.url()); });
    await page.goto(url);
    await page.locator("form.desk").waitFor();
    return page;
  };
  const active = page => page.evaluate(() => {
    const one = document.activeElement, outside = one.id === "new-files" ? document.querySelector(".drop label") : one;
    const look = getComputedStyle(outside);
    return {id: one.id, name: one.name, value: one.value, text: one.textContent.trim().slice(0, 40), aloud: one.getAttribute("aria-label"), seen: look.outlineStyle !== "none" && parseFloat(look.outlineWidth) >= 2, form: Boolean(one.closest("form.desk"))};
  });
  const tabTo = async (page, fits) => {
    for (let n = 0; n < 80; n++) {
      const now = await active(page);
      if (fits(now)) return now;
      if (now.form) assert.ok(now.seen, "The focus can’t be seen on " + JSON.stringify(now));
      await page.keyboard.press("Tab");
    }
    throw new Error("Tab never reaches " + fits);
  };
  const typed = page => page.evaluate(() => ({
    headline: document.getElementById("new-headline").value, text: document.getElementById("new-text").value, button: document.getElementById("new-button").value,
    market: document.getElementById("new-market").value, testing: document.getElementById("new-testing").value,
    rights: document.querySelector("input[name=rights]:checked")?.value, files: [...document.querySelectorAll(".files .name")].map(one => one.textContent.split(" · ")[0])}));
  const problem = page => page.getByRole("alert");
  const fill = async (page, files) => {
    const data = one => typeof one === "string" ? {name: one.split("/").pop(), mimeType: "image/png", buffer: readFileSync(one)} : one;
    await page.setInputFiles("#new-files", files.map(data));
    await page.fill("#new-headline", "Words I typed"); await page.fill("#new-text", "More words\nin two lines"); await page.fill("#new-button", "Book");
    await page.selectOption("#new-market", "northside"); await page.selectOption("#new-testing", "picture");
    await page.locator("input[name=rights][value=yes]").check();
  };

  await step("Keyboard only: two cards, put in order, sent, and changed again", async () => {
    const page = await open({viewport: {width: 1280, height: 900}});
    await tabTo(page, now => now.id === "new-files");
    // Chrome can ignore a key right after a change of focus, also on an empty page. A person
    // presses it again.
    let chooser;
    for (let n = 0; n < 5 && !chooser; n++) {
      const opened = page.waitForEvent("filechooser", {timeout: 3000}).catch(() => null);
      await page.keyboard.press("Enter");
      chooser = await opened;
    }
    assert.ok(chooser, "Enter opens the file picker");
    await chooser.setFiles([picture(1), picture(2)]);
    await page.locator(".files li").nth(1).waitFor();
    await tabTo(page, now => now.aloud === "Move card 2 earlier");
    await page.keyboard.press("Enter");
    assert.deepEqual((await typed(page)).files, ["2.png", "1.png"]);
    assert.ok((await active(page)).aloud?.startsWith("Move card 1"), "The focus went away with the card");
    await tabTo(page, now => now.id === "new-headline"); await page.keyboard.type("Typed by keys");
    await tabTo(page, now => now.id === "new-button"); await page.keyboard.type("Book");
    await tabTo(page, now => now.id === "new-text"); await page.keyboard.type("Words above");
    await tabTo(page, now => now.id === "new-market"); await page.keyboard.press("ArrowDown");
    await tabTo(page, now => now.name === "rights"); await page.keyboard.press("Space");
    assert.equal((await typed(page)).rights, "yes");
    await tabTo(page, now => now.text === "Check this ad"); await page.keyboard.press("Enter");
    await page.waitForURL("**/#new/new-001"); await page.locator("#card-new-001").waitFor();
    assert.equal((await active(page)).id, "card-new-001");  // A screen reader goes on at the answer.
    const made = draft("new-001");
    assert.deepEqual([made.headline, made.text, made.button, made.permission, made.parts.length], ["Typed by keys", "Words above", "Book", "documented", 2]);
    await tabTo(page, now => now.aloud === "Change new-001"); await page.keyboard.press("Enter");
    assert.equal((await active(page)).id, "new-title");
    await tabTo(page, now => now.id === "new-headline"); await page.keyboard.press("ArrowRight"); await page.keyboard.type(" again");
    await page.keyboard.press("Enter");  // Return in a field sends the form.
    await page.waitForFunction(() => JSON.parse(document.getElementById("desk").textContent).drafts["new-001"].headline === "Typed by keys again");
    assert.equal(draft("new-001").parts.length, 2);
    await page.context().close();
  });

  for (const width of [1280, 360]) await step("Names, sizes and room at " + width, async () => {
    const page = await open({viewport: {width, height: 740}, hasTouch: width < 500, isMobile: width < 500});
    await usable(page, "The empty form");
    const form = page.locator("form.desk");
    for (const [role, name] of [["textbox", "Headline"], ["textbox", /^Post text/], ["textbox", /^Button/], ["combobox", "Where will it run?"], ["combobox", /^What do you change/], ["checkbox", "This ad has no headline"], ["checkbox", "This ad has no post text"], ["group", "May you use what this ad shows?"], ["radio", /^Yes/], ["radio", /^No\./], ["radio", /^I don’t know/], ["button", "Check this ad"]])
      assert.equal(await form.getByRole(role, {name}).count(), 1, `${role} ${name}`);
    assert.equal(await form.getByLabel("Choose files").count(), 1);
    const long = {name: "a-very-long-name-".repeat(12) + ".png", mimeType: "image/png", buffer: readFileSync(picture(3))};
    await fill(page, [picture(1), picture(2), long]);
    for (const n of [1, 2, 3]) assert.equal(await form.getByRole("button", {name: new RegExp(`^Remove card ${n}$`)}).count(), 1);
    await usable(page, "Three cards");
    const small = await form.locator("button, select, textarea, label.tick, .drop label").evaluateAll(all => all.filter(one => one.offsetParent).map(one => [one.textContent.slice(0, 20), one.getBoundingClientRect()]).filter(([, box]) => box.height < 43.5 || box.width < 43.5).map(([name]) => name));
    assert.deepEqual(small, []);
    await page.setInputFiles("#new-files", {name: "plan.pdf", mimeType: "application/pdf", buffer: Buffer.from("x")});
    assert.match(await problem(page).innerText(), /plan\.pdf.*doesn’t work here/);
    await usable(page, "A problem");
    await page.context().close();
  });

  await step("What was typed stays after each kind of problem", async () => {
    const page = await open({viewport: {width: 1280, height: 900}}), before = saved().length;
    const wait = async words => { await page.waitForFunction(words => new RegExp(words).test(document.querySelector(".desk [role=alert]").textContent), words); };
    const fake = {name: "photo.png", mimeType: "image/png", buffer: Buffer.from("<html>no picture</html>")};
    await fill(page, [picture(1), fake]);
    const was = await typed(page);
    assert.deepEqual(was, {headline: "Words I typed", text: "More words\nin two lines", button: "Book", market: "northside", testing: "picture", rights: "yes", files: ["1.png", "photo.png"]});
    const send = page.getByRole("button", {name: "Check this ad"});
    await send.click(); await wait("File 2 isn’t a PNG");
    assert.deepEqual(await typed(page), was);
    assert.ok(await problem(page).evaluate(one => one === document.activeElement), "The problem has no focus");
    assert.ok(await send.isEnabled());
    assert.equal(saved().length, before);
    await page.getByRole("button", {name: "Remove card 2"}).click();
    // A page that fell behind: someone changed the ad in the chat.
    await send.click(); await page.waitForURL("**/#new/*");
    const id = page.url().split("/").pop();
    await page.getByRole("button", {name: "Change " + id}).click();
    await page.fill("#new-headline", "My newer words");
    check(id, "--text", "From the chat");
    await page.getByRole("button", {name: "Save and check again"}).click(); await wait("changed since you opened");
    assert.equal((await typed(page)).headline, "My newer words");
    assert.equal(draft(id).text, "From the chat");
    await page.context().close();
  });

  await step("Signs in a name and in the words stay words", async () => {
    const page = await open({viewport: {width: 1280, height: 900}}), bad = "<img src=x onerror=alert(1)>";
    await page.setInputFiles("#new-files", {name: bad + ".png", mimeType: "image/png", buffer: readFileSync(picture(4))});
    assert.deepEqual((await typed(page)).files, [bad + ".png"]);
    await page.fill("#new-headline", bad + "</script><script>alert(2)</script>"); await page.fill("#new-text", bad); await page.locator("input[name=rights][value=yes]").check();
    await page.getByRole("button", {name: "Check this ad"}).click(); await page.waitForURL("**/#new/*");
    const card = page.locator("#card-" + page.url().split("/").pop());
    await card.waitFor();
    assert.ok((await card.innerText()).includes("<img src=x"));
    assert.equal(await page.locator("img[src=x]").count(), 0);
    await page.context().close();
  });

  await step("The server is gone, and the words are still there", async () => {
    const page = await open({viewport: {width: 360, height: 740}, hasTouch: true, isMobile: true});
    await fill(page, [picture(1)]);
    const was = await typed(page), before = saved().length;
    await ended(server);
    await page.getByRole("button", {name: "Check this ad"}).tap();
    await page.waitForFunction(() => /doesn’t answer/.test(document.querySelector(".desk [role=alert]").textContent));
    assert.deepEqual(await typed(page), was);
    assert.equal(saved().length, before);
    await usable(page, "No answer");
    await page.context().close();
  });
  await ended(server);
  await step("Nothing else went wrong in the page", async () => assert.deepEqual(errors, []));
}

async function pilot(browser, home) {
  const html = join(home, "form.html");
  writeFileSync(html, execFileSync(python, ["-B", "-c", "import sys; from tools.pilot import form; sys.stdout.buffer.write(form().encode())"], {cwd: root}));
  const open = async width => {
    const page = await (await browser.newContext({viewport: {width, height: 740}, acceptDownloads: true, offline: true})).newPage();
    page.setDefaultTimeout(8000);
    await page.goto(pathToFileURL(html).href);
    return page;
  };
  const answer = async page => {
    for (const part of await page.locator("#questions section").all()) {
      await part.getByRole("button", {name: /^Show/}).click(); await part.getByRole("radio").first().check(); await part.getByRole("button", {name: /my answer/}).click();
    }
    await page.locator("input[name=private][value=no]").check();
  };
  const save = async page => {
    const waits = page.waitForEvent("download", {timeout: 1500}).catch(() => null);
    await page.click("#save");
    const file = await waits;
    if (!file) return null;
    const path = join(home, Math.random() + ".json"); await file.saveAs(path);
    return path;
  };
  const counted = path => { try { return JSON.parse(execFileSync(python, ["-B", "tools/pilot.py", "count", path], {cwd: root, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"]})); } catch (error) { return String(error.stderr); } };

  for (const [person, minutes] of [["3", "7"], ["3", "7.5"], ["2.5", "7"], ["150", "7"], ["-1", "7"], ["3", "0"], ["3", "900"], ["3", "-5"]])
    await step(`Person ${person}, ${minutes} minutes: the page says no, or the file counts`, async () => {
      const page = await open(1280);
      await page.fill("#person", person); await page.getByLabel("The first time").check(); await page.fill("#minutes", minutes); await page.locator("input[name=help][value=no]").check();
      await answer(page);
      const path = await save(page);
      if (person === "3" && minutes === "7") assert.ok(path, "A good form can’t be saved");
      if (path) assert.equal(counted(path).people, 1, counted(path));
      await page.context().close();
    });

  await step("Gaps, a clock that goes back, and the keyboard on a phone’s width", async () => {
    const page = await open(360);
    await usable(page, "The form");
    assert.equal(await save(page), null);
    await page.fill("#person", "4"); await page.getByLabel("About seven days later").check(); await page.locator("input[name=used][value=yes]").check();
    assert.ok(await page.locator("#minutes").isHidden());
    const parts = await page.locator("#questions section").all();
    await parts[0].getByRole("button", {name: /^Show/}).focus(); await page.keyboard.press("Enter");
    await parts[0].getByRole("button", {name: /my answer/}).click();
    assert.match(await parts[0].getByRole("status").innerText(), /Choose an answer first/);
    await page.evaluate(() => { const Real = Date, back = 7 * 864e5; window.Date = class extends Real { constructor(...some) { some.length ? super(...some) : super(Real.now() - back); } static now() { return Real.now() - back; } }; });
    await page.keyboard.press("Shift+Tab"); await page.keyboard.press("Space"); await parts[0].getByRole("button", {name: /my answer/}).click();
    await page.locator("input[name=private][value=no]").check();
    assert.equal(await save(page), null);
    assert.match(await page.innerText("#said"), /Still open: the questions/);
    for (const part of parts.slice(1)) { await part.getByRole("button", {name: /^Show/}).click(); await part.getByRole("radio").last().check(); await part.getByRole("button", {name: /my answer/}).click(); }
    const given = JSON.parse(readFileSync(await save(page), "utf8"));
    for (const task of Object.values(given.tasks)) assert.ok(Number.isInteger(task.seconds) && task.seconds >= 0);
    assert.deepEqual(Object.keys(given).sort(), ["day", "made_up", "person", "private_seen", "round", "schema", "setup_help", "setup_minutes", "tasks", "used_between"]);
    assert.deepEqual([given.setup_minutes, given.setup_help, given.used_between, given.made_up], [null, null, true, false]);
    await page.context().close();
  });
}

(async () => {
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL || undefined}), home = mkdtempSync(join(tmpdir(), "accept-"));
  try { await (process.argv[2] === "pilot" ? pilot : desk)(browser, home); }
  catch (error) { failures.push(String(error.stack || error)); }
  finally { await browser.close(); rmSync(home, {recursive: true, force: true}); }
  if (failures.length) { console.error(failures.join("\n\n")); process.exit(1); }
})();
