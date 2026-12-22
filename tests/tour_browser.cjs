const {chromium}=require("playwright");
const assert=require("node:assert/strict"), {resolve}=require('node:path');
const {pathToFileURL,fileURLToPath}=require("node:url"), fs=require('node:fs');
(async()=>{
 const b=await chromium.launch({channel:process.env.CHROME_CHANNEL || undefined});
 try{
  for(const width of [1280,390,320,768]){
   const p=await b.newPage({viewport:{width,height:850}});
   p.setDefaultTimeout(5500);
   const errors=[];
   p.on("pageerror",e=>errors.push(e.message));
   p.on("request",r=>{if(/^https?:/.test(r.url()))errors.push('Unexpected network request')});
   const visit=async name=>{
    await p.goto(pathToFileURL(resolve(process.env.DEMO_ROOT || "examples",name+".html")).href);
    for(const href of await p.locator("a").evaluateAll(as=>as.map(a=>a.href)))assert.ok(fs.existsSync(fileURLToPath(href)),href);
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
   };
   await visit('index');
   assert.equal(await p.locator("article img").evaluateAll(imgs=>imgs.every(i=>i.naturalWidth>0)),true);
   await p.click("#outcome");assert.deepEqual(await p.locator(".value").allTextContents(),['USD 11.91','USD 8.53']);
   if(process.env.WRITE_PREVIEW && [1280,390].includes(width)){
    await p.screenshot({path:".venv/tour-"+width+".png",fullPage:true});
   }
   await p.click('#traffic');assert.deepEqual(await p.locator(".value").allTextContents(),['1.76%','1.74%']);
   await p.click('.primary'); await p.waitForSelector('#dialog[open]');
   const content=await p.locator('#detail').innerText();
   assert.match(content,/11\.91/);assert.match(content,/8\.53/);
   await visit('index'); await p.click('.actions a:last-child');await p.waitForSelector('#studio[open]');
   assert.equal(await p.inputValue('#edit-headline'),'Change the pull.');
   await visit('learning/index');
   await p.click('[data-view=outcomes]');
   assert.equal(await p.locator('#content article').count(),3);
   await p.click('[data-view=performance]');
   await p.selectOption('#market','northport');
   assert.equal(await p.locator('#content article').count(),2);
   await p.click('[data-view=uses]');
   assert.match(await p.innerText('#content'),/Open with the observable action/);
   await visit('board/groups');
   assert.equal(await p.locator('#account option').count(),3);
   assert.match(await p.innerText('#results'), /9[.]00%/);
   await p.selectOption('#account','1');
   assert.match(await p.innerText('#results'), /2[.]00%/);
   await p.selectOption('#account','2');
   assert.match(await p.innerText('#mix'),/combined ranking reverses/);
   assert.match(await p.innerText('#mix'),/Change the pull/);
   await p.selectOption('#sort','spend');
   assert.doesNotMatch(await p.innerText('#mix'),/ranking reverses/);
   await p.selectOption('#sort','ctr');
   assert.match(await p.innerText('#mix'),/combined ranking reverses/);
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
   await visit('flow');
   for(const row of await p.locator('details').all()){
    await row.locator('summary').focus(); await p.keyboard.press('Enter');
    assert.ok(await row.locator('nav').isVisible());
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
    await p.keyboard.press('Space'); assert.ok(await row.locator('nav').isHidden());
   }
   assert.deepEqual(errors,[]);
   await p.close();
  }
  console.log("Offline tour, metric switch, comparison, editor, map and links passed.");
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
