const {chromium}=require("playwright");
const assert=require("node:assert/strict"), {resolve}=require('node:path');
const {pathToFileURL,fileURLToPath}=require("node:url"), fs=require('node:fs');
(async()=>{
 const b=await chromium.launch({channel:process.env.CHROME_CHANNEL || undefined});
 try{
  for(const width of [1280,390,320,768]){
   const p=await b.newPage({offline:true,viewport:{width,height:850}});
   p.setDefaultTimeout(5500);
   const errors=[];
   p.on("pageerror",e=>errors.push(e.message));
   p.on("console",m=>{if(m.type()==="error")errors.push(m.text())});
   p.on("request",r=>{if(/^https?:/.test(r.url()))errors.push('Unexpected network request')});
   const visit=async (name,fromDemo)=>{
    const url=pathToFileURL(resolve(process.env.DEMO_ROOT || "examples",name+".html")).href;
    if(fromDemo){
     await p.click(fromDemo);
     await p.waitForURL(url);
    }else await p.goto(url);
    for(const href of await p.locator("a").evaluateAll(as=>as.map(a=>a.href)))assert.ok(fs.existsSync(fileURLToPath(href)),href);
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
   };
   await visit('index');
   assert.deepEqual(await p.locator('nav a').evaluateAll(links=>links.map(a=>[a.textContent,a.getAttribute('href')])),[
    ['Demo','index.html'],['Performance','board.html'],['Learning','learning/index.html'],['More','flow.html']
   ]);
   assert.equal(await p.locator('nav [aria-current=page]').textContent(),'Demo');
   assert.equal(await p.locator("article img").evaluateAll(imgs=>imgs.every(i=>i.naturalWidth>0)),true);
   assert.deepEqual(await p.locator('.value').allTextContents(),['1.76%','1.74%']);
   assert.deepEqual(await p.locator('.mix tbody tr').evaluateAll(rows=>rows.map(r=>Array.from(r.cells,c=>c.textContent))),[
    ['Discovery','8.00%','9.00%'],['Returning','1.00%','2.00%'],['Pooled','7.36%','2.64%']
   ]);
   await p.click("#outcome");assert.deepEqual(await p.locator(".value").allTextContents(),['USD 11.91','USD 8.53']);
   assert.equal(await p.getAttribute('#outcome','aria-pressed'),'true');
   assert.match(await p.innerText('#takeaway'),/28% less per qualified inquiry/);
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
   if(process.env.WRITE_PREVIEW && [1280,390].includes(width)){
    await p.screenshot({path:".venv/tour-"+width+".png",fullPage:true});
   }
   await p.focus('#traffic');await p.keyboard.press('Space');
   assert.deepEqual(await p.locator(".value").allTextContents(),['1.76%','1.74%']);
   assert.equal(await p.getAttribute('#outcome','aria-pressed'),'false');
   await p.click('.primary'); await p.waitForSelector('#dialog[open]');
   const content=await p.locator('#detail').innerText();
   assert.match(content,/11\.91/);assert.match(content,/8\.53/);
   await visit('index'); await p.click('.actions a:last-child');await p.waitForSelector('#studio[open]');
   assert.equal(await p.inputValue('#edit-headline'),'Change the pull.');
   await visit('index');await visit('learning/index','.learning a');
   await p.click('[data-view=outcomes]');
   assert.equal(await p.locator('#content article').count(),3);
   assert.match(await p.innerText('#content'),/Lead with a demonstration/);
   await p.click('[data-view=performance]');
   await p.selectOption('#market','northport');
   assert.equal(await p.locator('#content article').count(),2);
   await p.click('[data-view=uses]');
   assert.match(await p.innerText('#content'),/Open with the observable action/);
   await visit('index');await visit('board/groups','.mix a.open');
   assert.equal(await p.locator('#account option').count(),3);
   assert.match(await p.innerText('#results'), /9[.]00%/);
   await p.selectOption('#account','1');
   assert.match(await p.innerText('#results'), /2[.]00%/);
   await p.selectOption('#account','2');
   assert.match(await p.innerText('#mix'),/combined ranking reverses/);
   assert.match(await p.innerText('#mix'),/Change the pull/);
   assert.match(await p.innerText('#results'),/7[.]36%[\s\S]+2[.]64%/);
   await p.selectOption('#sort','spend');
   assert.doesNotMatch(await p.innerText('#mix'),/ranking reverses/);
   await p.selectOption('#sort','ctr');
   assert.match(await p.innerText('#mix'),/combined ranking reverses/);
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
   await visit('index');await visit('flow','nav a[href="flow.html"]');
   for(const row of await p.locator('details').all()){
    await row.locator('summary').focus(); await p.keyboard.press('Enter');
    assert.ok(await row.locator('nav').isVisible());
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
    await p.keyboard.press('Space'); assert.ok(await row.locator('nav').isHidden());
   }
   assert.deepEqual(errors,[]);
   await p.close();
  }
  console.log("Offline tour, metric switch, campaign reversal, learning, comparison, editor, map and links passed.");
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
