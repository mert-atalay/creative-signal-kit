// New brand → local pair → raw daily CSV → verified scope → reviewed next test.
const {chromium}=require('playwright');
const {execFileSync}=require('node:child_process');
const {join,resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const {mkdtempSync,readFileSync,writeFileSync,rmSync,copyFileSync}=require('node:fs');
const {tmpdir}=require('node:os');
const assert=require('node:assert/strict');
const root=resolve(__dirname,'..');
const temp=mkdtempSync(join(tmpdir(),'kit-campaign-'));
const file=name=>join(temp,name);
const day=n=>new Date(Date.now()-86400000*n).toISOString().slice(0,10);
const data=name=>JSON.parse(readFileSync(name,'utf8'));
const py=(...args)=>execFileSync(process.env.PYTHON||'python',args,{cwd:root,encoding:'utf8'});
const kit=(...args)=>JSON.parse(py('kit.py',...args));
const home=file('brand');
const run=(...args)=>kit('--workspace',home,...args);
const form=file('pair.json'),draft=file('pair/draft.json'), ads=[file('a.png'),file('b.png')];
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
   await card.locator('summary').click();
   await field('need').selectOption('choice');
   await field('hook').selectOption(name);
   await field('confidence').selectOption('0.9');
   await field('rights').check();
   await field('reviewed').check();
  }
  await checkFit(p);
  if(process.env.WRITE_PREVIEW)await p.screenshot({path:'.venv/campaign-preview.png',fullPage:true});
  await p.setViewportSize({width:360,height:844});await checkFit(p);
  await download(p,'#form button',form);
  assert.ok(!readFileSync(form,'utf8').includes('a.png'));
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
  console.log('New brand, two originals, CSV mapping, review, verified scope, learning and decision replay passed offline.');
 } finally{await browser.close();rmSync(temp,{recursive:true,force:true});}
})().catch(err=>{console.error(err);process.exitCode=1});
