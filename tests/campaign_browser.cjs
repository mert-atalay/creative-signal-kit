// New brand → local pair → raw daily CSV → verified scope → reviewed next test.
const {chromium}=require('playwright');
const {execFileSync}=require('node:child_process');
const {join,resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const {existsSync,mkdtempSync,readFileSync,realpathSync,writeFileSync,rmSync,copyFileSync}=require('node:fs');
const {tmpdir}=require('node:os');
const assert=require('node:assert/strict');
const root=resolve(__dirname,'..');
const temp=realpathSync(mkdtempSync(join(tmpdir(),'kit-campaign-')));
const file=name=>join(temp,name);
const day=n=>new Date(Date.now()-86400000*n).toISOString().slice(0,10);
const data=name=>JSON.parse(readFileSync(name,'utf8'));
const py=(...args)=>execFileSync(process.env.PYTHON||'python',args,{cwd:root,encoding:'utf8'});
const kit=(...args)=>JSON.parse(py('kit.py',...args));
const home=file('brand');
const run=(...args)=>kit('--workspace',home,...args);
const form=file('pair.json'),draft=file('pair/draft.json'), ads=[file('a.png'),file('b.png')];
const save='#form [type=submit]';
const checkFit=async p=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
async function download(page,query,path){
  const task=page.waitForEvent('download');
  await page.click(query);
  await (await task).saveAs(path);
}
async function stage(p){
  await p.click('#next');
  await p.waitForFunction(()=>!document.getElementById('status').textContent.includes('Checking files'));
  assert.equal(await p.innerText('#alert'),'');
  await checkFit(p);
}
// Label both ads with real answers from an AI chat. No key and no network.
async function chat(browser){
  const brand=data(join(root,'config/brand.example.json')),home=file('bags'),out=file('chat'),plan=file('chat.json');
  const {needs,themes,audiences,allowed_ctas}=brand;
  writeFileSync(file('bags.json'),JSON.stringify({...data(join(root,'examples/onboarding.json')),
    needs,themes,audiences,allowed_ctas,need:'routine',tag_mode:'compact'}));
  kit('onboard',home,'--answers',file('bags.json'));
  const answer=name=>readFileSync(join(root,'tests/answers',name+'.md'),'utf8');
  const units=data(join(root,'examples/board/batch.json')).units;
  const media=[1,4].map(n=>join(root,'examples/board/art/frame-'+n+'.webp'));
  const p=await browser.newPage({offline:true,viewport:{width:1280,height:920}});
  p.setDefaultTimeout(6000);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Unexpected network request');});
  await p.goto(pathToFileURL(join(home,'campaign.html')).href);
  const [a,b]=['bike','detail'].map((id,i)=>{
   const card=p.locator('article').nth(i),{headline,primary,cta}=units.find(u=>u.revision_id===id).copy;
   const row=ask=>card.locator('.ask',{hasText:ask}).locator('select');
   return {card,row,id,headline,primary,cta,field:n=>card.locator('[name="'+n+'"]'),found:()=>card.locator('.found').innerText(),
     shown:s=>card.locator(s).isVisible()};
  });
  const refused=async why=>{
   await p.click(save);
   await p.waitForFunction(()=>document.getElementById('status').textContent);
   assert.match(await p.innerText('#status'),why);
   assert.ok(await p.isEnabled(save));
  };

  const labelled=()=>p.innerText('#labelled');
  assert.match(await labelled(),/^0 of 2 ads have labels\. Without labels you can only compare numbers\./);

  // Paste first, fill in the ad later.
  await a.card.locator('.chat > summary').click();
  assert.ok(!await a.shown('.which'),'Ask which chat only once there is an answer');
  await a.field('answer').fill(answer('bike-form-1'));
  assert.match(await a.found(),/^Fill in the headline and post copy above first/);
  for(const [i,ad] of [a,b].entries()){
   await ad.field('image').setInputFiles(media[i]);
   await ad.field('revision').fill(ad.id+'-v1');
   await ad.field('concept').fill(ad.id);
   await ad.field('headline').fill(ad.headline);
   await ad.field('primary').fill(ad.primary);
   await ad.field('cta').selectOption(ad.cta);
  }
  assert.equal(await a.found(),'9 of 13 labels are ready. Look at the ad and pick the other 4, or leave them out.');
  assert.match(await labelled(),/^1 of 2 ads have labels\./);
  assert.ok(await a.shown('.look img'));
  // The whole ad, because its logo or button can be the answer.
  assert.equal(await a.card.locator('.look img').evaluate(x=>getComputedStyle(x).objectFit),'contain');
  // It stays at the top and never covers the question you reach.
  await a.card.locator('.open select').last().evaluate(x=>{x.focus();scrollBy(0,x.getBoundingClientRect().top-240);});
  for(let left=await a.card.locator('.open .ask').count();left>1;left--){
    await p.keyboard.press('Shift+Tab');
    const [question,ad]=await p.evaluate(()=>{const row=document.activeElement.closest('.ask');return [row,row.closest('.answers').querySelector('.look')].map(x=>x.getBoundingClientRect());});
    assert.ok(question.top>=ad.bottom,'The ad covers the question');
  }
  assert.ok(!await a.shown('.hand'),'One set of labels per ad');
  assert.ok(await b.shown('.hand'));

  // The prompt names the ad, lists this brand's choices and ends with the ad's words.
  await b.card.locator('.chat > summary').click();
  await p.evaluate(()=>Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async t=>{window.copied=t}}}));
  await b.card.locator('.copy').click();
  assert.match(await b.card.locator('.copied').innerText(),/^Copied\./);
  const copied=await p.evaluate(()=>window.copied);
  assert.match(copied,/Write "Ad B" in the top left cell\./);
  assert.match(copied,/Pick one: small repairs, daily carry, part comparison\./);
  assert.ok(copied.endsWith(['\n\nAd B','Text: '+b.primary,'Headline: '+b.headline,'Button: '+b.cta,''].join('\n')));
  assert.ok(!/[{}@]/.test(copied));
  await p.evaluate(()=>{document.execCommand=()=>false;Object.defineProperty(navigator,'clipboard',{configurable:true,value:undefined});});
  await b.card.locator('.copy').click();
  assert.match(await b.card.locator('.copied').innerText(),/Press Ctrl or Cmd \+ C/);
  assert.equal(await p.evaluate(()=>getSelection().toString()||document.activeElement.value.slice(document.activeElement.selectionStart,document.activeElement.selectionEnd)),copied);

  // Text that is no answer, and the other ad's answer.
  await b.field('answer').fill('Which ad do you mean?');
  assert.match(await b.found(),/^There’s no table of answers in this text/);
  await b.field('answer').fill(answer('bike-form-2'));
  assert.match(await b.found(),/^This answer is for Ad A\./);
  assert.equal(await b.card.locator('.ask').count(),0);
  await b.field('answer').fill(answer('bike-short-1'));
  assert.match(await b.found(),/^Is this the right ad’s answer\? 6 answers quote words .*button\. If those words are in the picture, use it anyway\.$/);
  for(const ad of [a,b])for(const name of ['rights','reviewed'])await ad.field(name).check();
  await a.field('chat').selectOption('chat-claude');
  await refused(/^Ad B\. Is this the right ad’s answer\?/);
  assert.match(await labelled(),/^1 of 2/,'An answer in doubt doesn’t count');
  await b.card.locator('.anyway').click();
  assert.match(await b.found(),/^6 of 13 labels are ready\./);
  assert.equal(await labelled(),'2 of 2 ads have labels.');
  assert.match(await b.card.locator('.open').innerText(),/quotes words that aren’t in the headline, post copy or button/);
  assert.equal(await b.field('chat').inputValue(),'chat-claude','Filled in from the other ad');

  // An answer about the picture alone could be from another pair.
  await b.field('answer').fill(['| Ad B | Answer | Where in the ad | How sure |','|---|---|---|---|',
   '| 6. What does the headline do? | benefit | Picture: "FIELDDAY" | 90% |','| 8. Main thing | hands | A hand on the zip | 90% |'].join('\n'));
  assert.equal(await b.found(),'Is this the right ad’s answer? It never quotes this ad’s headline or post copy.');
  await b.card.locator('.anyway').click();
  assert.match(await b.card.locator('.open').innerText(),/The chat said “benefit”, but not about this ad’s headline\./);

  // An answer is text. Nothing in it runs.
  await b.field('answer').fill(answer('detail-form-2').replace('| Existing owners |','| <img src=x onerror="document.title=1"><b>owners</b> |'));
  assert.match(await b.card.locator('.open').innerText(),/The chat said “<img src=x onerror="document\.title=1"><b>owners<\/b>”/);
  assert.equal(await b.card.locator('.answers :is(b,img):not(.look *)').count(),0);

  // The same answer twice.
  for(const ad of [a,b])await ad.field('answer').fill(answer('bike-short-1'));
  await b.card.locator('.anyway').click();
  await refused(/^Both ads have the same answer\./);

  // Pick what the chat wasn't sure of, and leave one ready label out.
  await a.field('answer').fill(answer('bike-form-1'));
  // Labels picked by hand stay until a chat's answer can take their place.
  await b.field('answer').fill('');
  await b.card.locator('.hand > summary').click();
  await b.field('hook').selectOption('question');
  await b.field('confidence').selectOption('0.9');
  await b.field('answer').fill('Which ad do you mean?');
  assert.match(await b.found(),/^There’s no table of answers in this text.* To keep the labels you picked by hand, empty this box\.$/);
  assert.ok(await b.shown('.hand'));
  assert.equal(await b.field('hook').inputValue(),'question');
  assert.equal(await labelled(),'2 of 2 ads have labels.');
  await b.field('answer').fill(answer('detail-form-2'));
  assert.match(await b.found(),/^These labels replace the ones you picked by hand\. 9 of 13 labels are ready\./);
  assert.equal(await b.field('hook').inputValue(),'');
  assert.ok(!await b.shown('.hand'));
  await a.row('main reason to care').selectOption({label:'Benefit (the chat’s answer)'});
  await a.row('What does the headline do?').selectOption('benefit');
  assert.match(await a.found(),/^11 of 13 labels are ready\./);
  await a.card.locator('.ready > summary').click();
  await a.row('How is the picture laid out?').selectOption('');
  assert.match(await a.found(),/^10 of 13 labels are ready\./);
  await p.setViewportSize({width:360,height:844});await checkFit(p);

  // New words are checked again. A new picture needs a new answer.
  await a.field('headline').fill('Made for rain.');
  await a.field('headline').blur();
  assert.match(await a.found(),/^You changed the ad’s words, so your picks were cleared\. Is this the right ad’s answer\?/);
  assert.ok(!await a.field('reviewed').isChecked());
  await a.field('headline').fill(a.headline);
  await a.field('headline').blur();
  assert.match(await a.found(),/^9 of 13 labels are ready\./);
  assert.equal(await a.row('main reason to care').inputValue(),'');
  await a.field('image').setInputFiles(media[1]);
  assert.match(await a.found(),/^You changed the picture, so the chat’s answer was removed\./);
  assert.equal(await a.field('answer').inputValue(),'');
  assert.ok(await a.shown('.hand')&&!await a.shown('.which'));
  assert.match(await labelled(),/^1 of 2/);

  // Which chat it was is part of the record.
  await a.field('image').setInputFiles(media[0]);
  await a.field('answer').fill(answer('bike-form-1'));
  await a.row('main reason to care').selectOption('benefit');
  // A space changes nothing, so the pick stays. Another answer clears it and says so.
  await a.field('answer').fill(answer('bike-form-1')+' \n');
  assert.match(await a.found(),/^10 of 13 labels are ready\./);
  await a.field('answer').fill(answer('bike-form-2'));
  assert.match(await a.found(),/^You changed the chat’s answer, so your picks were cleared\. \d+ of 13/);
  await a.field('answer').fill(answer('bike-form-1'));
  assert.match(await a.found(),/^9 of 13 labels are ready\./);
  await a.row('main reason to care').selectOption('benefit');
  for(const name of ['rights','reviewed'])await a.field(name).check();
  for(const ad of [a,b])await ad.field('chat').selectOption('');
  await a.card.locator('.chat > summary').click();
  await refused(/^Ad A\. Choose which chat gave the answer\./);
  assert.ok(await a.field('chat').evaluate(n=>n===document.activeElement));
  await a.field('chat').selectOption('chat-chatgpt');
  assert.equal(await b.field('chat').inputValue(),'chat-chatgpt');
  const used=await p.locator('article').evaluateAll(cards=>cards.map(card=>Object.fromEntries([...card.querySelectorAll('.ask select')]
    .filter(s=>s.value).map(s=>[s.getAttribute('aria-describedby').split('-')[1],s.value]))));
  assert.equal(Object.keys(used[0]).length,10);
  const locale=p.locator('[name=locale]');
  for(const [code,valid] of [['English',false],['pt-BR',true],['en',true]]){
   await locale.fill(code);
   assert.equal(await locale.evaluate(n=>n.checkValidity()),valid,code);
  }
  assert.equal(await locale.getAttribute('title'),'Use a short code, such as en or pt-BR.');
  await p.evaluate(()=>{
   window.locked=new Set();
   new MutationObserver(list=>list.forEach(m=>window.locked.add(m.target.type))).observe(document.getElementById('form'),
    {subtree:true,attributeFilter:['disabled']});
  });
  await download(p,save,plan);
  assert.deepEqual(await p.evaluate(()=>[...window.locked]),['submit'],'Only the download waits');
  assert.ok(!readFileSync(plan,'utf8').includes('frame-'));

  // The kit uses exactly the labels the page called ready, and the picks.
  kit('--workspace',home,'first-campaign',plan,'--media',...media,'--output',out);
  const seen=JSON.parse(py('-c',[
    'import json,sys','from src.creative_signal.vision_audit import audit_unit',
    'units=json.load(open(sys.argv[1],encoding="utf8"))["units"]','rows=[audit_unit(u,0.8) for u in units]',
    'print(json.dumps([r["eligible_axes"]|r["segments"][0]["eligible_tags"] for r in rows]))'].join('\n'),join(out,'draft.json')));
  assert.deepEqual(seen,used);
  const [first,second]=data(join(out,'draft.json')).units.map(u=>u.vision);
  assert.deepEqual([first.source,first.model_ref,first.prompt_version,second.prompt_version],['model','chat-chatgpt','chat-v1-checked','chat-v1']);

  // After Back the browser fills the fields in again. The page catches up and says what's gone.
  await p.goto(pathToFileURL(join(home,'import.html')).href);await p.goBack();
  assert.equal(await a.field('headline').inputValue(),a.headline,'The browser kept the words');
  assert.match(await a.found(),/^This page was loaded again, so labels you picked yourself are cleared\. 9 of 13 labels are ready\./);
  assert.equal(await labelled(),'2 of 2 ads have labels.');
  await a.card.locator('img').first().waitFor();
  // Version names are never suggested, so the browser leaves those out and asks for them.
  for(const ad of [a,b])for(const name of ['revision','concept'])await ad.field(name).fill(ad.id);
  await download(p,save,file('again.json'));
  assert.equal(data(file('again.json')).ads[0].digest,data(plan).ads[0].digest);
  assert.deepEqual(errors,[]);
  await p.close();
}
(async()=>{
 const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL||undefined});
 try{
  const answers={...data(join(root,'examples/onboarding.json')),brand_name:'Ember Coffee',workspace_id:'roast',location_id:'west',
    mark:'roastery',host:'roast.example',needs:{choice:'Which coffee should I choose?'},need:'choice',
    themes:['roasts'],audiences:['brewers'],voice:['Be specific.'],hypothesis:'An opening instruction may help explain the roast.',
    allowed_ctas:['See the box'],primary_metric:'outbound_ctr_pct',tag_mode:'strategy'};
  writeFileSync(file('answers.json'),JSON.stringify(answers));
  kit('onboard',home,'--answers',file('answers.json'));
  py('-c',"from PIL import Image; import sys; [Image.new('RGB',(1080,1350),c).save(p) for p,c in zip(sys.argv[1:],['olive','orange'])]",...ads);
  const p=await browser.newPage({offline:true,viewport:{width:1280,height:920}});
  p.setDefaultTimeout(6000);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Unexpected network request');});
  await p.goto(pathToFileURL(join(home,'index.html')).href);
  await p.click('a[href="campaign.html"]');
  assert.match(await p.innerText('#scope'),/Ember Coffee/i);
  for(const [i,name] of ['question','instruction'].entries()){
   const card=p.locator('article').nth(i),field=n=>card.locator('[name="'+n+'"]');
   await field('image').setInputFiles(ads[i]);
   await field('revision').fill(name+'-v1');
   await field('concept').fill(name);
   await field('headline').fill(i?'Pick your roast.':'Which roast is yours?');
   await field('primary').fill('Compare our coffee boxes.');
   await card.locator('.hand > summary').click();
   await field('need').selectOption('choice');
   await field('hook').selectOption(name);
   await field('confidence').selectOption('0.9');
   await field('rights').check();
   await field('reviewed').check();
  }
  await checkFit(p);
  assert.equal(await p.innerText('#labelled'),'2 of 2 ads have labels.');
  if(process.env.WRITE_PREVIEW)await p.screenshot({path:'.venv/campaign-preview.png',fullPage:true});
  await p.setViewportSize({width:360,height:844});await checkFit(p);
  await download(p,save,form);
  assert.ok(!readFileSync(form,'utf8').includes('a.png'));
  assert.ok((await p.innerText('#next pre')).includes(home),'The command names this workspace');
  assert.equal(await p.locator('#next pre').evaluate(e=>getComputedStyle(e).userSelect),'all','One click selects the command');
  const results=p.getByRole('link',{name:'Import results'});
  assert.ok(existsSync(new URL(await results.evaluate(a=>a.href))));
  // It opens beside the form, so nothing you filled in is lost.
  const beside=p.context().waitForEvent('page');
  await results.click();await (await beside).close();
  assert.equal(await p.innerText('#labelled'),'2 of 2 ads have labels.');
  const first=p.locator('article').first();
  await first.locator('[name=headline]').fill('A new headline.');
  assert.ok(!await first.locator('[name=reviewed]').isChecked());
  for(const field of ['need','hook','confidence'])assert.equal(await first.locator('[name='+field+']').inputValue(),'');
  await first.locator('[name=image]').setInputFiles(ads[1]);
  assert.ok(!await first.locator('[name=rights]').isChecked());
  run('first-campaign',form,'--media',...ads,'--output',file('pair'));
  assert.equal(data(draft).units[1].vision.axes.hook_tactic.value,'instruction');
  await p.goto(pathToFileURL(join(root,'examples/import.html')).href);
  const raw=['Ad ID,Day,Amount spent (USD),Impressions,Outbound clicks'];
  for(const id of [111,222])for(let d=10;d>=4;d--)raw.push([id,day(d),5,500,id===111?10:15].join(','));
  writeFileSync(file('raw.csv'),raw.join('\n'));
  await p.setInputFiles('#csv',file('raw.csv'));await p.setInputFiles('#batch',draft);await stage(p);
  for(const [id,value] of Object.entries({platform:'meta',account_ref:'local',timezone:'UTC',currency:'USD',data_through:day(1),attribution:'web7'})){
   if(await p.isEnabled('#'+id)) await p.fill('#'+id,value);
  }
  await p.selectOption('#objective','consideration');await stage(p);
  for(const [i,version] of ['question-v1','instruction-v1'].entries()){
   await p.fill('#alias-'+i,'use-'+i);await p.fill('#version-'+i,version);
  }
  await stage(p);await p.check('#confirmed');await download(p,'#next',file('daily.csv'));
  const match=['match',draft,file('daily.csv'),'--status','active','--output',file('result')];
  const plan=run(...match);assert.equal(plan.matched_rows,14);assert.equal(plan.excluded_rows,0);
  const result=run(...match,'--confirm',plan.confirmation,'--previews',...ads);
  assert.equal(result.learning.open_tests,0);
  const dashboard=pathToFileURL(join(home,'learning/index.html')).href;
  await p.goto(dashboard);
  assert.match(await p.innerText('#checks'),/verify-inventory/);await checkFit(p);
  const inventory=join(home,'learning/inventory.json');
  const verify=['verify-inventory',file('result/verified-batch.json'),'--captured-at','now','--output',inventory];
  const preview=run(...verify);
  assert.equal(preview.saved,false);assert.equal(preview.ads.length,2);
  run(...verify,'--confirm',preview.confirmation);
  copyFileSync(file('result/delivery.csv'),join(home,'learning/inbox/baseline.csv'));
  const sync=run('learn','sync');
  assert.equal(sync.open_tests,1);assert.equal(sync.rejected_files,0);
  await p.reload();
  assert.match(await p.innerText('#content'),/instruction/i);
  await p.getByText('Record decision',{exact:true}).click();
  await p.selectOption('#choice','test');
  await download(p,'#record form button[type=submit]',file('test.json'));
  assert.equal(run('learn','decide',file('test.json')).saved,true);
  await p.reload();assert.match(await p.innerText('#content'),/Record the outcome on a later date/);
  await checkFit(p);
  run('learn','sync','--metric','inquiries');
  await p.reload();assert.match(await p.innerText('#checks'),/Reporting only/);
  await checkFit(p);
  assert.deepEqual(errors,[]);
  await chat(browser);
  console.log('Two real chat answers, pasted, checked and picked, became the pair’s labels offline.');
  console.log('New brand, two originals, CSV mapping, review, verified scope, learning and decision replay passed offline.');
 } finally{await browser.close();rmSync(temp,{recursive:true,force:true});}
})().catch(err=>{console.error(err);process.exitCode=1});
