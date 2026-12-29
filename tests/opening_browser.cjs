// Synthetic, local opening observations. Check actual bound evidence on both private views.
const { chromium }=require('playwright');
const assert=require('node:assert/strict');
const { execFileSync }=require('node:child_process');
const { cpSync,mkdtempSync,writeFileSync,readFileSync,rmSync }=require('node:fs');
const { join }=require('node:path');
const { tmpdir }=require('node:os');
const { pathToFileURL }=require('node:url');
const kit=(...args)=>JSON.parse(execFileSync(process.env.PYTHON||'python',['kit.py',...args]));
const observation=({code})=>({
  code,visual:'different',promise:'similar',
  left:{part:1,detail:'A hand demonstrating a change.',gain:'Make a repair.'},
  right:{part:1,detail:'An illustration. <b>Show proof.</b>',gain:'Fix the item.'}
});
(async()=>{
 const b=await chromium.launch({channel:process.env.CHROME_CHANNEL||undefined});
 const tmp=mkdtempSync(join(tmpdir(),'opening-demo-'));
 try{
  const file=n=>join(tmp,n), ws=file('office');
  const run=(...args)=>kit('--workspace',ws,...args);
  kit('portfolio','--opening-only','--output',file('form.json'));
  const {pairs}=JSON.parse(readFileSync(file('form.json'),'utf8'));
  assert(pairs.length>1);
  writeFileSync(file('responses.json'), JSON.stringify([observation(pairs[0])]));
  kit('portfolio','--openings',file('responses.json'),'--output',file('portfolio.html'));
  kit('onboard',ws,'--answers','examples/many-ads/studio.json');
  const base=file('inputs');cpSync('examples/many-ads/my-ads',base,{recursive:true});
  const check=run('add-ads',base);
  run('add-ads',base,'--confirm',check.confirmation);
  const form=run('compare-ads','ad-002','ad-003','--opening-only');
  assert.equal(form.write.left.part,1);
  const both=observation(form);
  writeFileSync(file('reply.json'),JSON.stringify(both));
  const saved=run('compare-ads','ad-002','ad-003','--openings',file('reply.json'),'--remember-opening');
  assert.equal(saved.diversity.overall_diversity,'visual_refresh');
  const snap=pathToFileURL(join(ws,'ads','index.html')).href+'#variety';
  for(const w of [1440,390,320]){
   const p=await b.newPage({viewport:{width:w,height:900},offline:true}), faults=[];
   p.setDefaultTimeout(3000);
   p.on('pageerror',e=>faults.push(e.message));
   p.on('request',r=>{if(/^https?:/.test(r.url()))faults.push('Remote request')});
   const fit=async()=>assert.equal(await p.evaluate(()=>Math.max(0,document.documentElement.scrollWidth-innerWidth,...[...document.querySelectorAll("dialog[open]")].map(e=>e.scrollWidth-e.clientWidth))),0);
   await p.goto(pathToFileURL(file('portfolio.html')).href);
   await p.getByText(/of .* eligible pairs assessed/).first().waitFor();
   await p.getByRole('button',{name:/Visual refresh/}).first().click();
   await p.locator('summary').filter({hasText:'Check opening evidence'}).first().click();
   assert.match(await p.locator('#detail').textContent(),/Show proof/);
   await fit();
   await p.goto(snap);
   await p.getByText('Reviewed openings').waitFor();
   await p.locator('summary').filter({hasText:'Visual refresh'}).first().click();
   assert.match(await p.locator('body').textContent(),/<b>Show proof.<\/b>/);
   assert.equal(await p.locator('b').filter({hasText:'Show proof'}).count(),0);
   await fit();
   await p.close();
   assert.deepEqual(faults,[]);
  }
  console.log('Opening views, private evidence, user content and widths passed.');
 }finally{await b.close();rmSync(tmp,{recursive:true,force:true})}
})().catch(e=>{console.error(e);process.exit(1)});
