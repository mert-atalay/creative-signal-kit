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
     await p.waitForURL(to=>to.href.split('#')[0]===url);
    }else await p.goto(url);
    for(const href of await p.locator("a[href]").evaluateAll(as=>as.map(a=>a.href))){
     if(href.startsWith('https:'))assert.match(href,/^https:\/\/(github\.com\/mert-atalay\/creative-signal-kit|mertatalay\.com)(\/|$)/);
     else assert.ok(fs.existsSync(fileURLToPath(href)),href);
    }
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
   };
   await visit('index');
   assert.deepEqual(await p.locator('nav a').evaluateAll(links=>links.map(a=>[a.textContent,a.getAttribute('href')])),[
    ['Demo','index.html'],['My ads','my-ads.html'],['Performance','board.html'],['Learning','learning/index.html'],['More','flow.html']
   ]);
   assert.equal(await p.locator('nav [aria-current=page]').textContent(),'Demo');
   assert.equal(await p.locator('h1').count(),1);
   assert.ok(await p.locator('.page img').evaluate(i=>i.naturalWidth>1000));
   assert.equal(await p.locator("article img").evaluateAll(imgs=>imgs.every(i=>i.naturalWidth>0)),true);
   assert.deepEqual(await p.locator('.value').allTextContents(),['1.76%','1.74%']);
   assert.deepEqual(await p.locator('.mix tbody tr').evaluateAll(rows=>rows.map(r=>Array.from(r.cells,c=>c.textContent))),[
    ['Discovery','33.60','21.00'],['Returning','12.00','8.40'],['Both together','13.77','16.15']
   ]);
   await p.click("#outcome");assert.deepEqual(await p.locator(".value").allTextContents(),['USD 11.91','USD 8.53']);
   assert.equal(await p.getAttribute('#outcome','aria-pressed'),'true');
   assert.match(await p.innerText('#takeaway'),/28% less per qualified inquiry/);
   assert.match(await p.innerText('#takeaway'),/could still be luck/);
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
   if(process.env.WRITE_PREVIEW && [1280,390].includes(width)){
    await p.screenshot({path:".venv/tour-"+width+".png",fullPage:true});
   }
   await p.focus('#traffic');await p.keyboard.press('Space');
   assert.deepEqual(await p.locator(".value").allTextContents(),['1.76%','1.74%']);
   assert.equal(await p.getAttribute('#outcome','aria-pressed'),'false');
   // Two-ad check. The example opens filled in, then a visitor uses other numbers.
   const answer=()=>p.innerText('#answer'), reading=()=>p.innerText('#reading');
   const type=async values=>{for(const [id,text] of Object.entries(values))await p.fill('#'+id,text)};
   await p.click('.intro a[href="#check"]');
   assert.ok(await p.locator('#check').evaluate(n=>n.getBoundingClientRect().top<innerHeight/2));
   assert.equal(await p.inputValue('#a-spend'),'678.87');assert.equal(await p.inputValue('#b-good'),'61');
   assert.equal(await answer(),'Ad B probably brings better leads. It’s too early to say which ad is cheaper.');
   assert.match(await p.innerText('#quality'),/Clear gap[\s\S]+67%[\s\S]+48%[\s\S]+less than 1 time in 100/);
   assert.match(await p.innerText('#cost'),/Too close to call[\s\S]+8\.53[\s\S]+11\.91[\s\S]+28% less[\s\S]+about 8 times in 100/);
   assert.match(await p.innerText('#cost'),/a clear answer takes about 250 leads per ad\. You have 119 and 91\./);
   await p.click('#clear');
   assert.equal(await p.inputValue('#a-spend'),'');
   assert.equal(await answer(),'Fill in the spend and leads for both ads.');
   assert.ok(await p.locator('#proof').isHidden());
   await type({'a-spend':'$1,000','a-leads':'20','b-spend':'1000.00','b-leads':'60'});
   assert.equal(await answer(),'Ad B is probably cheaper per lead.');
   assert.ok(await p.locator('#quality').isHidden());
   assert.match(await reading(),/16\.67[\s\S]+50\.00[\s\S]+67% less/);
   await type({'a-good':'21','b-good':'10'});
   assert.equal(await answer(),'An ad can’t have more qualified leads than leads.');
   await type({'a-good':''});
   assert.equal(await answer(),'Add qualified leads for both ads, or leave both empty.');
   await type({'a-good':'10','b-good':'11'});
   assert.equal(await answer(),'Ad A probably brings better leads. It’s too early to say which ad is cheaper.');
   // Numbers pasted from a report, with either decimal mark.
   for(const [text,value] of [['1,250.50',1250.5],['1.250,50',1250.5],['678,87',678.87],['1,250',1250],['678.87',678.87],
    ['12.5',12.5],['0.125',.125],['1,234,567',1234567],['1.234.567,8',1234567.8],['$ 1 250',1250],['CA$1,250.50',1250.5],
    ['USD 678.87',678.87],['1.250,50 TL',1250.5],['',null]])assert.equal(await p.evaluate(t=>read(t),text),value,text);
   assert.equal(await p.evaluate(()=>read('1.250',true)),1250);
   for(const text of ['1.250','twenty','-5','1,2345','1.2.3','12k','1,25.5,0'])assert.ok(Number.isNaN(await p.evaluate(t=>read(t),text)),text);
   // Small, close, lopsided and absurd inputs must not produce advice that contradicts them.
   await type({'a-spend':'100','b-spend':'100','a-leads':'3','b-leads':'3','a-good':'3','b-good':'0'});
   assert.match(await p.innerText('#quality'),/too few leads so far to say how many you need/);
   assert.doesNotMatch(await reading(),/clear answer takes/);
   await type({'a-spend':'200000','b-spend':'200000','a-leads':'20000','b-leads':'20100','a-good':'','b-good':''});
   assert.match(await p.innerText('#cost'),/about 630,000 leads per ad\. You have 20,000 and 20,100\./);
   await type({'a-spend':'100','b-spend':'100','a-leads':'126','b-leads':'71','a-good':'103','b-good':'58'});
   assert.match(await p.innerText('#quality'),/Both ads have about the same share of qualified leads, 81\.7%\.$/);
   await type({'a-good':'','b-good':''});
   await type({'a-spend':'2949','b-spend':'370','a-leads':'2','b-leads':'84'});
   assert.match(await p.innerText('#cost'),/more than 99% less/);
   await type({'a-leads':'999999999999999'});
   assert.equal(await answer(),'Those counts are too large for this check.');
   await type({'a-spend':'678.874','a-leads':'20'});
   assert.equal(await answer(),'Use plain numbers, such as 1250 or 1,250.50.');
   await type({'a-spend':'1000','b-spend':'1000','a-leads':'20','b-leads':'60','a-good':'10','b-good':'11'});
   await type({'a-leads':'twenty'});
   assert.equal(await answer(),'Use plain numbers, such as 1250 or 1,250.50.');
   await type({'a-leads':'0','a-good':'','b-leads':'3','b-good':''});
   assert.equal(await answer(),'Too close to call. You need more leads to know.');
   assert.match(await p.innerText('#cost'),/Ad A has no leads yet/);
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
   await p.click('#example');
   assert.equal(await p.inputValue('#b-leads'),'91');assert.match(await answer(),/^Ad B probably brings better leads/);
   // Vision agent. Both boxes sit on the picture, and the way to run it is one click away.
   const shot=await p.locator('.shot').boundingBox();
   assert.ok(await p.locator('.shot img').evaluate(i=>i.naturalWidth>0));
   assert.ok(Math.abs(shot.width-shot.height)<2);
   assert.equal(await p.locator('.spot').count(),2);
   for(const spot of await p.locator('.spot').all()){
    const box=await spot.boundingBox();
    assert.ok(box.width>30&&box.height>30);
    assert.ok(box.x>=shot.x-1&&box.y>=shot.y-1&&box.x+box.width<=shot.x+shot.width+1&&box.y+box.height<=shot.y+shot.height+1);
   }
   await p.click('.next a[href="#own-ad"]');
   assert.ok(await p.locator('#own-ad').evaluate(n=>{const y=n.getBoundingClientRect().top;return y>=0&&y<innerHeight/2}));
   const prompt=fs.readFileSync(resolve(process.env.DEMO_ROOT || 'examples','vision/prompt.txt'),'utf8').replaceAll('\r\n','\n');
   assert.equal(await p.locator('#prompt').evaluate(t=>t.value),prompt);
   assert.ok(await p.locator('#prompt').isHidden());
   await p.evaluate(()=>Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async t=>{window.copied=t}}}));
   await p.focus('#copy');await p.keyboard.press('Enter');
   await p.waitForFunction(()=>document.querySelector('#copied').textContent);
   assert.match(await p.innerText('#copied'),/^Copied\./);
   assert.equal(await p.evaluate(()=>window.copied),prompt);
   assert.ok(await p.locator('#prompt').isHidden());
   // A blocked or missing clipboard must still leave the visitor with the text selected.
   for(const value of ['blocked','missing']){
    await p.reload();
    await p.evaluate(kind=>{
     document.execCommand=()=>false;
     Object.defineProperty(navigator,'clipboard',{configurable:true,value:kind==='missing'?undefined:{writeText:async()=>{throw new Error('blocked')}}});
    },value);
    await p.click('#copy');
    await p.waitForFunction(()=>document.querySelector('#copied').textContent);
    assert.match(await p.innerText('#copied'),/Press Ctrl or Cmd \+ C/);
    assert.ok(await p.locator('#prompt').isVisible());
    assert.ok(await p.locator('#prompt').evaluate(t=>document.activeElement===t&&t.selectionStart===0&&t.selectionEnd===t.value.length));
   }
   await p.click('.actions a[href="#start"]');
   assert.ok(await p.locator('#bring').evaluate(n=>n.getBoundingClientRect().top<innerHeight/2));
   assert.equal(await p.locator('.need table').first().locator('tbody tr').count(),6);
   assert.match(await p.innerText('.need .ways'),/Easy: your AI assistant[^]*Advanced: your own vision agent/);
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
   // The public example of My ads opens on its own and leads back here.
   await p.click('.mine .primary');
   await p.waitForFunction(()=>document.querySelector('h1')?.textContent==='My ads');
   assert.match(await p.innerText('main'),/Made-up example/);
   if(await p.locator('#menu-button').isVisible())await p.click('#menu-button');
   await p.click('#menu a[data-to="briefs"]');
   await p.waitForFunction(()=>document.querySelector('h1').textContent==='Briefs');
   assert.equal(await p.locator('main article').count(),3);
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
   await p.click('#home-link');
   await p.waitForSelector('#question');
   await p.click('.case .primary'); await p.waitForSelector('#dialog[open]');
   const content=await p.locator('#detail').innerText();
   assert.match(content,/11\.91/);assert.match(content,/8\.53/);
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
   assert.match(await p.innerText('#caption'),/Primary metric · Cost \/ qualified/);
   assert.match(await p.innerText('#results'),/USD 21[.]00[\s\S]+USD 33[.]60/);
   await p.selectOption('#account','1');
   assert.match(await p.innerText('#results'),/USD 8[.]40[\s\S]+USD 12[.]00/);
   await p.selectOption('#account','2');
   assert.match(await p.innerText('#mix'),/combined ranking reverses/);
   assert.match(await p.innerText('#mix'),/Change the pull/);
   assert.match(await p.innerText('#results'),/USD 13[.]77[\s\S]+USD 16[.]15/);
   // A luck check cannot see a campaign mix, so combined totals never get a verdict.
   const compare=async()=>{
    await p.click('#select-visible');await p.click('#compare');
    const text=await p.innerText('.finding');
    await p.click('#close');await p.click('#select-visible');
    return text;
   };
   assert.match(await compare(),/Choose one campaign to check for luck\./);
   await p.selectOption('#account','0');
   assert.match(await compare(),/Clear gap\. With two identical ads, a result this unusual happens about 3 times in 100\.$/);
   await p.selectOption('#account','2');
   await p.selectOption('#sort','spend');
   assert.doesNotMatch(await p.innerText('#mix'),/ranking reverses/);
   await p.selectOption('#sort','cpq');
   assert.match(await p.innerText('#mix'),/combined ranking reverses/);
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
   await visit('index');
   assert.match(await p.innerText('footer'),/Made by Yigit Mert Atalay/);
   await visit('flow','nav a[href="flow.html"]');
   assert.match(await p.innerText('footer'),/Made by Yigit Mert Atalay/);
   for(const row of await p.locator('details').all()){
    await row.locator('summary').focus(); await p.keyboard.press('Enter');
    assert.ok(await row.locator('nav').isVisible());
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
    await p.keyboard.press('Space'); assert.ok(await row.locator('nav').isHidden());
   }
   assert.deepEqual(errors,[]);
   await p.close();
  }
  console.log("Offline tour, metric switch, campaign reversal, learning, comparison, map and links passed.");
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
