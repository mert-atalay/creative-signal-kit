const { chromium }=require("playwright");
const assert=require('node:assert/strict'),{pathToFileURL}=require('node:url'),{resolve,join}=require('node:path');
const fs=require('node:fs'),os=require('node:os'),{execFileSync}=require('node:child_process');
const kit=(...args)=>execFileSync(process.env.PYTHON||'python',['kit.py',...args]);
(async()=>{
const b=await chromium.launch({channel:process.env.CHROME_CHANNEL||undefined});
const box=fs.mkdtempSync(join(os.tmpdir(),'vision-kit-'));
try{
 const src=join(box,'portfolio.html'),design=join(box,'design.json');
 kit('portfolio','--output',src);
 kit('create-ad','examples/board/batch.json','examples/creation/local.json','--source','detail','--photo','examples/board/art/frame-4.webp','--photo-rights','--output',design);
 for(const width of [1440,390,320,810]){
  const page=await b.newPage({viewport:{width,height:970},offline:true,acceptDownloads:true});
  const errors=[];page.on('pageerror',err=>{errors.push(err.message);console.error(err.message)});
  page.on('request',r=>{if(/^https?:/i.test(r.url()))errors.push('network')});
  page.on('dialog',async d=>{errors.push(d.message());await d.dismiss()});
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,80))});
  page.setDefaultTimeout(4200);
  await page.goto(pathToFileURL(src).href);
  const snap=async name=>{if(process.env.WRITE_PREVIEW && [1440,390].includes(width))await page.screenshot({path:'.venv/'+name+width+'.png'})};
  const fit=async()=>assert.equal(await page.evaluate(()=>Math.max(0,document.documentElement.scrollWidth-innerWidth,...[...document.querySelectorAll("dialog[open]")].map(e=>e.scrollWidth-e.clientWidth))),0);
  assert.deepEqual(errors,[]);assert.equal(await page.locator('.card').count(),6);await snap('portfolio');await fit();
  await page.locator('.tick').first().click();
  const single=page.waitForEvent('download');await page.click('#export-tags');
  const filtered=JSON.parse(fs.readFileSync(await (await single).path(),'utf8'));
  assert.deepEqual(filtered.rows.map(x=>x.revision),['field']);
  await page.locator('.tick').first().click();
  await page.click('[data-view=topics]');assert.equal(await page.locator('.group').count(),3);await fit();
  await page.selectOption('#market','northport');
  await page.selectOption('#axis','need');await page.selectOption('#value','repair');
  assert.equal(await page.locator('.card').count(),2);await page.click('#select-page');
  await page.click('#edit-selection');await page.waitForSelector('#studio[open]');assert.equal(await page.locator('#current-draft option').count(),2);await page.click('#exit-edit');
  await page.fill('#query','Change the pull.');
  assert.equal(await page.locator('.card').count(),1);
  const download=page.waitForEvent('download');await page.click('#export-tags');
  const doc=JSON.parse(fs.readFileSync(await (await download).path(),'utf8'));
  assert.equal(doc.rows.length,1);assert.equal(doc.rows[0].revision,'detail');assert.ok(!JSON.stringify(doc).includes('image/jpeg'));
  await page.click('#reset');
  await page.locator('.card').filter({hasText:'Change the pull.'}).locator('.link').click();
  await page.waitForSelector('#inspect[open]');
  assert.match(await page.innerText('#detail'),/reuse a file/i);
  await page.locator('#detail .pair details').first().locator('summary').click();
  await fit();await snap('compare');
  await page.locator('.left summary').first().click();
  await page.selectOption('[aria-label="Creative task"]','concept');
  const brief=page.waitForEvent('download');await page.getByText('Download brief',{exact:true}).click();
  const packet=JSON.parse(fs.readFileSync(await (await brief).path(),'utf8'));
  assert.equal(packet.reference_revision,'detail');assert.equal(packet.market,'northport');
  assert.ok(packet.related_versions.every(x=>x.id!=='bike' && x.id!==packet.reference_revision));await fit();
  kit('packet','concept-diversification',await (await brief).path(),'--output',join(box,'plan-'+width+'.md'));
  await page.click('#quick-edit');assert.equal(await page.inputValue('#edit-headline'),'Change the pull.');await page.click('#exit-edit');
  await page.click('#help');assert.ok(await page.locator('#setup').isVisible());await fit();
  await page.setInputFiles('#design-file',design);await page.waitForSelector('#studio[open]');
  assert.equal(await page.inputValue('#edit-headline'),'Swap the pull. Keep the bag.');
  await page.waitForFunction(()=>!document.getElementById('save-proof').disabled);await fit();
  assert.deepEqual(errors,[]);await page.close()
 }
 console.log('Offline portfolio, evidence, topic filtering, draft creation and tag export passed.');
}finally{fs.rmSync(box,{recursive:true,force:true});await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
