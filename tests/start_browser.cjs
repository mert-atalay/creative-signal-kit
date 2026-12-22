// Exercise the real offline wizard and exported answers with synthetic text.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { readFile } = require("node:fs/promises");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");

async function run(browser, width) {
  const page = await browser.newPage({viewport: {width, height: 860}, offline: true});
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => {
    if (/^https?:/.test(request.url())) errors.push("Unexpected network request");
  });
  page.setDefaultTimeout(5000);
  await page.goto(pathToFileURL(resolve(__dirname, "../examples/start.html")).href);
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
  try {
    for (const width of [1280, 390]) await run(browser, width);
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
