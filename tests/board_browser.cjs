// Offline regression tests. Use the project Python environment and Playwright Chromium.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const {tmpdir} = require('node:os');
const {join, resolve} = require('node:path');
const {pathToFileURL} = require('node:url');

const root = resolve(__dirname, '..');
const kit = (...args) => execFileSync(process.env.PYTHON || 'python', ['kit.py', ...args], {cwd: root});
const input = join(root, 'examples', 'board');
const read = path => JSON.parse(fs.readFileSync(path, 'utf8'));

async function download(page, path) {
  const next = page.waitForEvent('download');
  await page.click('#export-design');
  await (await next).saveAs(path);
  await page.click('#exit-edit');
  return read(path).drafts;
}

async function patternSelection(page, folder) {
  await page.click('[data-mode="patterns"]');
  await page.selectOption('#group', 'headline_tactic');
  assert.ok(await page.isDisabled('#select-visible'));
  const question = page.getByRole('button', {name: 'Question (2)'});
  await question.click();
  assert.equal(await page.locator('.card').count(), 2);
  await page.locator('.pick').first().click();
  assert.equal(await page.locator('.card').count(), 2);
  assert.equal(await page.textContent('#edit-selection'), 'Edit drafts (1)');
  await page.selectOption('#sort', 'spend');
  assert.equal(await question.getAttribute('aria-pressed'), 'true');
  await page.click('#select-visible');
  assert.equal(await page.locator('.card.selected').count(), 2);
  await page.click('#edit-selection');
  assert.equal(await page.locator('#current-draft option').count(), 2);
  const file = join(folder, 'questions.json');
  const drafts = await download(page, file);
  assert.deepEqual(drafts.map(d => d.source).sort(), ['pack', 'pull']);
  await page.setInputFiles('#design-file', file);
  await page.locator('#studio').waitFor();
  await page.click('#save-edit');

  // Narrowing the scope must drop hidden selections, including pending batches.
  await page.selectOption('#location', 'northport');
  assert.equal(await page.locator('.card.selected').count(), 1);
  await page.getByRole('button', {name: 'Feature (1)'}).click();
  assert.ok(await page.isDisabled('#edit-selection'));
  await page.click('#select-visible');
  await page.click('#edit-selection');
  const second = await download(page, join(folder, 'features.json'));
  assert.deepEqual(second.map(d => d.source), ['field']);
  await page.selectOption('#group', 'angle');
  assert.ok(await page.isDisabled('#select-visible'));
  assert.ok(await page.isDisabled('#edit-selection'));
}

async function repeatEdits(page, folder) {
  const original = join(input, 'batch.json');
  let batch = original;
  for (const version of [2, 3]) {
    const board = join(folder, 'board-' + version + '.html');
    kit('board', batch, join(input, 'delivery.csv'), '--output', board);
    await page.goto(pathToFileURL(board).href);
    assert.equal(await page.locator('.card').count(), 6);
    await page.getByRole('button', {name: 'What if the pull breaks?', exact: true}).click();
    await page.click('#quick-edit');
    const file = join(folder, 'design-' + version + '.json');
    const [design] = await download(page, file);
    assert.equal(design.revision, 'pull-v' + version);
    assert.equal(design.images.length, 2);
    // Stand in for two exported frames using the fictional campaign artwork.
    for (const part of [1, 2]) {
      fs.copyFileSync(join(input, 'art', 'frame-' + part + '.webp'),
        join(folder, design.revision + '-' + part + '.webp'));
    }
    const next = join(folder, 'revised-' + version + '.json');
    kit('apply-design', batch, file, '--renders', folder, '--output', next);
    const units = read(next).units;
    assert.deepEqual(units.slice(0, -1), read(batch).units);
    const draft = units.at(-1);
    assert.equal(draft.revision_id, design.revision);
    assert.equal(draft.parent_revision_id, 'pull');
    assert.equal(draft.status, 'draft');
    assert.equal(draft.last_delivery, null);
    assert.equal(draft.vision, null);
    assert.equal(draft.checks.rights, 'unknown');
    assert.equal(draft.checks.claim_review, 'needs_review');
    batch = next;
  }
}

async function labelsAndTour(page, folder) {
  const brand = join(folder, 'brand.json');
  const board = join(folder, 'localised-board.html');
  const settings = read(join(root, 'config', 'brand.example.json'));
  settings.theme_labels = {daily_carry: '通勤バッグ'};
  fs.writeFileSync(brand, JSON.stringify(settings));
  kit('--brand', brand, 'board', '--output', board);
  const file = pathToFileURL(board).href;
  await page.goto(file);
  await page.getByRole('button', {name: 'What if the pull breaks?', exact: true}).click();
  await page.getByText('Creative signals', {exact: true}).click();
  assert.ok(await page.getByText('Made-up labels for this example', {exact: true}).isVisible());
  await page.goto(file);
  await page.click('[data-mode="patterns"]');
  await page.selectOption('#group', 'messaging_theme');
  await page.getByRole('button', {name: '通勤バッグ (3)'}).click();
  assert.equal(await page.locator('.card').count(), 3);
  await page.click('#select-visible');
  assert.ok(await page.isDisabled('#compare'));
  assert.equal(await page.textContent('#edit-selection'), 'Edit drafts (3)');

  for (const route of ['#compare-example', '#edit-example']) {
    await page.goto('about:blank');
    await page.goto(file + route);
    if (route === '#compare-example') {
      assert.deepEqual(await page.locator('#detail [data-revision]').evaluateAll(
        list => list.map(node => node.dataset.revision)), ['field', 'detail']);
    } else {
      assert.ok(await page.isVisible('#studio'));
      assert.match(await page.textContent('#dimensions'), /detail-v2$/);
    }
  }
}

async function run() {
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL || undefined});
  const folder = fs.mkdtempSync(join(tmpdir(), 'creative-board-'));
  try {
    const errors = [];
    const page = await browser.newPage({acceptDownloads: true, offline: true});
    page.on('pageerror', err => errors.push(err.message));
    page.on('request', r => { if (/^https?:/.test(r.url())) errors.push('Unexpected network request') });
    page.setDefaultTimeout(7000);
    const board = join(folder, 'board.html');
    kit('board', '--output', board);
    for (const width of [1440, 390]) {
      await page.setViewportSize({width, height: 900});
      await page.goto(pathToFileURL(board).href);
      await patternSelection(page, folder);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0);
    }
    await repeatEdits(page, folder);
    await labelsAndTour(page, folder);
    const report = join(folder, 'review.html');
    kit('report', '--output', report);
    await page.goto(pathToFileURL(report).href);
    await page.click('#select-visible');
    await page.click('#edit-selection');
    assert.equal(await page.locator('#current-draft option').count(), 3);
    assert.deepEqual(errors, []);
    console.log('Passed offline board selection, draft round trips and review editing.');
  } finally {
    await browser.close();
    fs.rmSync(folder, {recursive: true, force: true});
  }
}

run().catch(error => { console.error(error); process.exitCode = 1 });
