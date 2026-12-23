// Exercise the local Ads Manager export, manual mapping and the actual CLI contract.
const {chromium} = require('playwright');
const {execFileSync} = require('node:child_process');
const assert = require('node:assert/strict');
const {mkdtempSync, readFileSync, rmSync, writeFileSync} = require('node:fs');
const {tmpdir} = require('node:os');
const {resolve, join} = require('node:path');
const {pathToFileURL} = require('node:url');
const {createHash} = require('node:crypto');

const root = resolve(__dirname, '..');
const input = resolve(process.env.DEMO_ROOT || join(root, 'examples'), 'import.html');
const csvFile = (text) => ({name:'test.csv',mimeType:'text/csv',buffer:Buffer.from(text)});
const row = '100000000000000001,2026-04-20,2026-04-20,20.123456,12000,122,0,';
const header = 'Ad ID,Reporting starts,Reporting ends,Amount spent (USD),Impressions,Outbound clicks,Inquiries,Qualified inquiries';
const python = (...args) => execFileSync(process.env.PYTHON || 'python',args,{cwd:root,encoding:'utf8'});

async function save(page,button,expected) {
  const ready = page.waitForEvent('download', {timeout: 15000});
  await page.click(button);
  const file = await ready;
  assert.equal(file.suggestedFilename(),expected);
  return readFileSync(await file.path(),'utf8');
}
async function next(page,error = null) {
  await page.click('#next');
  await page.waitForFunction(()=>!document.getElementById('status').textContent.includes('Checking files'));
  const message = await page.innerText('#alert');
  if(error)assert.match(message,error);
  else assert.equal(message,'');
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
}
async function readExport(page) {
  await page.check('#confirmed');
  return save(page,'#next','delivery.csv');
}
async function setScope(page){
  for(const [key,value] of Object.entries({
    workspace_id:'demo',platform:'meta',account_ref:'west',timezone:'America/Vancouver',
    attribution:'web-7',data_through:'2026-04-22',currency:'USD'
  })) if(await page.isEnabled('#'+key))await page.fill('#'+key,value);
  await page.selectOption('#objective','consideration');
}
async function sample(page,folder) {
  assert.match(await save(page,'#blank','daily-template.csv'),/^Ad ID,Day,Spend,.*\r\n$/);
  assert.equal((await save(page,'#example','sample-ads.csv')).trim().split('\n').length,15);
  await next(page,/Choose a nonempty/);
  await page.click('#switch');
  await next(page);
  assert.equal(await page.inputValue('#currency'),'USD');
  assert.ok(await page.isDisabled('#workspace_id'));
  await next(page);
  await next(page);
  await next(page,/confirm before/);
  assert.match(await page.innerText('#totals'),/USD 599\.94/);
  const csv=await readExport(page);
  assert.ok(!csv.includes('demo-one'));
  const board=join(folder,'test-board.html');
  const path=join(folder,'daily.csv');
  writeFileSync(path,csv);
  python('kit.py','board','examples/board/batch.json',path,'--output',board);
  const source=readFileSync(join(root,'examples/board/delivery.csv'),'utf8').trim().split(/\r?\n/);
  const expected=source.filter(value=>/,2026-04-2[0-6],(field|detail),/.test(value));
  assert.equal(expected.length,14);
  assert.deepEqual(csv.trim().split('\r\n'),[source[0]+',timezone',...expected.map(value=>value+',UTC')]);
  await page.click('#switch');
  assert.equal(await page.inputValue('#workspace_id'),'');
  assert.equal(await page.innerText('#preview'),'');
}
async function manual(page,folder){
  // BOM, UTF-8, quoted commas, doubled quotes, embedded newline, ignored markup, large IDs.
  const body=['\ufeffCode,When,Investment,Views,Exits,Description,Link clicks',
    '100000000000000001,2026-04-20,1.222224,123,5,"hello, ""world""\nline two",8',
    '100000000000000002,2026-04-20,2.9,101,2,<img src=x>,4'].join('\r\n');
  await page.setInputFiles('#csv',csvFile(body));
  await page.setInputFiles('#batch',join(root,'examples/board/batch.json'));
  await next(page);
  assert.equal(await page.inputValue('#workspace_id'),'demo');
  assert.ok(await page.isDisabled('#workspace_id'));
  await setScope(page);
  await next(page,/source ad ID/i);
  for(const [i,key] of ['source','day','spend','impressions','outbound_clicks'].entries())
    await page.selectOption('#col-'+key,String(i));
  await page.selectOption('#col-outbound_clicks','3');
  await next(page,/only be used once/);
  await page.selectOption('#col-outbound_clicks','6');
  await next(page,/outbound clicks/);
  await page.selectOption('#col-outbound_clicks','4');
  await next(page);
  await page.fill('#alias-0','100000000000000001');
  await next(page,/^Use a nickname that starts with a small letter, such as west-run-a\.$/);
  await page.fill('#alias-0','launch-a');
  await page.fill('#version-0','unknown-id');
  await next(page,/this batch/);
  await page.fill('#version-0','field');
  await page.fill('#alias-1','launch-a');
  await next(page,/^Give each ad its own nickname\.$/);
  await page.fill('#alias-1','launch-b');
  await next(page,/mark this version unknown/);
  await page.locator('#uses input[type=checkbox]').nth(1).check();
  await next(page);
  assert.match(await page.innerText('#totals'),/USD 4\.122224/);
  assert.match(await page.innerText('#totals'),/Unknown/);
  assert.match(await page.innerText('#exclusions'),/USD 2\.90/);
  await page.check('#confirmed');
  await page.click('#back');
  await page.fill('#alias-1','unlinked');
  await next(page);
  assert.ok(!await page.isChecked('#confirmed'));
  const csv=await readExport(page);
  assert.ok(!/10000000|hello|img|launch-b/.test(csv));
  assert.ok(csv.includes('unlinked,2026-04-20,,USD,consideration,web-7,2026-04-22,2.9,101,2,,,America/Vancouver'));
  const path=join(folder,'custom.csv');
  writeFileSync(path,csv);
  python('-c',[
    'from pathlib import Path',
    'import sys',
    'from src.creative_signal.metrics import _read, _totals',
    'rows,dups,zone=_read(Path(sys.argv[1]),"demo")',
    'assert len(rows)==2 and dups==0 and zone=="America/Vancouver"',
    'assert _totals(rows)["spend"]=="4.122224" and _totals(rows)["inquiries"] is None'
  ].join('\n'),path);
}
async function firstAd(page,folder) {
  // Feed a fresh draft the same way a user would. Receiving a preview never confirms it.
  const review=join(folder,'first-review');
  python('kit.py','first-ad','examples/board/art/frame-0.webp','--brief',
    'examples/board/first-ad.json','--preview','--output',review);
  const batch=join(review,'draft.json');
  await page.setInputFiles('#batch',batch);
  await page.setInputFiles('#csv',csvFile(header+',Objective\n'+row+',OUTCOME_TRAFFIC'));
  await next(page);
  assert.equal(await page.inputValue('#platform'),'meta');
  assert.equal(await page.inputValue('#objective'),'');
  await setScope(page);
  await next(page);
  await page.fill('#alias-0','demo-run');
  await page.fill('#version-0','field');
  await next(page);
  assert.match(await page.innerText('#next-step'),/kit.py match/);
  const fresh=join(folder,'new.csv');
  writeFileSync(fresh,await readExport(page));
  const receipt=JSON.parse(python('kit.py','match',batch,fresh,'--status','archived',
    '--output',join(folder,'unconfirmed')));
  assert.equal(receipt.matched_rows,1);
  assert.equal(receipt.excluded_rows,0);
  assert.equal(receipt.matched_spend,'20.123456');
  assert.equal(receipt.saved,false);
}
async function campaigns(page) {
  const body = ["Ad ID,Day,Amount spent (USD),Impressions,Outbound clicks,Campaign ID,Ad set ID",
      "110,2026-04-20,1.25,120,8,900,9001","120,2026-04-20,3,90,4,901,9002"].join("\n");
  await page.setInputFiles('#csv',csvFile(body));
  await next(page);await setScope(page);await next(page);
  for(const i of [0,1]){
    await page.fill('#alias-'+i,'use-'+i);
    await page.fill('#version-'+i,i?'detail':'field');
    await page.fill('#campaign_id-'+i,'spring');
    await page.fill('#adset_id-'+i,'local');
    await page.fill('#comparison_group-'+i,'new');
  }
  await next(page,/distinct aliases/i);
  await page.fill('#campaign_id-1','summer');
  await next(page);
  const output=await readExport(page);
  assert.match(output,/campaign_id,adset_id,comparison_group/);
  assert.match(output,/spring,local,new/);
  assert.match(output,/summer,local,new/);
  assert.ok(!output.includes('9001') && !output.includes('9002'));
}
async function validation(page) {
  for(const [text,message] of [
    [header+'\n'+row+',bad',/number of fields/],
    [header+'\n"oops',/incomplete/],
    [header.replace('Ad ID','Impressions')+'\n'+row,/distinct/],
    [header+',Email\n'+row+',ignored',/private/],
    [header+',Account ID\n'+row+',one\n'+row+',two',/one account/],
  ]) {
    await page.setInputFiles('#csv',csvFile(text));
    await next(page,message);
  }
  for(const [value,message] of [
    [row+'\n'+row,/twice/],[row.replace('2026-04-20','04\/20\/26'),/valid day/],
    [row.replace('2026-04-20','2026-04-19'),/reporting start/],
    [row.replace('2026-04-20','2026-02-30'),/valid day/],
    [row.replace('20.123456','"1,000.00"'),/spend/],
    [row.replace('20.123456','-1.0'),/spend/],
    [row.replace('12000','0'),/require impressions/],
    [row.replace('12000','1.3'),/whole numbers/],
    // Meta leaves a cell empty when it has no number. Empty isn't zero.
    [row.replace(',122,',',,'),/^Record 2 has no outbound clicks\. Check that day in your ad account\. Type 0 only if it shows none\.$/],
    [row.replace('12000',''),/^Record 2 has no impressions\. /],[row.replace('20.123456',''),/^Record 2 has no spend\. /],
    [row+'2',/cannot exceed/],
    [row.replace('100000000000000001','Total'),/exact source ID/]
  ]) {
    await page.setInputFiles('#csv',csvFile(header+'\n'+value));
    await next(page); await setScope(page);
    await next(page,message); await page.click('#back');
  }
  await page.setInputFiles('#csv',csvFile(header+'\n'+row));
  await next(page); await setScope(page);
  await page.fill('#currency','EUR');
  await next(page,/spend column currency/);
  await page.fill('#currency','USD');
  await page.fill('#timezone','Nowhere');
  await next(page,/timezone/);
  await page.fill('#timezone','UTC');
  await next(page);
  await page.fill('#alias-0','spring');
  await page.fill('#version-0','field');
  await next(page);
  assert.match(await readExport(page),/,122,0,,UTC/);
}

(async () => {
  // Git can write Windows line ends. A browser reads them as one, and so does this.
  const html=readFileSync(input,'utf8').replaceAll('\r\n','\n');
  for(const tag of ['script','style']){
    const body=html.split('<'+tag+'>')[1].split('</'+tag+'>')[0];
    const digest=createHash('sha256').update(body).digest('base64');
    assert.ok(html.includes(tag+"-src 'sha256-"+digest+"'"));
  }
  const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL});
  try{
    for(const width of [1280,390]){
      const page=await browser.newPage({viewport:{width,height:850},offline:true});
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Unexpected network request');});
      page.setDefaultTimeout(5000);
      const folder=mkdtempSync(join(tmpdir(),'kit-import-'));
      try{
        await page.goto(pathToFileURL(input).href);
        await sample(page,folder);
        await manual(page,folder);
        await page.reload();await campaigns(page);
        if(width===1280){
          await page.reload();await validation(page);
          await page.reload();await firstAd(page,folder);
        }
        assert.deepEqual(errors,[]);
      }finally{rmSync(folder,{recursive:true,force:true});await page.close();}
    }
    console.log('Offline CSV mapping, private aliases, scope checks, downloads and CLI board passed.');
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
