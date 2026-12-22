"""A standalone observation form with only workspace identity and allowed choices."""

import json
from base64 import b64encode
from hashlib import sha256

from .watch import DEMO, watch_schema

_CSS = """
:root{--ink:#173b36;--dark:#0d332e;--muted:#506a62;--lime:#c0f578;--paper:#fffefa;--bg:#f5f5ef;--line:#d3ddd3;--teal:#0b7258}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.46 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;overflow-wrap:anywhere}
main,header>div{width:min(93%,1150px);margin:auto}
header{background:var(--dark);color:var(--paper)}
header>div,.spread,.word,.actions,.heading{display:flex;align-items:center;gap:11px;flex-wrap:wrap}
header>div,.spread,.heading{justify-content:space-between}
header>div{min-height:64px;padding:14px 0}
.word{font-size:19px;font-weight:660;letter-spacing:-.6px}.word svg{color:var(--lime)}
.badge,.step{font:650 11px/1.4 ui-monospace,monospace;letter-spacing:1px;text-transform:uppercase}
.badge{padding:4px 8px;border-radius:5px;background:var(--lime);color:var(--dark)}
.step{color:var(--teal)}
h1,h2,h3,p{margin:0}
main{padding:30px 0 42px}
h1{font:400 clamp(36px,4.4vw,52px)/1.09 Georgia,serif;letter-spacing:-1.8px;margin-bottom:9px}
h2{font-size:22px;letter-spacing:-.6px;margin-top:4px}h3{font-size:18px;letter-spacing:-.4px}
p,.hint{color:var(--muted)}.hint,footer{font-size:13px;margin-top:7px}
form{display:grid;grid-template-columns:minmax(310px,.76fr) minmax(0,1.36fr);gap:20px;align-items:start;margin:23px 0 12px}
.panel,.row{padding:21px;border:1px solid var(--line);border-radius:16px;background:var(--paper)}
.panel{margin-bottom:14px}.row{margin-top:12px}
.group{display:grid;gap:12px;grid-template-columns:repeat(2,minmax(0,1fr));margin-top:14px}
button,input,select,textarea{font:inherit;color:inherit;border-radius:8px;background:#fff;padding:9px 11px;border:1px solid #b7c9bf;min-width:0;max-width:100%}
input:not([type=checkbox]),select,textarea{display:block;margin-top:5px;font-size:15px;font-weight:400;width:100%}
textarea{min-height:68px;resize:vertical}select{cursor:pointer;text-overflow:ellipsis}
label,summary,button{font-size:14px;font-weight:600}
button,summary{cursor:pointer}button:hover,summary:hover{color:var(--teal)}
input:focus-visible,button:focus-visible,select:focus-visible,textarea:focus-visible,summary:focus-visible{outline:3px solid #b56a1c;outline-offset:3px}
.wide{grid-column:1/-1}label.tick{display:flex;align-items:start;gap:7px;margin:14px 0 4px}input[type=checkbox]{width:17px;height:17px;margin:1px 0;accent-color:var(--teal);flex-shrink:0}
#country{text-transform:uppercase}
.caption{display:block;font-weight:400;font-size:12px;color:var(--muted);margin-top:5px}
.tip{padding:16px 20px;border-radius:13px;background:#e4efdf;font-size:14px}
.tip p{margin-top:5px}
summary{margin-top:14px;padding-top:12px;border-top:1px solid var(--line)}
#save{background:var(--dark);color:var(--paper);border-color:var(--dark)}#save:hover{color:var(--lime)}
.actions{justify-content:space-between;margin-top:17px}
.remove{padding:5px 10px;font-size:13px}
#message{margin-top:12px;color:var(--teal);font-weight:600}
#message.error{color:#963a13}
button:disabled{cursor:default;opacity:.55}
footer{padding:15px 0;border-top:1px solid var(--line);color:var(--muted)}
[hidden]{display:none!important}
@media(max-width:850px){form{grid-template-columns:1fr;gap:18px}main{padding:19px 0}.panel,.row{padding:16px}.word{font-size:17px}}
@media(max-width:530px){.group{grid-template-columns:1fr;gap:10px}.heading{gap:4px}header>div{gap:6px}input:not([type=checkbox]),select,textarea{font-size:16px}.actions button{width:100%}.panel,.row{padding:14px}#add{order:1}}
"""

