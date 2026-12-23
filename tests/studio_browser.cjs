// The draft editor is in development. No page has it unless asked, so build pages that do.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const {tmpdir} = require('node:os');
const {join, resolve} = require('node:path');
const {pathToFileURL} = require('node:url');

const root = resolve(__dirname, '..');
const python = (...args) => execFileSync(process.env.PYTHON || 'python', args, {cwd: root});
// The report command has no flag for the editor.
const review = `
from pathlib import Path
import sys
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.dashboard import render
from src.creative_signal.review import review
brand, tax, batch = (read(ROOT / name) for name in
    ('config/brand.example.json', 'config/taxonomy.json', 'examples/driftloom.json'))
page = render(brand, batch, review(brand, tax, batch), editor=True)
Path(sys.argv[1]).write_text(page, encoding='utf8')
`;

async function fit(page) {
  await page.waitForFunction(() => !document.getElementById('save-proof').disabled);
  // The dialog frame stays still. Only the form (on phones, the body) scrolls.
  const issues = await page.evaluate(() => {
    const studio = document.querySelector('#studio');
    const problems = [];
    for (const node of [studio, ...studio.querySelectorAll('.studio-body,#fields,#preview-zone')]) {
      if (node.scrollWidth > node.clientWidth + 1) problems.push(node.id + ' overflow');
    }
    if (studio.scrollHeight > studio.clientHeight + 1) problems.push('unreachable actions');
    for (const id of ['save-edit','export-design','exit-edit']) {
      const node = document.getElementById(id);
      const r = node.getBoundingClientRect();
      if (!node.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))) problems.push(id);
    }
    const canvas = document.getElementById('render');
    if (Math.abs(canvas.clientWidth/canvas.clientHeight - canvas.width/canvas.height)>.02) problems.push('distorted preview');
    return problems;
  });
  assert.deepEqual(issues, []);
}

async function run() {
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL || undefined});
  const folder = fs.mkdtempSync(join(tmpdir(), 'creative-studio-'));
  try {
    const urls = {};
    for (const task of ['board','report','portfolio']) {
      const file = join(folder, task+'.html');
      if (task === 'report') python('-c', review, file);
      else python('kit.py', task, '--with-editor', '--output', file);
      urls[task] = pathToFileURL(file).href;
    }
    const errors = [];
    const p = await browser.newPage({offline:true,acceptDownloads:true});
    p.on('pageerror', e => errors.push(e.message));
    p.on('request', r => {if (/^https?:/.test(r.url())) errors.push('External request')});
    p.setDefaultTimeout(6000);
    for (const [width,height] of [[1366,768],[390,844],[320,568],[812,375]]) {
      await p.setViewportSize({width,height});
      await p.goto('about:blank');
      await p.goto(urls.board+'#compare-example');
      await p.focus('#quick-edit');
      await p.keyboard.press('Enter');
      await p.waitForSelector('#studio[open]');
      await fit(p);
      assert.equal(await p.locator('#current-draft option').count(),2);
      assert.equal(await p.isVisible('#part-strip'),false);
      assert.equal(await p.isDisabled('#remove-logo'),true);
      if (width <= 780) {
        await p.click('#jump-to-preview');
        await p.waitForFunction(() => document.activeElement.id==='edit-headline');
      }
      await p.selectOption('#current-draft','1');
      assert.equal(await p.inputValue('#edit-headline'),'Change the pull.');
      await p.fill('#edit-headline','A new detail');
      await p.selectOption('#current-draft','0');
      assert.equal(await p.inputValue('#edit-headline'),'The everyday carry.');
      await p.check('#apply-all');
      await p.fill('#edit-headline','Both changed');
      await p.selectOption('#current-draft','1');
      assert.equal(await p.inputValue('#edit-headline'),'Both changed');
      await p.click('#undo-edit');
      await p.selectOption('#current-draft','1');
      assert.equal(await p.inputValue('#edit-headline'),'A new detail');
      await p.selectOption('#edit-placement','vertical');
      await p.locator('#fields summary').click();
      await fit(p);
      if (width <= 780) {
        await p.waitForFunction(() => document.querySelector('#jump-to-preview').textContent==='Preview');
        await p.click('#jump-to-preview');
        await p.waitForFunction(() => document.querySelector('.studio-body').scrollTop===0);
      }
      await p.click('#save-edit');
      await p.click('#all-drafts');
      assert.equal(await p.inputValue('#edit-placement'),'vertical');
      await p.keyboard.press('Escape');
      await p.waitForSelector('#studio[open]',{state:'hidden'});
      assert.equal(await p.evaluate(() => document.activeElement.id),'all-drafts');
    }
    for (const [width,height] of [[1280,800],[320,568]]) {
      await p.setViewportSize({width,height});
      for(const task of ['report','portfolio']) {
        await p.goto(urls[task]);
        await p.locator(task==='report'?'.entry':'.card .title').first().click();
        await p.click('#quick-edit');
        await fit(p);
        assert.equal(await p.isVisible('#draft-picker'),false);
        await p.click('#exit-edit');
      }
      await p.goto(urls.report);
      await p.click('#select-visible');
      await p.click('#edit-selection');
      assert.equal(await p.locator('#current-draft option').count(),3);
    }
    assert.deepEqual(errors,[]);
    console.log('Studio controls, comparison edits, preview, undo and keyboard return passed.');
  } finally {
    await browser.close();
    fs.rmSync(folder,{recursive:true,force:true});
  }
}
run().catch(error=>{console.error(error);process.exitCode=1});
