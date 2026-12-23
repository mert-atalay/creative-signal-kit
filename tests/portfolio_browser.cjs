const { chromium }=require("playwright");
const assert=require('node:assert/strict'),{pathToFileURL}=require('node:url'),{resolve,join}=require('node:path');
const fs=require('node:fs'),os=require('node:os'),{execFileSync}=require('node:child_process');
const kit=(...args)=>execFileSync(process.env.PYTHON||'python',['kit.py',...args]);
(async()=>{
const b=await chromium.launch({channel:process.env.CHROME_CHANNEL||undefined});
const box=fs.mkdtempSync(join(os.tmpdir(),'vision-kit-'));
try{
 const src=join(box,'portfolio.html'),drafts=join(box,'drafts.html'),design=join(box,'design.json');
 kit('portfolio','--output',src);
 kit('portfolio','--with-editor','--output',drafts);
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
  for(const id of ['edit-selection','load-design','design-file','drafts-banner','quick-edit','studio'])assert.equal(await page.locator('#'+id).count(),0,id);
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
  assert.equal(await page.textContent('#export-tags'),'Export selected (2)');
  await page.fill('#query','Change the pull.');
  assert.equal(await page.locator('.card').count(),1);
  const download=page.waitForEvent('download');await page.click('#export-tags');
  const doc=JSON.parse(fs.readFileSync(await (await download).path(),'utf8'));
  assert.equal(doc.rows.length,1);assert.equal(doc.rows[0].revision,'detail');assert.ok(!JSON.stringify(doc).includes('image/jpeg'));
  await page.click('#reset');
  await page.locator('.card').filter({hasText:'Change the pull.'}).locator('.link').click();
  await page.waitForSelector('#inspect[open]');
  assert.match(await page.innerText('#detail'),/reuse a file/i);
  const tag=page.locator('#detail .right details, #detail details').filter({hasText:/^Need ·/}).first();
  await tag.locator('summary').first().click();
  assert.match(await tag.innerText(),/Labeller’s own estimate · 95%\. Not a measured accuracy\./);
  await page.locator('#detail .pair details').first().locator('summary').click();
  await fit();await snap('compare');
  await page.locator('.left summary').first().click();
  await page.selectOption('[aria-label="Creative task"]','concept');
  const brief=page.waitForEvent('download');await page.getByText('Download brief',{exact:true}).click();
  const packet=JSON.parse(fs.readFileSync(await (await brief).path(),'utf8'));
  assert.equal(packet.reference_revision,'detail');assert.equal(packet.market,'northport');
  assert.ok(packet.related_versions.every(x=>x.id!=='bike' && x.id!==packet.reference_revision));await fit();
  kit('packet','concept-diversification',await (await brief).path(),'--output',join(box,'plan-'+width+'.md'));
  await page.click('#close');
  assert.match(await page.locator('#limits').textContent(),/at least 80% sure\. That’s the labeller’s own estimate, not a measured accuracy\./);
  await page.click('#help');assert.ok(await page.locator('#setup').isVisible());await fit();
  assert.doesNotMatch(await page.innerText('#setup'),/create-ad/);
  // The draft editor is an experiment. It needs its own page.
  await page.goto(pathToFileURL(drafts).href);await fit();
  await page.selectOption('#market','northport');
  await page.selectOption('#axis','need');await page.selectOption('#value','repair');
  await page.click('#select-page');await page.click('#edit-selection');await page.waitForSelector('#studio[open]');
  assert.equal(await page.locator('#current-draft option').count(),2);await page.click('#exit-edit');
  await page.locator('.card').filter({hasText:'Change the pull.'}).locator('.link').click();
  await page.click('#quick-edit');assert.equal(await page.inputValue('#edit-headline'),'Change the pull.');await page.click('#exit-edit');
  await page.setInputFiles('#design-file',design);await page.waitForSelector('#studio[open]');
  assert.equal(await page.inputValue('#edit-headline'),'Swap the pull. Keep the bag.');
  await page.waitForFunction(()=>!document.getElementById('save-proof').disabled);await fit();
  assert.deepEqual(errors,[]);await page.close()
 }
 // An ad without labels says so, and the page shows both ways to add them.
 const batch=JSON.parse(fs.readFileSync('examples/board/batch.json','utf8')),bare=join(box,'bare.json'),plain=join(box,'bare.html');
 batch.units.find(u=>u.revision_id==='detail').vision=null;fs.writeFileSync(bare,JSON.stringify(batch));
 kit('portfolio',bare,'--output',plain);
 const page=await b.newPage({viewport:{width:390,height:900},offline:true});page.setDefaultTimeout(4200);
 await page.goto(pathToFileURL(plain).href);
 await page.locator('.card').filter({hasText:'Change the pull.'}).locator('.link').click();
 assert.match(await page.innerText('#detail'),/This ad has no labels yet\. Close this window and choose Add your ads for two ways to add them\./);
 await page.click('#close');await page.click('#help');
 const ways=await page.innerText('#setup');
 assert.match(ways,/Label them with your assistant[\s\S]*No API key[\s\S]*save-labels private\/first\/draft\.json/);
 assert.match(ways,/Label them with Gemini[\s\S]*your own API key[\s\S]*tag-batch/);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
 console.log('Offline portfolio, evidence, topic filtering, draft creation and tag export passed.');
}finally{fs.rmSync(box,{recursive:true,force:true});await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