_JS = r"""
'use strict';
const get=id=>document.getElementById(id);
const config=JSON.parse(get('data').textContent);
const form=get('form'),rows=get('rows');
const human=s=>s.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase()).replace(/\b[Cc]ta\b/g,'CTA');
const utc=()=>new Date().toISOString().slice(0,10);
const sensitive=/(?:\p{C}|\p{Zl}|\p{Zp}|(?! )\p{Zs}|:\/\/|\S+@\S+|\bbearer\s+|-----BEGIN |\b(?:api[_ -]?key|token|secret|password)\s*[:=]|\b(?:sk-|ghp_|AIza|EAA)[\w-]{16,}|\b\d{12,}\b|www\.|(?:[+]?\d[(). -]*){9,}|[a-z0-9_-]+\.(?:com|org|net|io|co|ca|app|ai)\b)/iu;
function options(el,values,placeholder=''){
 if(placeholder)el.add(new Option(placeholder,''));
 for(const v of values)el.add(new Option(human(v),v));
}
function message(text,error=false){get('message').textContent=text;get('message').classList.toggle('error',error)}
function update(){
 const all=[...rows.children];
 all.forEach((row,i)=>{
  row.querySelector('h3').textContent='Ad '+(i+1);
  row.querySelector('.remove').disabled=all.length===1;
  row.querySelector('.remove').setAttribute('aria-label','Remove ad '+(i+1))
 });
 get('count').textContent=all.length+(all.length===1?' ad':' ads')+' · '+(get('complete').checked?'Complete scope':'Partial scope');
 get('add').disabled=all.length>=config.maxAds;
}
const control=(row,name)=>Array.from(row.querySelectorAll('[name]')).find(el=>el.name===name);
function append(sample=false){
 const row=get('entry').content.firstElementChild.cloneNode(true);
 for(const k of ['state','format','basis','destination'])options(control(row,k),config[k],k==='state'?'':k==='basis'?'Select evidence':'Skip');
 control(row,'state').value='unknown';
 const common=['messaging_theme','hook_tactic','mechanism','angle','proof_type'];
 for(const [k,values] of Object.entries(config.tags)){
  const label=document.createElement('label'),select=document.createElement('select');
  label.textContent=human(k);select.name='tag-'+k;
  options(select,values,'Skip');label.append(select);
  row.querySelector(common.includes(k)?'.primary':'.extra').append(label)
 }
 const tick=control(row,'annotate');
 tick.onchange=()=>{
  row.querySelector('.notes').hidden=!tick.checked;
  row.querySelectorAll('.notes input, .notes select, .notes textarea').forEach(el=>el.disabled=!tick.checked)
 };
 row.querySelector('.remove').onclick=()=>{
  row.remove();update();message('');control(rows.lastElementChild,'ad_alias').focus()
 };
 if(sample){
  const example={ad_alias:'commute-one',format:'static',basis:'creative',evidence_ref:'note-one',
   note:'A commuter holds a bag beside a bicycle. The opening asks what fits inside.',
   'tag-messaging_theme':'daily_carry','tag-hook_tactic':'question'};
  for(const [k,v] of Object.entries(example)){
   const field=control(row,k);
   if(field && (field.tagName!=='SELECT'||[...field.options].some(option=>option.value===v)))field.value=v;
  }
 }
 rows.append(row);update();
 if(!sample&&rows.children.length>1)control(row,'ad_alias').focus()
}
function reject(el,text){
 const more=el.closest('details');if(more)more.open=true;
 message(text,true);el.focus();throw new Error('invalid')
}
function checked(el,alias=false){
 const v=el.value.trim();
 if(alias&&v&&!/^[a-z][a-z0-9_-]{0,70}$/.test(v))reject(el,'Use a short alias starting with a lowercase letter. Use only a–z, 0–9, hyphens and underscores.');
 if(sensitive.test(v))reject(el,'Use plain text without contacts, links, long numbers or sensitive information.');
 return v
}
form.onsubmit=event=>{
 event.preventDefault();
 try{
  const day=get('day').value,code=get('country').value.trim().toUpperCase();
  if(day>utc()||!/^\d{4}-\d{2}-\d{2}$/.test(day))reject(get('day'),'Use a valid date through today in UTC.');
  if(!/^[A-Z]{2}$/.test(code))reject(get('country'),'Use a two-letter country code.');
  const capture={competitor:checked(get('competitor'),true),scope_key:checked(get('scope'),true),
   source:get('source').value,country:code,observed_on:day,complete:get('complete').checked,ads:[]};
  if(!capture.competitor||!capture.scope_key)reject(get('competitor'),'Supply both a competitor alias and filter key.');
  const seen=new Set();
  for(const row of rows.children){
   const field=k=>control(row,k);
   const ad={ad_alias:checked(field('ad_alias'),true),state:field('state').value};
   if(!ad.ad_alias||seen.has(ad.ad_alias))reject(field('ad_alias'),'Each ad needs a different alias for this observation.');
   seen.add(ad.ad_alias);
   if(field('annotate').checked){
    for(const k of ['family','product','format','destination','basis','note','evidence_ref']){
     const v=checked(field(k),['family','product','evidence_ref'].includes(k));
     if(v)ad[k]=v
    }
    if(!ad.note||!ad.evidence_ref||!ad.basis)reject(field('note'),'Add the evidence basis, reference alias and a brief observation.');
    const tags=Object.create(null);
    for(const k of Object.keys(config.tags)){const v=checked(field('tag-'+k));if(v)tags[k]=v}
    if(Object.keys(tags).length)ad.tags=tags
   }
   capture.ads.push(ad)
  }
  const packet={schema:'creative-signal/watch-v1',workspace_id:config.workspace,taxonomy:config.taxonomy,captures:[capture]};
  const url=URL.createObjectURL(new Blob([JSON.stringify(packet,null,2)+'\n'],{type:'application/json'}));
  const link=document.createElement('a');link.href=url;link.download='watch-'+day+'-'+capture.competitor+'-'+code+'-'+capture.scope_key+'.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
  message('Download prepared. Keep the file private and validate it with the watch command before using it.')
 }catch(err){if(err.message!=='invalid')message('Could not create the file. Check the fields and try again.',true)}
};
get('day').max=utc();get('day').value=utc();
get('mode').textContent=config.demo?'Fictional practice':'Private form';
get('setup').textContent=config.workspace+' · '+config.taxonomy;
options(get('source'),config.sources,config.demo?'':'Choose a source');
if(config.demo){
 get('competitor').value='demo-rival';get('country').value='US';get('scope').value='bags-en';
 get('day').value='2026-04-18';get('practice').hidden=false
}
get('add').onclick=()=>{append();message('')};
form.oninput=()=>{message('');update()};
append(config.demo);
"""

