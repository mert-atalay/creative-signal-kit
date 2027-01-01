// Exercise the real offline wizard and exported answers with synthetic text.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { mkdtemp, readFile, rm } = require("node:fs/promises");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const { pathToFileURL } = require("node:url");

async function open(browser, width) {
  const page = await browser.newPage({viewport: {width, height: 860}, offline: true});
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => {
    if (/^https?:/.test(request.url())) errors.push("Unexpected network request");
  });
  page.setDefaultTimeout(5000);
  const root = process.env.DEMO_ROOT || resolve(__dirname, "../examples");
  await page.goto(pathToFileURL(resolve(root, "start.html")).href);
  return {page, errors};
}

// A real brand from blank: the first question, short lists and no colours yet.
async function blank(browser, width, folder) {
  const {page, errors} = await open(browser, width);
  const said = () => page.innerText("#alert"), step = () => page.innerText("#counter");
  const next = () => page.click("#next");
  const level = () => page.locator("#review_level input[type=radio]:checked").inputValue();
  assert.equal(await level(), "easy");
  const addOn = page.getByRole("checkbox", {name:"Use Hermes for a test suggestion"});
  const setup = page.locator("#review_level");
  assert.equal(await setup.getByRole("radio").count(), 2);
  assert.doesNotMatch(await setup.innerText(), /Hermes|Agentic/);
  await page.getByRole("radio", {name:"Advanced", exact:true}).check();
  // Advanced starts with Hermes. One key turns it off for the whole setup.
  assert.match(await page.innerText("#reviewHelp"), /Vertex AI.*Hermes/);
  await setup.locator("summary").click();
  assert.equal(await addOn.isChecked(), true);
  await addOn.focus();
  await page.keyboard.press("Space");
  assert.match(await page.innerText("#reviewHelp"), /Vertex AI/);
  assert.doesNotMatch(await page.innerText("#reviewHelp"), /Hermes/);
  assert.match(await page.innerText("#hermesHelp"), /extra cost/);
  await page.getByRole("radio", {name:"Advanced", exact:true}).focus();
  await page.keyboard.press("ArrowLeft");
  assert.equal(await level(), "easy");
  assert.doesNotMatch(await setup.innerText(), /Hermes|Agentic/);
  await page.keyboard.press("ArrowRight");
  assert.equal(await level(), "advanced");
  await setup.locator("summary").click();
  assert.equal(await addOn.isChecked(), true);
  assert.match(await page.innerText("#reviewHelp"), /Hermes/);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await next();
  assert.equal(await said(), "Choose what you want to do first.");
  await page.getByLabel("Compare ads you already ran").check();
  await page.fill("#brand_name", "Ember Coffee");
  await page.fill("#location_id", "West");
  await page.fill("#host", "roast.example");
  await next();

  // One question is allowed, but only after the person has read what that means.
  await page.fill("#needs", "Which coffee should I choose?");
  await page.fill("#audiences", "Home brewers\nGift buyers");
  await page.fill("#themes", "Roast dates");
  await next();
  assert.match(await step(), /Step 2/i);
  assert.match(await said(), /^Only one question and one theme so far\. .*new workspace\. Add more, or press Continue to keep them\.$/);
  await page.fill("#themes", "Roast dates\nBrewing");
  assert.equal(await said(), "");
  await next();
  assert.match(await said(), /^Only one question so far\. .*Add another, or press Continue to keep it\.$/);
  await next();
  assert.match(await step(), /Step 3/i);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));

  await page.fill("#voice", "Be specific.");
  await page.fill("#allowed_ctas", "See the box");
  await page.fill("#mark", "Roastery");
  await page.fill("#palette", "red");
  await next();
  assert.match(await said(), /six-digit colours/);
  await page.fill("#palette", "");
  await next();
  await page.selectOption("#objective", "consideration");
  await page.fill("#hypothesis", "People can name the roast.");
  await page.locator("summary").filter({hasText: "Reporting and integrations"}).click();
  assert.equal(await page.locator("#first_split").innerText(), "Ad version");
  await next();
  const text = await page.innerText("form");
  assert.match(text, /Agentic/);
  for (const words of ["Compare ads you already ran", "Ad version", "Only one question",
    "The first button opens the form for your two ads"]) assert.ok(text.includes(words), words);
  assert.ok(!text.includes("one-page brief"));
  await page.locator("nav button").first().click();
  await page.getByLabel("Make a new ad").check();
  for (let i = 0; i < 4; i++) await next();
  assert.match(await page.innerText("form"), /The first button opens a one-page brief/);

  // Without Hermes the file says so. The kit must not add the step later.
  await page.locator("nav button").first().click();
  await addOn.uncheck();
  for (let i = 0; i < 4; i++) await next();
  const plain = JSON.parse(await page.locator("#preview").textContent());
  assert.equal(plain.review_level, "advanced");
  assert.equal(plain.adviser, "none");
  await page.locator("nav button").first().click();
  await addOn.check();
  for (let i = 0; i < 4; i++) await next();

  // The kit takes this file as it is and starts where the person wanted to.
  const answers = join(folder, `answers-${width}.json`), home = join(folder, `brand-${width}`);
  const download = page.waitForEvent("download");
  await next();
  await (await download).saveAs(answers);
  const saved = JSON.parse(await readFile(answers, "utf8"));
  assert.equal(saved.start_with, "new_ad");
  assert.equal(saved.review_level, "agentic");
  assert.equal(saved.adviser, undefined);
  assert.deepEqual(saved.integrations, []);
  assert.deepEqual(saved.palette, []);
  execFileSync(process.env.PYTHON || "python", ["kit.py", "onboard", home, "--answers", answers], {cwd: resolve(__dirname, "..")});
  await page.goto(pathToFileURL(join(home, "index.html")).href);
  await page.locator("summary").filter({hasText:"Agentic"}).click();
  assert.match(await page.innerText("main"), /docs\/always-on\.md/);
  assert.match(await page.innerText("main"), /Only one customer question/);
  await page.locator("section.key a").first().click();
  assert.match(await page.innerText("h1"), /Which coffee should I choose/);
  assert.match(await page.innerText("main"), /No colours yet/);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  assert.deepEqual(errors, []);
  await page.close();
}

