// Exercise the actual renderer and downloaded decision file with no provider access.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const { readFileSync, rmSync, mkdtempSync } = require('node:fs');
const { tmpdir } = require('node:os');
const { join, resolve } = require('node:path');
const { execFileSync } = require('node:child_process');
const root = resolve(__dirname, '..'),
  dir = mkdtempSync(join(tmpdir(), 'signal-learn-'));
const file = join(dir, 'learning.html');
const pausedFile = join(dir, 'paused.html');
const firstFile = join(dir, 'first.html');
const endedFile = join(dir, 'ended.html');
const mixedFile = join(dir, 'mixed.html');
execFileSync(
  process.env.PYTHON || 'python',
  [
    '-c',
    `
from pathlib import Path
import sys
sys.path.insert(0,'tests')
from test_learning_html import fixture,render_learning
doc=fixture()
label="Campaign seasonal · Ad set outdoors · Group new-customers"
doc["suggestions"][0].update(group_label=label, mix_warning="Combining these groups reverses the ranking.")
group=dict(campaign_id="seasonal", adset_id="outdoors", comparison_group="new-customers")
for fact in doc["evidence"].values():
    if "scope" in fact:
        fact["scope"].update(group)
doc["uses"][0].update(**group, trace=[
    dict(classification="lesson", signal_id=f"idea-test-{i}", decision="supported",
         direction="lead_with_benefit" if i == 5 else None,
         evidence=[f"fact-link-{i}"], revisions=["field", "detail"]) for i in range(6)
])
doc["imports"][1]["active"]=False
Path(sys.argv[1]).write_text(render_learning(doc),encoding="utf8")
doc["pending_imports"]=1
doc["imports"][1]["active"]=True
Path(sys.argv[2]).write_text(render_learning(doc),encoding="utf8")
# Straight after a first import. Three ads share two tasks and two still collect results.
doc.update(pending_imports=0, suggestions=[], decisions=[], decision_log=[])
rights, copy = "Confirm the rights for every picture or video.", "Have a reviewer check the copy and claims."
scope = next(f["scope"] for f in doc["evidence"].values() if "scope" in f)
def ad(name, reasons, waiting=(), memory=""):
    return dict(revision=name, reasons=reasons, waiting=list(waiting), memory=memory, scope=scope)
doc["readiness"] = dict(reporting_only=False, checks=[
    ad("field", [rights, copy], ["3 of 7 required days reported."], "Label the customer question."),
    ad("detail", [rights, copy], memory="Label the customer question."),
    dict(ad("bike", [rights], ["420 of 1,000 required impressions."]), scope=None),
])
Path(sys.argv[3]).write_text(render_learning(doc),encoding="utf8")
# Two ads that have ended get no more results, so waiting can't help them.
gap = "3 of 7 required days reported."
doc["readiness"]["checks"] = [dict(ad(name, [], [gap]), ended=True, scope=None) for name in ("bike", "pack")]
Path(sys.argv[4]).write_text(render_learning(doc),encoding="utf8")
doc["readiness"]["checks"].append(dict(ad("field", [], [gap]), ended=False))
Path(sys.argv[5]).write_text(render_learning(doc),encoding="utf8")
`,
    file, pausedFile, firstFile, endedFile, mixedFile,
  ],
  { cwd: root },
);
(async () => {
  const b = await chromium.launch({ channel: process.env.CHROME_CHANNEL || undefined });
  try {
    const errors = [];
    for (const width of [1440, 390, 320, 810]) {
      const p = await b.newPage({ offline: true, viewport: { width, height: 910 }, acceptDownloads: true });
      p.on('pageerror', (e) => {
        errors.push(e.message);
        console.error(e.message);
      });
      p.on('request', (r) => {
        if (/^https?:/.test(r.url())) errors.push('external request');
      });
      p.on('console', (m) => {
        if (m.type() === 'error') errors.push(m.text().slice(0, 130));
      });
      p.setDefaultTimeout(5000);
      await p.goto(pathToFileURL(file).href);
      const fit = async () =>
        assert.deepEqual(
          await p.evaluate(() =>
            [...document.querySelectorAll('body,.panel,dialog[open],.reading,nav,.stat')]
              .filter((n) => n.scrollWidth > n.clientWidth + 2)
              .map((n) => n.className),
          ),
          [],
        );
      if (process.env.WRITE_PREVIEW && [1440, 390].includes(width))
        await p.screenshot({ path: '.venv/learn-' + width + '.png' });
      assert.equal(await p.locator('#content article').count(), 3);
      assert.match(await p.innerText('.mix-warning'), /reverses the ranking/);
      assert.match(await p.innerText('#content'), /SEASONAL/);
      await p.locator('article summary').first().focus();
      await p.keyboard.press('Enter');
      assert.match(await p.innerText('#content'), /fact-/);
      await fit();
      await p.selectOption('#market', 'northport');
      assert.equal(await p.locator('#content article').count(), 2);
      await p.getByText('Record decision', { exact: true }).click();
      await p.selectOption('#choice', 'hold');
      await p.fill('#day', '2026-05-03');
      const download = async () => {
        const promise = p.waitForEvent('download');
        await p.click('form button[type=submit]');
        return JSON.parse(readFileSync(await (await promise).path(), 'utf8'));
      };
      const payload = await download();
      assert.equal(payload.decision, 'hold');
      assert.equal(payload.reference, null);
      assert.ok(!Object.hasOwn(payload, 'direction'));
      assert.ok(await p.locator('#direction').isHidden());
      assert.equal(payload.location_filter, null);
      assert.equal(payload.as_of, '2026-05-02');
      assert.ok(payload.context_id.startsWith('snapshot-'));
      assert.equal(payload.schema, 'creative-signal/decision-v1');
      await p.keyboard.press('Escape');
      await p.getByText('Review outcome', { exact: true }).click();
      await p.selectOption('#choice', 'supported');
      await p.fill('#day', '2026-05-04');
      await p.fill('#reference', 'invalid reference');
      await p.click('form button[type=submit]');
      assert.ok(await p.locator('#error').isVisible());
      await p.fill('#reference', 'trial-demo');
      await p.fill('#lesson', 'New details clarified the question.');
      await fit();
      assert.equal(await p.inputValue('#direction'), '');
      assert.equal(await p.locator('#direction option').count(), 10);
      const noDirection = await download();
      assert.ok(!Object.hasOwn(noDirection, 'direction'));
      await p.selectOption('#direction', 'lead_with_question');
      await p.selectOption('#choice', 'inconclusive');
      assert.ok(await p.locator('#direction').isHidden());
      const uncertain = await download();
      assert.ok(!Object.hasOwn(uncertain, 'direction'));
      await p.selectOption('#choice', 'contradicted');
      await p.selectOption('#direction', 'avoid_question');
      const contradicted = await download();
      assert.equal(contradicted.direction, 'avoid_question');
      await p.selectOption('#choice', 'supported');
      assert.equal(await p.inputValue('#direction'), '');
      await p.selectOption('#direction', 'lead_with_demonstration');
      const outcome = await download();
      assert.equal(outcome.direction, 'lead_with_demonstration');
      assert.equal(outcome.signal_id, 'idea-sample-0');
      assert.equal(outcome.reference, 'trial-demo');
      assert.equal(outcome.lesson, 'New details clarified the question.');
      await p.click('#close');
      await p.click('[data-view=outcomes]');
      assert.equal(await p.locator('#content article').count(), 3);
      assert.match(await p.innerText('#content'), /Lead with a demonstration/);
      await p.selectOption('#result', 'contradicted');
      assert.match(await p.innerText('#content'), /Avoid a question opening/);
      assert.equal(await p.locator('#content article').count(), 1);
      await fit();
      await p.click('[data-view=decisions]');
      assert.equal(await p.locator('#content article').count(), 5);
      await fit();
      await p.click('[data-view=uses]');
      assert.match(await p.innerText('#content'), /earlier test/);
      await fit();
      await p.locator('#content summary').first().click();
      await p.getByText('Sources considered (6)', {exact:true}).click();
      assert.match(await p.innerText('#content'), /idea-test-5/);
      assert.match(await p.innerText('#content'), /fact-link-5/);
      assert.match(await p.innerText('#content'), /Direction considered · Lead with a benefit/);
      await fit();
      await p.click('[data-view=performance]');
      assert.match(await p.innerText('#content'), /Ad set outdoors/);
      await p.click('[data-view=imports]');
      assert.equal(await p.locator('#content article').count(), 2);
      assert.match(await p.innerText('#content'), /Past rejection/);
      assert.doesNotMatch(await p.locator('#content article').last().innerText(), /Duplicate rows/);
      await fit();
      await p.click('[data-stat="1"]');
      await p.selectOption('#market', 'lakeside');
      await fit();
      assert.equal(await p.locator('#content article').count(), 0);
      await p.goto(pathToFileURL(pausedFile).href);
      assert.match(await p.innerText('#attention'), /1 rejected file/);
      assert.equal(await p.locator('#content button.primary').count(), 0);
      await p.getByRole('button',{name:'Check imports'}).click();
      assert.match(await p.innerText('#content'), /Import rejected/);
      await fit();
      // A shared task is listed once. Ads that only need time are kept apart.
      await p.goto(pathToFileURL(firstFile).href);
      const checks = p.locator('#checks');
      assert.equal(await checks.locator('summary').first().innerText(), 'Before you compare · 2 things to do');
      const lines = async () => (await checks.locator('> details > ul > li').allInnerTexts()).map((s) => s.replace(/\n+/g, '\n'));
      assert.deepEqual(await lines(), [
        'Confirm the rights for every picture or video.\nAll 3 ads',
        'Have a reviewer check the copy and claims.\nDetail, Field',
        'Field · Campaign seasonal · Ad set outdoors · Group new-customers\n3 of 7 required days reported.',
        'Bike\n420 of 1,000 required impressions.',
        'Label the customer question.\nDetail, Field',
      ]);
      assert.match(await checks.innerText(), /Still collecting results/);
      await fit();
      await checks.getByText('Every check, ad by ad', { exact: true }).click();
      assert.equal(await checks.locator('.record').count(), 3);
      await fit();
      await p.selectOption('#market', 'lakeside');
      assert.deepEqual(await lines(), [
        'Confirm the rights for every picture or video.\nBike',
        'Bike\n420 of 1,000 required impressions.',
      ]);
      // An ad that ended is told apart from one that still runs.
      const gap = '3 of 7 required days reported.';
      await p.goto(pathToFileURL(endedFile).href);
      assert.equal(await checks.locator('summary').first().innerText(), 'Ended without enough to compare · All 2 ads');
      assert.deepEqual(await lines(), ['Bike\n' + gap, 'Pack\n' + gap]);
      assert.match(await checks.innerText(), /No more results will come for these ads\. Run one again/);
      assert.doesNotMatch(await checks.innerText(), /Still collecting|Nothing to do here/);
      await fit();
      await p.goto(pathToFileURL(mixedFile).href);
      assert.equal(await checks.locator('summary').first().innerText(), 'Still collecting results · Field');
      assert.deepEqual(await checks.locator('h3').allInnerTexts(), ['Still collecting results', 'Ended without enough to compare']);
      assert.deepEqual(errors, []);
      await p.close();
    }
    console.log('Learning views, scope, keyboard controls and decision handoffs passed.');
  } finally {
    await b.close();
    rmSync(dir, { recursive: true, force: true });
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
