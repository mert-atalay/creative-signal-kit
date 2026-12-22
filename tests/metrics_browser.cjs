// Open the exported, script-free delivery page at desktop and phone widths.
const {chromium} = require('playwright');
const {resolve} = require('node:path');
const {pathToFileURL} = require('node:url');
const assert = require('node:assert/strict');

(async () => {
  const browser = await chromium.launch({channel:process.env.CHROME_CHANNEL || undefined});
  try {
    for (const width of [1440, 961, 768, 390, 320]) {
      const page = await browser.newPage({viewport:{width,height:910},offline:true});
      const errors = [];
      page.on('pageerror',e=>errors.push(e.message));
      page.on('request',r=>{if(/^https?:/.test(r.url())) errors.push('network');});
      page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,90));});
      await page.goto(pathToFileURL(resolve(process.env.DEMO_ROOT||'examples','metrics.html')).href);
      assert.equal(await page.locator('.kpi').count(),4);
      assert.equal(await page.locator('figure rect').count(),4);
      assert.equal(await page.locator('details').count(),2);
      await page.locator('summary').last().focus();
      await page.keyboard.press('Enter');
      assert.equal(await page.locator('details[open]').count(),2);
      assert.deepEqual(await page.evaluate(()=>[...document.querySelectorAll('body,.scroll,td,th:not(thead th),.kpi,figure')].filter(x=>x.scrollWidth>x.clientWidth+1).map(x=>x.tagName)),[]);
      if(width<620) {
        const label=await page.locator('.delivery tbody tr:first-child td:last-child').evaluate(e=>getComputedStyle(e,'::before').content);
        assert.match(label,/Cost per click/);
      }
      assert.deepEqual(errors,[]);
      await page.close();
    }
    console.log('Weekly views, charts, keyboard, responsive tables and offline checks passed.');
  } finally {
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
