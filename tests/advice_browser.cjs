// Verify local editor guidance using a temporary synthetic board.
const {chromium}=require('playwright');
const {execFileSync}=require('node:child_process');
const {mkdtempSync,rmSync,readFileSync}=require('node:fs');
const {join,resolve}=require('node:path');
const {tmpdir}=require('node:os');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const folder=mkdtempSync(join(tmpdir(),'advice-test-'));
const root=resolve(__dirname,'..');
const file=join(folder,'board.html');
const generate=`
from pathlib import Path
import sys
from src.creative_signal.contracts import ROOT,read
from src.creative_signal.board import board
base=ROOT/'examples/board'
brand=read(ROOT/'config/brand.example.json')
tax=read(ROOT/'config/taxonomy.json')
advice={'field':dict(status='ready',as_of='2026-05-02',summary=['Private example line.']),
        'detail':dict(status='review',as_of='2026-05-03',summary=['Private reviewer warning.'])}
html=board(brand,tax,read(base/'batch.json'),base/'delivery.csv',advice=advice,editor=True)
Path(sys.argv[1]).write_text(html,encoding='utf8')
`;
(async()=>{
 const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL||undefined});
 try{
  execFileSync(process.env.PYTHON||'python',['-c',generate,file],{cwd:root});
  for(const width of [1366,390]){
   const p=await browser.newPage({viewport:{width,height:820},offline:true,acceptDownloads:true});
   p.setDefaultTimeout(6500);
   const errors=[];
   p.on('pageerror',e=>errors.push(e.message));
   p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Unexpected request')});
   await p.goto(pathToFileURL(file).href+'#compare-example');
   await p.click('#quick-edit');
   const panel=p.locator('#draft-memory');
   await panel.locator('summary').click();
   assert.match(await panel.innerText(),/2026-05-02[\s\S]*Private example/);
   await p.selectOption('#current-draft','1');
   await panel.locator('summary').click();
   assert.match(await panel.innerText(),/Review before reuse[\s\S]*Private reviewer/);
   assert.equal(await p.evaluate(()=>document.querySelector('#fields').scrollWidth-document.querySelector('#fields').clientWidth),0);
   await p.selectOption('#edit-placement','vertical');
   assert.ok(await panel.isHidden());
   await p.click('#undo-edit');
   assert.ok(await panel.isVisible());
   await p.selectOption('#edit-location','lakeside');
   assert.ok(await panel.isHidden());
   await p.click('#reset-edit');
   assert.ok(await panel.isVisible());
   const download=p.waitForEvent('download');await p.click('#export-design');
   const text=readFileSync(await (await download).path(),'utf8');
   assert.doesNotMatch(text,/Private example|Private reviewer|advice|2026-05-0[23]/);
   assert.deepEqual(errors,[]);
   await p.close();
  }
  console.log('Scoped editor guidance, changes and export privacy passed.');
 }finally{await browser.close();rmSync(folder,{recursive:true,force:true})}
})().catch(err=>{console.error(err);process.exitCode=1})
