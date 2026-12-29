// Exercise the current offline page with the fictional studio's embedded ad data.
const { chromium } = require('playwright');
const axe = require('axe-core');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { createHash } = require('node:crypto');

const read = file => readFileSync(join(__dirname, '..', file), 'utf8');
const source = file => read('src/creative_signal/' + file);
const demo = JSON.parse(read('examples/my-ads.html').split('id="data">')[1].split('</script>')[0]);
const script = source('ads_numbers.js') + source('ads.js'), style = source('ads.css');
const hash = s => "'sha256-" + createHash('sha256').update(s).digest('base64') + "'";
const policy = "default-src 'none'; img-src data:; script-src " + hash(script) + '; style-src ' + hash(style);
function html(data) {
  const parts = {script, style, policy, title: 'Studio', data: JSON.stringify(data).replaceAll('<', '\\u003c')};
  return source('ads.html').replace(/@(\w+)@/g, (_, key) => parts[key]);
}
const untrusted = '<img src=x alt=unexpected>';
const review = (complete, audience) => ({
  readers: 2, complete, products: ['Clay lesson'],
  fields: {
    audience: {status: 'agreement', label: audience, evidence: [{source: 'headline', quote: untrusted}]},
    theme: {status: 'single', label: 'A first lesson', evidence: [{source: 'text', quote: 'Join the class'}]},
    invitation: {status: 'agreement', label: 'Book a class', evidence: [{source: 'button', quote: 'Book'}]},
    incentive: {status: 'not_seen', label: 'Not seen', evidence: []},
    timing: {status: 'review', label: 'Spring', evidence: [{source: 'art:1', quote: 'Spring classes'}]}
  }
});
const current = demo.ads.find(a => a.ad !== a.revision);
const other = demo.ads.find(a => a.campaign !== current.campaign);
const message_reviews = {
  [current.ad]: review(true, 'Old version'),
  [current.revision]: {...review(true, 'New makers'), products_status: 'single', readers: 1,
    product_evidence: [{product: 'Clay lesson', source: 'text', quote: untrusted}]},
  [other.revision]: {...review(false, 'Collectors'), products: [], products_status: 'review',
    product_disagreement: true, coverage_gaps: ['Check the rest of the video.']}
};

(async () => {
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL || undefined});
  try {
    for (const width of [1366, 390]) {
      const page = await browser.newPage({viewport: {width, height: 860}, offline: true});
      const errors = [];
      page.setDefaultTimeout(3500);
      page.on('pageerror', e => errors.push(e.message));
      page.on('request', req => /^https?:/.test(req.url()) && errors.push(req.url()));
      const panel = page.locator('.message-groups');
      const check = async () => {
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        const violations = await page.evaluate(async () => {
          const tags = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
          const report = await window.axe.run(document, {runOnly: {type: 'tag', values: tags}});
          return report.violations.map(rule => [rule.id, rule.nodes.map(node => node.target)]);
        });
        assert.deepEqual(violations, []);
      };
      await page.setContent(html(demo));
      assert.equal(await page.locator('h1').innerText(), 'My ads');
      assert.equal(await panel.count(), 0);
      const stats = await page.locator('.stats').first().textContent();
      await page.goto('about:blank');
      await page.setContent(html({...demo, message_review_notice: 'Review changed. ' + untrusted}));
      assert.match(await page.locator('main').innerText(), /Review changed/);
      assert.equal(await page.locator('main img[alt="unexpected"]').count(), 0);
      await page.goto('about:blank');
      await page.setContent(html({...demo, message_reviews}));
      await page.evaluate(axe.source);
      assert.equal(await page.locator('.stats').first().textContent(), stats);
      assert.equal(await panel.count(), 1);
      assert.match(await panel.innerText(), /1 partial review/);
      const choose = name => panel.getByRole('button', {name, exact: true}).click();
      const group = label => panel.locator('details > summary').filter({hasText: label});
      assert.match(await group('A first lesson').innerText(), /2 ads/);
      await choose('Invitation');
      assert.match(await group('Book a class').innerText(), /2 ads/);
      await choose('Incentive');
      assert.match(await group('Not seen').innerText(), /1 ad/);
      assert.match(await group('Unknown').innerText(), /1 ad/);
      await choose('Timing in the ad');
      assert.match(await group('Needs review').innerText(), /2 ads/);
      assert.doesNotMatch(await panel.innerText(), /Spring/);
      await choose('Products');
      assert.match(await group('Clay lesson').innerText(), /1 ad/);
      assert.match(await group('Products differ').innerText(), /1 ad/);
      await group('Products differ').click();
      await panel.getByRole('link').first().click();
      await page.locator('.message-evidence summary').click();
      assert.match(await page.locator('.message-evidence').innerText(), /Products differ/);
      assert.match(await page.locator('.message-evidence').innerText(), /rest of the video/);
      await page.evaluate(() => location.hash = 'home');
      await panel.waitFor();
      await choose('Audience');
      if (width < 600) await page.locator('#bar-button').click();
      await page.locator('#pick-campaign').selectOption({label: current.campaign});
      assert.doesNotMatch(await panel.innerText(), /Collectors|Old version|partial review/);
      await group('New makers').click();
      await check();
      await panel.getByRole('link').first().click();
      const detail = page.locator('.message-evidence');
      await detail.locator('summary').click();
      assert.match(await detail.innerText(), /Clay lesson/);
      assert.match(await detail.innerText(), /One reader/);
      assert.ok((await detail.innerText()).split(untrusted).length >= 3);
      assert.match(await detail.innerText(), /Spring classes/);
      assert.ok((await detail.innerText()).includes(untrusted));
      assert.equal(await detail.locator('img').count(), 0);
      await check();
      await page.locator('.crumb a').click();
      await page.locator('#search').fill(current.ad);
      assert.equal(await panel.count(), 1);
      await panel.locator(':scope > summary').click();
      assert.match(await group('New makers').innerText(), /1 ad/);
      await page.locator('#search').fill('zz-no-ad-fits');
      assert.equal(await panel.count(), 0);
      assert.deepEqual(errors, []);
      await page.close();
    }
    console.log('Message reviews: evidence, filters, version isolation and accessibility at 2 widths');
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
