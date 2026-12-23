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

// The page people get by default. Two ads can be compared, and nothing offers an edit.
async function withoutEditor(page, file) {
  await page.goto('about:blank');
  await page.goto(file);
  for (const id of ['edit-selection', 'load-design', 'design-file', 'drafts-banner', 'tray-edit', 'quick-edit', 'studio'])
    assert.equal(await page.locator('#' + id).count(), 0, id);
  await page.click('[data-mode="patterns"]');
  await page.selectOption('#group', 'headline_tactic');
  assert.ok(await page.isDisabled('#select-visible'));
  await page.getByRole('button', {name: 'Question (2)'}).click();
  await page.locator('.pick').first().click();
  assert.equal(await page.textContent('#compare'), 'Compare (1/2)');
  assert.ok(await page.isDisabled('#compare'));
  await page.click('#select-visible');
  assert.equal(await page.locator('.card.selected').count(), 2);
  await page.click('#compare');
  assert.equal(await page.locator('#detail [data-revision]').count(), 2);
  assert.equal(await page.locator('#dialog .action-group button').count(), 1);
  await page.click('#close');
  await page.click('#select-visible');
  assert.equal(await page.locator('.card.selected').count(), 0);
  // The selection bar that follows a long page.
  await page.click('[data-mode="creatives"]');
  await page.locator('.pick').nth(4).click();
  await page.locator('.pick').nth(5).click();
  await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
  await page.waitForSelector('#tray:not([hidden])');
  assert.deepEqual(await page.locator('#tray button').allTextContents(), ['Compare', 'Clear']);
  await page.click('#tray-compare');
  assert.equal(await page.locator('#detail [data-revision]').count(), 2);
  await page.click('#close');
  await page.click('#tray-reset');
  assert.ok(await page.locator('#tray').isHidden());
}

async function repeatEdits(page, folder) {
  const original = join(input, 'batch.json');
  let batch = original;
  for (const version of [2, 3]) {
    const board = join(folder, 'board-' + version + '.html');
    kit('board', batch, join(input, 'delivery.csv'), '--with-editor', '--output', board);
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
  assert.equal(await page.textContent('#compare'), 'Pick 2 to compare');

  const drafts = join(folder, 'localised-drafts.html');
  kit('--brand', brand, 'board', '--with-editor', '--output', drafts);
  for (const [name, route] of [[board, '#compare-example'], [drafts, '#compare-example'], [board, '#edit-example'], [drafts, '#edit-example']]) {
    await page.goto('about:blank');
    await page.goto(pathToFileURL(name).href + route);
    if (route === '#compare-example') {
      assert.deepEqual(await page.locator('#detail [data-revision]').evaluateAll(
        list => list.map(node => node.dataset.revision)), ['field', 'detail']);
    } else if (name === board) {
      assert.equal(await page.locator('dialog[open]').count(), 0);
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
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) });
    page.on('request', r => { if (/^https?:/.test(r.url())) errors.push('Unexpected network request') });
    page.setDefaultTimeout(7000);
    const board = join(folder, 'board.html'), drafts = join(folder, 'drafts.html');
    kit('board', '--output', board);
    kit('board', '--with-editor', '--output', drafts);
    for (const width of [1440, 390]) {
      await page.setViewportSize({width, height: 900});
      await withoutEditor(page, pathToFileURL(board).href);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0);
      await page.goto(pathToFileURL(drafts).href);
      await patternSelection(page, folder);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0);
    }
    await repeatEdits(page, folder);
    await labelsAndTour(page, folder);
    const report = join(folder, 'review.html');
    kit('report', '--output', report);
    await page.goto(pathToFileURL(report).href);
    assert.equal(await page.locator('.entry').count(), 3);
    assert.equal(await page.locator('#queue input, .tools').count(), 0);
    await page.locator('.entry').first().click();
    assert.equal(await page.locator('#inspect .bar button').count(), 1);
    assert.deepEqual(errors, []);
    console.log('Passed offline board selection, comparison, draft round trips and review.');
  } finally {
    await browser.close();
    fs.rmSync(folder, {recursive: true, force: true});
  }
}

run().catch(error => { console.error(error); process.exitCode = 1 });
