// Run a fresh build, compare the displayed values with the source CSV, and
// exercise missing/zero outcomes using separate local synthetic exports.
const { chromium } = require('playwright');
const { readFileSync, writeFileSync, mkdtempSync, rmSync } = require('node:fs');
const { execFileSync } = require('node:child_process');
const { join, resolve } = require('node:path');
const { pathToFileURL } = require('node:url');
const { tmpdir } = require('node:os');
const assert = require('node:assert/strict');
const root = resolve(__dirname, '..'),
  temp = mkdtempSync(join(tmpdir(), 'signal-plots-'));
const url = (file) => pathToFileURL(file).href;
const sample = join(root, 'examples', 'board');
const [header, ...records] = readFileSync(join(sample, 'delivery.csv'), 'utf8').trim().split(/\r?\n/);
const fields = header.split(',');
const rows = records.map((line) => Object.fromEntries(line.split(',').map((v, i) => [fields[i], v])));
const build = (file, ...args) => {
  const out = join(temp, file + '.html');
  execFileSync(process.env.PYTHON || 'python', ['kit.py', 'board', ...args, '--output', out], {
    cwd: root,
  });
  return out;
};
const gap = [
  ['2026-04-20', '1', '1'],
  ['2026-04-21', '1', '1'],
  ['2026-04-22', '0', '0'],
  ['2026-04-23', '1', '1'],
  ['2026-04-24', '1', '1'],
  ['2026-04-26', '', ''],
];
function variations() {
  const batch = JSON.parse(readFileSync(join(sample, 'batch.json')));
  batch.units[0].copy.headline = '長い広告 · ' + 'descriptive headline '.repeat(9).trim();
  const csv = join(temp, 'fixture.csv'),
    data = join(temp, 'fixture.json');
  writeFileSync(data, JSON.stringify(batch));
  const list = gap.map(([day, inquiries, qualified_inquiries]) => {
    const record = {
      ...rows.find((row) => row.revision_id === 'field'),
      day,
      inquiries,
      qualified_inquiries,
      spend: '700000.20',
    };
    return fields.map((k) => record[k]).join(',');
  });
  const isolated = {
    ...rows.find((row) => row.revision_id === 'detail'),
    day: '2026-04-26',
    currency: 'CAD',
    spend: '0',
  };
  list.push(fields.map((k) => isolated[k]).join(','));
  writeFileSync(csv, [header, ...list].join('\n') + '\n');
  return build('irregular', data, csv);
}
// One ad without a qualified inquiry, and each ad in a different week.
function separateWeeks() {
  const csv = join(temp, 'weeks.csv');
  const list = rows
    .filter(
      (r) =>
        (r.revision_id === 'field' && r.day >= '2026-04-13' && r.day <= '2026-04-19') ||
        (r.revision_id === 'detail' && r.day >= '2026-04-20'),
    )
    .map((r) => ({ ...r, qualified_inquiries: r.revision_id === 'field' ? '0' : r.qualified_inquiries }));
  writeFileSync(csv, [header, ...list.map((r) => fields.map((k) => r[k]).join(','))].join('\n') + '\n');
  return build('weeks', join(sample, 'batch.json'), csv);
}
const visibleFit = async (p, width) => {
  const bad = await p.evaluate(() => {
    const overflowing = [
      ...document.querySelectorAll(
        'html,.overview,.plot-panel,.stat-row,.kpi,.plot-touch,.matrix,.mini,#dialog[open],#dialog[open] .summary-card',
      ),
    ]
      .filter((n) => n.scrollWidth > n.clientWidth + 2)
      .map((n) => [n.id || n.className, n.scrollWidth - n.clientWidth]);
    for (const svg of document.querySelectorAll('.trend-svg')) {
      if (!svg.clientWidth) continue;
      const box = svg.getBoundingClientRect();
      const dates = [...svg.querySelectorAll(':scope > text')].filter(
        (t) => t.getBoundingClientRect().top >= box.bottom - 20,
      );
      for (const [i, t] of dates.entries()) {
        if (i && dates[i - 1].getBoundingClientRect().right > t.getBoundingClientRect().left)
          overflowing.push('date ticks overlap');
      }
      for (const n of svg.querySelectorAll('path')) {
        if (/NaN|undefined|Infinity/.test(n.getAttribute('d'))) overflowing.push('invalid SVG');
      }
    }
    return overflowing;
  });
  assert.deepEqual(bad, [], width + 'px · ' + JSON.stringify(bad));
};
(async () => {
  const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || undefined });
  try {
    const main = process.env.DEMO_ROOT ? resolve(process.env.DEMO_ROOT, 'board.html') : build('real');
    const special = variations(),
      errors = [];
    const p = await browser.newPage({
      offline: true,
      hasTouch: true,
      viewport: { width: 1440, height: 911 },
    });
    p.setDefaultTimeout(6200);
    p.on('pageerror', (e) => errors.push(e.message));
    p.on('console', (m) => {
      if (m.type() === 'error') errors.push(m.text().slice(0, 200));
    });
    p.on('request', (r) => {
      if (/^https?:/.test(r.url())) errors.push('external request');
    });
    await p.goto(url(main) + '#compare-example');
    const waitPlot = async (root) =>
      p
        .locator(root + ' .trend-svg .tracker')
        .first()
        .waitFor({ state: 'attached' });
    await waitPlot('#detail');
    const svg = p.locator('#detail .trend-svg');
    assert.equal(await svg.count(), 1);
    assert.equal(await svg.locator('.series').count(), 2);
    assert.equal(await svg.locator('.series.first circle').count(), 14);
    assert.equal(await svg.locator('.series.second rect').count(), 14);
    const values = p.locator('#detail .reading .value');
    assert.deepEqual(await values.allTextContents(), ['USD 11.91', 'USD 8.53']);
    assert.match(await p.locator('.finding').innerText(), /USD 3.38.*28.4%/);
    // The same luck check as the front page, for whichever metric is on screen.
    const luck = async (m) => {
      await p.selectOption('#detail-metric', m);
      return p.locator('.finding').innerText();
    };
    const same = /With two identical ads, a result this unusual happens/;
    assert.match(await luck('quality'), /Clear gap\. .* happens less than 1 time in 100\./);
    assert.match(await luck('ctr'), /Too close to call\. .* happens about \d+ times in 100\./);
    assert.match(await luck('cpl'), /Too close to call\./);
    assert.doesNotMatch(await luck('spend'), same);
    assert.match(await luck('cpq'), /Too close to call\. .* happens about 8 times in 100\./);
    // The sample export has no campaign column, so the reader has to check that part.
    assert.match(await luck('cpq'), /check that both ads ran in the same one/);
    assert.doesNotMatch(await luck('cpq'), /same days/);
    await waitPlot('#detail');
    const slider = p.locator('#detail .plot-touch');
    const recordsFor = (id) =>
      rows
        .filter((r) => r.revision_id === id && r.day >= '2026-04-13')
        .sort((a, b) => a.day.localeCompare(b.day));
    const daily = (id) =>
      recordsFor(id).map((r) => 'USD ' + (Number(r.spend) / Number(r.qualified_inquiries)).toFixed(2));
    await slider.focus();
    await p.keyboard.press('Home');
    const field = daily('field'),
      detail = daily('detail');
    for (let i = 0; i < 14; i++) {
      const points = await p.locator('#detail .plot-key b').allTextContents();
      assert.deepEqual(points, [field[i], detail[i]]);
      assert.equal(await slider.getAttribute('aria-valuenow'), String(i + 1));
      await p.keyboard.press('ArrowRight');
    }
    await p.keyboard.press('End');
    assert.equal(await slider.getAttribute('aria-valuenow'), '14');
    const first = await svg.locator('.series.first circle').first().boundingBox();
    await p.touchscreen.tap(Math.round(first.x + 2), Math.round(first.y + 2));
    assert.equal(await slider.getAttribute('aria-valuenow'), '1');
    await p.selectOption('#detail-metric', 'quality');
    await waitPlot('#detail');
    assert.deepEqual(await values.allTextContents(), ['47.9%', '67.0%']);
    await p.selectOption('#detail-metric', 'ctr');
    assert.deepEqual(await values.allTextContents(), ['1.76%', '1.74%']);
    for (const width of [320, 375, 390, 660, 768, 820, 990, 1024, 1280, 1440]) {
      await p.setViewportSize({ width, height: 830 });
      await p.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
      await visibleFit(p, width);
      const cards = await p
        .locator('.summary-card')
        .evaluateAll((nodes) => nodes.map((n) => n.getBoundingClientRect().top));
      assert.equal(cards[0], cards[1]);
    }
    await p.locator('.photo-view').first().click();
    assert.ok(await p.locator('#art').isVisible());
    await p.keyboard.press('Escape');
    assert.ok(await p.locator('#dialog').isVisible());
    await p.click('#close');
    await p.selectOption('#location', '');
    await p.selectOption('#sort', 'ctr');
    await waitPlot('#overview-chart');
    const chart = p.locator('#overview-chart .trend-svg');
    assert.ok(Number(await chart.getAttribute('data-min')) > 0);
    await p.click('#overview-chart .scale-toggle');
    assert.equal(await chart.getAttribute('data-min'), '0');
    await p.click('#overview-chart .scale-toggle');
    assert.ok(Number(await chart.getAttribute('data-min')) > 0);
    assert.equal(await chart.locator('.prior.stroke, .prior .stroke').count(), 1);
    const domains = await p
      .locator('.card .mini-plot')
      .evaluateAll((list) => list.map((s) => s.dataset.max));
    assert.equal(domains.length, 6);
    assert.equal(new Set(domains).size, 1);
    for (const m of ['quality', 'q', 'leads', 'imp', 'clicks', 'spend', 'cpl', 'cpc', 'cpq', 'ctr']) {
      await p.selectOption('#sort', m);
      await waitPlot('#overview-chart');
      assert.equal(await p.locator('.kpi[aria-pressed=true]').getAttribute('data-metric'), m);
    }
    await p.selectOption('#range', '0');
    await waitPlot('#overview-chart');
    assert.equal(await chart.locator('g.prior').count(), 0);
    await p.click('[data-mode=table]');
    await p.locator('.row-check').nth(0).check();
    await p.locator('.row-check').nth(1).check();
    assert.ok(await p.locator('#compare').isEnabled());
    await p.setViewportSize({ width: 375, height: 667 });
    await p.waitForFunction(() => innerWidth === 375 && innerHeight === 667);
    await p.evaluate(async () => {
      await document.fonts.ready;
      await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
      window.scrollTo(0, document.documentElement.scrollHeight);
    });
    await p.waitForFunction(() => document.querySelector('.toolbar').getBoundingClientRect().bottom <= 0);
    await p.waitForSelector('#tray:not([hidden])');
    await p.click('#tray-compare');
    await waitPlot('#detail');
    await p.click('#close');
    await p.click('#tray-reset');
    assert.equal(await p.locator('.row-check:checked').count(), 0);
    await p.goto(url(special));
    await p.selectOption('#account', {
      label: await p.locator('#account option').filter({ hasText: 'USD' }).innerText(),
    });
    await p.selectOption('#sort', 'cpq');
    await waitPlot('#overview-chart');
    assert.equal(
      await chart.locator('.series.first .stroke').count(),
      2,
      'zero denominator splits the line',
    );
    await p.locator('.cardtitle').first().click();
    await waitPlot('#detail');
    assert.deepEqual(await values.allTextContents(), ['—']);
    await p.locator('.daily-data summary').click();
    assert.equal(await p.locator('.daily-data tbody tr').count(), 14);
    await visibleFit(p, 375);
    await p.click('#close');
    await p.selectOption('#account', {
      label: await p.locator('#account option').filter({ hasText: 'CAD' }).innerText(),
    });
    await p.selectOption('#range', '0');
    await p.selectOption('#sort', 'spend');
    await waitPlot('#overview-chart');
    assert.equal(await p.locator('#overview-chart .plot-key b').innerText(), 'CAD 0.00');
    assert.equal(await p.locator('#overview-chart .series .dot').count(), 1);
    assert.equal(await p.locator('#overview-chart .series .stroke').count(), 0);
    const apart = await browser.newPage({ offline: true });
    apart.on('pageerror', (e) => errors.push(e.message));
    await apart.goto(url(separateWeeks()));
    await apart.click('#select-visible');
    await apart.click('#compare');
    const verdict = async (m) => {
      await apart.selectOption('#detail-metric', m);
      return apart.locator('.finding').innerText();
    };
    assert.match(await verdict('cpl'), /They didn’t run on the same days\./);
    // No verdict next to "Both ads need a reported value".
    assert.doesNotMatch(await verdict('cpq'), same);
    await apart.close();
    assert.deepEqual(errors, []);
    console.log(
      'Chart values, shared axes, keyboard, touch, filters, batch actions, gaps and single-day views passed.',
    );
  } finally {
    await browser.close();
    rmSync(temp, { recursive: true, force: true });
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
