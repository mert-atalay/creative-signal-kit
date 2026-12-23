// Developer-only scan of the rendered examples. No third-party scripts ship in reports.
const { chromium } = require('playwright');
const axe = require('axe-core');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { join, resolve } = require('node:path');
const { tmpdir } = require('node:os');
const { pathToFileURL } = require('node:url');
const { mkdtempSync, readFileSync, rmSync } = require('node:fs');

(async () => {
  const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || undefined });
  const folder = mkdtempSync(join(tmpdir(), 'creative-access-'));
  try {
    // No example has the draft editor, so build a board that does.
    const drafts = join(folder, 'drafts.html');
    execFileSync(process.env.PYTHON || 'python', ['kit.py', 'board', '--with-editor', '--output', drafts],
      { cwd: resolve(__dirname, '..') });
    const errors = [];
    let scans=0;
    for (const width of [1366, 390]) {
      const page = await browser.newPage({ offline: true, viewport: { width, height: 844 } });
      page.setDefaultTimeout(8000);
      page.on('pageerror', (error) => errors.push(error.message));
      page.on('request', (r) => {
        if (/^https?:/.test(r.url())) errors.push('Unexpected external request');
      });
      const scan = async (name) => {
        scans++;
        const findings = await page.evaluate(async () => {
          await document.fonts.ready;
          await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
          const report = await window.axe.run(document, {
            runOnly: { type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'] }
          });
          return report.violations.map((rule) => ({
            id: rule.id,
            targets: rule.nodes.map((node) => node.target)
          }));
        });
        if (findings.length) errors.push({ width, name, findings });
      };
      for (const name of ['my-ads','board','board/groups','portfolio','index','metrics','context/index','benchmark','demo','flow',
                          'start','campaign','import','workspace','labels','capture','watch/index','thresholds','learning/index']) {
        await page.goto(pathToFileURL(resolve(process.env.DEMO_ROOT || 'examples', name + '.html')).href);
        await page.evaluate(axe.source);
        await scan(name);
        if (name === 'board') {
          await page.locator('.pick').nth(0).click();
          await page.locator('.pick').nth(1).click();
          await page.click('#compare');
          await scan('comparison');
          await page.click('#close');
          await page.click('[data-mode=patterns]');
          await scan('patterns');
          await page.click('[data-mode=table]');
          await scan('table');
        }
        if (name === 'campaign') {
          const ad = page.locator('article').first();
          await ad.locator('[name=headline]').fill('From bike lane to desk.');
          await ad.locator('[name=primary]').fill('For people who ride to work.');
          await ad.locator('.chat > summary').click();
          await ad.locator('.prompt > summary').click();
          await ad.locator('[name=answer]').fill(readFileSync(resolve(__dirname, 'answers/detail-form-2.md'), 'utf8'));
          await scan('another ad’s answer');
          await ad.locator('.anyway').click();
          await ad.locator('.ready > summary').click();
          await scan('chat labels');
        }
        if(name==='learning/index'){
          await page.getByRole('button',{name:'Record decision'}).first().click();
          await scan('decision');
          await page.click('#close');
          for(const view of ['outcomes','decisions','uses','performance','imports']){
            await page.click('[data-view='+view+']');
            await scan('learn '+view);
          }
        }
        if (name === 'portfolio') {
          await page.locator('.link').first().click();
          await scan('portfolio inspection');
        }
      }
      await page.goto(pathToFileURL(drafts).href + '#compare-example');
      await page.evaluate(axe.source);
      await page.click('#quick-edit');
      await scan('editor');
      await page.close();
    }
    assert.deepEqual(errors, []);
    console.log('Automated accessibility checks passed on '+(scans/2)+' views at both widths.');
  } finally {
    await browser.close();
    rmSync(folder, { recursive: true, force: true });
  }
})().catch((e)=>{console.error(e);process.exitCode=1});