_PAGE = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'sha256-@css-hash@'; script-src 'sha256-@js-hash@'">
<title>Competitor capture · Creative Signal Kit</title>
<style>@css@</style></head>
<body>
<header><div><div class="word"><svg aria-hidden="true" width="32" height="23" viewBox="0 0 32 22"><path d="M2 10v2m5-7v12m6-16v20m6-17v14m6-11v8m5-5v2" stroke="currentColor" stroke-width="2.8" stroke-linecap="round"/></svg>Creative Signal Kit</div><span class="badge" id="mode"></span></div></header>
<main>
<div class="heading"><div><h1>Competitor capture</h1><p>Record what you observed. Keep one advertiser, source, filter and date per file.</p></div>
<span id="setup" class="step"></span></div>
<noscript>This local form needs JavaScript to build the download.</noscript>
<form id="form" autocomplete="off">
<div><section class="panel"><div class="step">01 / Collection</div><h2>What did you check?</h2>
<p id="practice" hidden class="hint">Fictional examples only. Generate a fresh form from your own workspace for real observations.</p>
<div class="group">
<label class="wide">Competitor alias<input id="competitor" required maxlength="71" placeholder="rival-a"><span class="caption">Use private aliases starting with a lowercase letter. Avoid names, URLs or account numbers.</span></label>
<label class="wide">Source<select id="source" required></select></label>
<label>Observed on<input id="day" type="date" required></label>
<label>Country code<input id="country" autocapitalize="characters" maxlength="2" placeholder="CA" required></label>
<label class="wide">Filter key<input id="scope" maxlength="71" required placeholder="commute-en"><span class="caption">Reuse this key for the same search settings. Change it when the language, status or filters change.</span></label></div>
<label class="tick"><input type="checkbox" id="complete">I checked every listing in this scope.</label>
<p class="hint">Leave unchecked for a partial sample or when coverage is uncertain.</p>
</section>
<div class="tip"><strong>Keep a source trail</strong><p>Use only material you may inspect. Keep the original reference in a private register. Write a short description in your own words. A sighting tells you nothing about spend or results.</p></div></div>
<section><div class="spread"><div><div class="step">02 / Observations</div><h2>Which ads appeared?</h2></div><strong id="count" aria-live="polite"></strong></div>
<div id="rows"></div>
<div class="actions"><button type="button" id="add">+ Add another ad</button><button type="submit" id="save">Download snapshot ↓</button></div>
<p id="message" role="status"></p><p class="hint">Nothing is uploaded or saved to the browser by this form. Download your file before you close the tab. Keep one final snapshot per scope and day.</p>
</section></form>
<footer>Next, use the watch command from the full kit to compare dated snapshots. Your team owns rights checks and any decision to act.</footer>
</main>
<template id="entry">
<section class="row">
<div class="spread"><h3>Ad</h3><button type="button" class="remove">Remove</button></div>
<div class="group"><label>Ad alias<input name="ad_alias" required maxlength="71" placeholder="demo-one"><span class="caption">Reuse this alias if the same ad reappears.</span></label><label>Listing status<select name="state"></select><span class="caption">Keep Unknown unless the source states it.</span></label></div>
<label class="tick"><input type="checkbox" name="annotate" checked>Include an observation and optional tags</label>
<div class="notes">
<div class="group"><label>Evidence basis<select name="basis" required></select></label>
<label>Reference alias<input name="evidence_ref" required maxlength="71" placeholder="note-one"></label>
<label class="wide">What did you observe?<textarea name="note" required maxlength="240" rows="2" placeholder="Describe the scene or opening in one sentence."></textarea><span class="caption">Up to 240 characters. Leave out names, contact details and original copy.</span></label></div>
<div class="spread"><p class="hint">Tag only what you can support. Skip anything you cannot see.</p></div>
<div class="group primary"><label>Format<select name="format"></select></label></div>
<details><summary>Product, family and destination</summary><div class="group">
<label>Product alias<input name="product" maxlength="71" placeholder="commuter-bag"></label><label>Creative family alias<input name="family" maxlength="71" placeholder="zipper-repair"></label><label class="wide">Destination type<select name="destination"></select></label></div></details>
<details><summary>Other creative labels</summary><div class="group extra"></div></details>
</div></section>
</template>
<script type="application/json" id="data">@data@</script>
<script>@js@</script></body></html>"""


def _digest(body):
    return b64encode(sha256(body.encode("utf8")).digest()).decode("ascii")


def render_capture(brand, tax):
    """Render only the bounded manual-source choices in the watch contract."""
    spec = watch_schema(brand, tax)["properties"]
    capture = spec["captures"]["items"]["properties"]
    ad = capture["ads"]["items"]["properties"]
    sources = capture["source"]["enum"]
    demo = brand["workspace_id"] == "demo"
    payload = {
        "workspace": spec["workspace_id"]["const"],
        "taxonomy": spec["taxonomy"]["const"],
        "demo": demo,
        "sources": [value for value in sources if (value == DEMO) == demo],
        "maxAds": capture["ads"]["maxItems"],
        "tags": {name: item["enum"] for name, item in ad["tags"]["properties"].items()},
        **{
            name: ad[name]["enum"]
            for name in ("format", "state", "destination", "basis")
        },
    }
    content = (
        json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    return (
        _PAGE.replace("@css-hash@", _digest(_CSS))
        .replace("@js-hash@", _digest(_JS))
        .replace("@css@", _CSS)
        .replace("@js@", _JS)
        .replace("@data@", content)
    )