async function run(browser, width) {
  const {page, errors} = await open(browser, width);
  const next = async () => {
    await page.click("#next");
    assert.equal(await page.innerText("#alert"), "");
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  };
  await page.click("#switch");
  await next();
  const audiences = ["初めての方", "常連のお客様"];
  const themes = ["داخل الاستوديو", "تجربة المواد"];
  await page.fill("#audiences", audiences.join("\n"));
  await page.fill("#themes", themes.join("\n"));
  await next();
  await next();
  await page.selectOption("#tag_mode","strategy");
  await page.locator("summary").filter({hasText:"Reporting and integrations"}).click();
  await page.locator("#report_by input[value=mechanism]").check();
  await page.locator("#integrations input[value=watch]").check();
  await page.selectOption("#first_split","mechanism");
  const [audience] = await page.selectOption("#audience", {label: audiences[1]});
  const [theme] = await page.selectOption("#theme", {label: themes[0]});
  for (const id of [audience, theme]) assert.match(id, /^[a-z][a-z0-9_-]{0,70}$/);

  // Changing row order must not change which situation the brief addresses.
  await page.click("#back");
  await page.click("#back");
  await page.fill("#audiences", [audiences[1], audiences[0]].join("\n"));
  await page.fill("#themes", [themes[1], themes[0]].join("\n"));
  await next();
  await next();
  assert.equal(await page.inputValue("#audience"), audience);
  assert.equal(await page.inputValue("#theme"), theme);
  await next();
  const download = page.waitForEvent("download");
  await page.click("#next");
  const answers = JSON.parse(await readFile(await (await download).path(), "utf8"));
  assert.equal(answers.start_with,"new_ad");
  assert.equal(answers.review_level,"easy");
  assert.equal(answers.adviser,undefined);
  assert.equal(answers.tag_mode,"strategy");
  assert.ok(answers.integrations.includes("watch"));
  assert.equal(answers.report_by[0],"mechanism");
  assert.equal(answers.audience_labels[answers.audience], audiences[1]);
  assert.equal(answers.theme_labels[answers.theme], themes[0]);
  assert.deepEqual(answers.audiences.map(id => answers.audience_labels[id]), [...audiences].reverse());
  assert.deepEqual(answers.themes.map(id => answers.theme_labels[id]), [...themes].reverse());
  assert.deepEqual(errors, []);
  await page.close();
}

(async () => {
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL});
  const folder = await mkdtemp(join(tmpdir(), "kit-start-"));
  try {
    for (const width of [1280, 390]) {
      await run(browser, width);
      await blank(browser, width, folder);
    }
  } finally {
    await browser.close();
    await rm(folder, {recursive: true, force: true});
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
