const {chromium}=require('playwright');
const assert=require('node:assert/strict'), fs=require('node:fs');
const {resolve}=require('node:path'), {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL||undefined});
 try{
 for(const width of [1440,390,320,768]){
  const p=await browser.newPage({viewport:{width,height:950},offline:true,acceptDownloads:true});
  p.setDefaultTimeout(5500);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network')});
  p.on('console',s=>{if(s.type()==='error')errors.push(s.text().slice(0,100))});
  const fit=async()=>assert.equal(await p.evaluate(()=>Math.max(0,document.documentElement.scrollWidth-innerWidth,...[...document.querySelectorAll('dialog[open]')].map(e=>e.scrollWidth-e.clientWidth))),0);
  await p.goto(pathToFileURL(resolve(process.env.DEMO_ROOT||'examples','watch/index.html')).href);
  const snap=async name=>{if(process.env.WRITE_PREVIEW&&[1440,390].includes(width))await p.screenshot({path:'.venv/watch-'+name+width+'.png'})};
  await snap('main');await fit();assert.deepEqual(errors,[]);
  assert.equal(await p.locator('tbody tr').count(),3);
  assert.match(await p.innerText('#headline'),/3 of 3/);
  await p.click('.hero button');await fit();
  assert.equal(await p.locator('#drawer article').count(),4);
  await p.click('#close');
  const dl=p.waitForEvent('download');await p.click('.primary');
  const note=JSON.parse(fs.readFileSync(await (await dl).path(),'utf8'));
  assert.equal(note.pattern.value,'observable_test');
  assert.equal(note.observations.length,4);
  assert.ok(!JSON.stringify(note).includes('The same clasp'));
  await p.locator('tbody button').first().click();
  await p.waitForSelector('dialog[open]');await fit();
  assert.match(await p.innerText('#drawer'),/Related executions/);
  await p.click('#close');await p.click('[data-view=patterns]');await fit();
  assert.match(await p.innerText('#panel'),/0 of 3/);
  await p.selectOption('#field','format');await fit();await snap('mix');
  await p.click('[data-view=ads]');await p.selectOption('#brand','port-cabin');await fit();
  assert.equal(await p.locator('#cards article').count(),1);
  await p.click('#clear');await p.fill('#query','locker');
  assert.ok(await p.locator('#cards article').count()>0);
  await fit();
  await p.goto(pathToFileURL(resolve(process.env.DEMO_ROOT||'examples','capture.html')).href);
  await fit();
  const entry=p.waitForEvent('download');await p.click('#save');
  const sample=JSON.parse(fs.readFileSync(await (await entry).path(),'utf8'));
  assert.equal(sample.workspace_id,'demo');assert.equal(sample.captures[0].complete,false);
  await p.goto(pathToFileURL(resolve(process.env.DEMO_ROOT||'examples','labels.html')).href);
  await p.fill('#search','price comparison');await fit();
  assert.ok(await p.locator('#fields article:visible').count()>0);
  assert.deepEqual(errors,[]);
  await p.close();
 }
 console.log('Competitor snapshots, field mix, evidence, device widths and brief export passed.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
