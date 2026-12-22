"""Searchable offline field guide. It never reads a workspace or credentials."""

from base64 import b64encode
from hashlib import sha256
from html import escape

from .contracts import ROOT, read

_STYLE = """
:root{--dark:#0d332e;--ink:#173b36;--soft:#506c64;--sea:#10674e;--line:#d3ddd3;--lime:#c0f578;--paper:#fffefa;--bg:#f5f5ef}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.48 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;overflow-wrap:anywhere}
main,header>div{width:min(93%,1250px);margin:auto}
header{background:var(--dark);color:white}header>div,.word,.bar,.tabs,.head,.metrics,.label,.title{display:flex;align-items:center;gap:11px;flex-wrap:wrap}
header>div,.head,.bar,.label,.title{justify-content:space-between}
header>div{min-height:65px;padding:14px 0}
.word{font-weight:660;font-size:19px;letter-spacing:-.6px}.word svg{color:var(--lime)}
.badge,.eyebrow{font:600 12px/1.4 ui-monospace,monospace;text-transform:uppercase;letter-spacing:1px}
.badge{background:var(--lime);color:var(--dark);padding:4px 9px;border-radius:5px}.eyebrow{color:var(--sea)}
main{padding:30px 0 42px}h1,h2,h3,p,dl,dd{margin:0}h1{font:normal clamp(38px,4vw,53px)/1.1 Georgia,serif;letter-spacing:-1.8px}
.head p{color:var(--soft);margin-top:7px}.metrics{gap:20px} .metrics div{border-left:1px solid #c5d7c9;padding-left:16px;color:var(--soft);font-size:13px}
.metrics strong{display:block;font-size:26px;color:var(--ink);line-height:1.15}
.bar{margin:25px 0 10px;border-bottom:1px solid var(--line);padding-bottom:15px}
button,input,select{font:inherit;font-size:14px;padding:9px 12px;max-width:100%;min-width:0;color:inherit;border:1px solid #bbd0c0;background:var(--paper);border-radius:9px;cursor:pointer}
button{font-weight:600}input{flex:1 0 230px;cursor:text}.tabs{gap:3px;border-radius:12px;background:#e6eae2;padding:4px}
.tabs button{border:0;background:transparent}.tabs [aria-pressed=true]{background:var(--dark);color:white}
button:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #b56a1c;outline-offset:3px}
button:hover,summary:hover{color:var(--sea)}#reset{padding-inline:4px;border:0;background:none}
.small,footer{font-size:13px;color:var(--soft)}.layout{display:grid;grid-template-columns:265px minmax(0,1fr);gap:19px;margin:13px 0 20px}
#menu{max-height:72vh;overflow:auto;padding:4px}#menu button{display:flex;justify-content:space-between;text-align:left;gap:8px;width:100%;margin-bottom:4px;background:none;border-color:transparent}
#menu button[aria-pressed=true]{background:var(--paper);border-color:#afc8bc}#menu span{font-size:12px;align-self:center;color:var(--sea)}
article,#empty,details{border:1px solid var(--line);background:var(--paper);border-radius:15px;overflow:hidden}
.title{margin-bottom:6px}h2{font-size:23px;letter-spacing:-.45px}article>div{padding:17px 21px;background:#e3efe0}
article p{color:var(--soft);margin-top:5px;max-width:85ch}.label{align-items:baseline;justify-content:start;gap:4px 10px}code{font-size:12px;color:var(--sea)}
dl{display:grid;grid-template-columns:1fr 1fr}dl>div{padding:15px 21px;border-top:1px solid var(--line)}dl>div:nth-child(even){border-left:1px solid var(--line)}
dd{color:#385b51;margin-top:3px;font-size:14px}#empty,details{padding:14px 18px}details{margin-bottom:15px}summary{font-weight:650;cursor:pointer}li+li{margin-top:7px}
footer{padding:7px 0}#chooser{display:none}
[hidden]{display:none!important}
@media(max-width:900px){dl{grid-template-columns:1fr}dl>div:nth-child(even){border-left:none}.layout{grid-template-columns:225px minmax(0,1fr)}}
@media(max-width:720px){.layout{display:block}#menu{display:none}#chooser{display:block;width:100%;margin:0 0 12px}.bar{gap:8px;margin-top:17px}.tabs{width:100%}.tabs button{flex:auto;font-size:13px;padding:8px 6px}input{flex:1 1 155px}.metrics{width:100%;gap:11px;margin-top:5px}.metrics div{padding-left:9px;font-size:12px}.metrics strong{font-size:23px}.word{font-size:17px}main{padding-top:20px}h2{font-size:20px}article>div,dl>div{padding:13px 15px}header .badge{font-size:10px}}
"""

_SCRIPT = r"""
'use strict';
const get=id=>document.getElementById(id);
const list=Array.from(document.querySelectorAll('#fields article')).map(node=>({
 node, name:node.id.slice(2), group:node.dataset.group,
 header:node.querySelector('div').textContent,
 rows:Array.from(node.querySelectorAll('dl>div'))
}));
const normal=s=>s.toLocaleLowerCase().replaceAll('_',' ').replaceAll('-',' ');
let scope='all', current='hook_tactic';
function show(name){
 current=name;
 for(const x of list)x.node.hidden=x.name!==name;
 for(const b of get('menu').children)b.setAttribute('aria-pressed',String(b.value===name));
 get('chooser').value=name;
 if(name){
  const menu=get('menu'),picked=menu.querySelector('[aria-pressed=true]');
  const distance=picked.getBoundingClientRect().top-menu.getBoundingClientRect().top;
  if(distance<0||distance+picked.offsetHeight>menu.clientHeight)menu.scrollTop+=distance;
 }
}
function redraw(){
 const words=normal(get('search').value).trim().split(/\s+/).filter(Boolean);
 const menu=get('menu'),chooser=get('chooser');
 menu.replaceChildren();chooser.replaceChildren();
 const available=[];
 let count=0;
 for(const x of list){
  if(scope!=='all' && scope!==x.group && !(scope==='axes' && x.group==='brand'))continue;
  const hits=x.rows.filter(row=>{
   const s=normal(x.header+' '+x.name+' '+row.textContent);
   const match=words.every(w=>s.includes(w));
   row.hidden=!match;
   return match;
  });
  if(!hits.length)continue;
  available.push(x.name);
  const b=document.createElement('button'), n=document.createElement('span');
  b.value=x.name;b.textContent=x.node.dataset.title;
  const tally=x.group==='brand'?'Brand':String(hits.length);
  if(x.group!=='brand')count+=hits.length;
  n.textContent=tally;b.append(n);
  b.onclick=()=>show(x.name);menu.append(b);
  chooser.add(new Option(x.node.dataset.title+' · '+tally,x.name));
 }
 const length=available.length;
 get('count').textContent=length+' matching field'+(length===1?'':'s')+' · '+count+' built-in choice'+(count===1?'':'s');
 get('empty').hidden=!!length;
 get('chooser').disabled=!length;
 for(const button of document.querySelectorAll('[data-scope]'))button.setAttribute('aria-pressed',String(scope===button.dataset.scope));
 show(available.includes(current)?current:(available[0]||''));
}
get('chooser').onchange=e=>show(e.target.value);
get('search').oninput=redraw;
for(const b of document.querySelectorAll('[data-scope]'))b.onclick=()=>{scope=b.dataset.scope;redraw()};
get('reset').onclick=()=>{scope='all';current='hook_tactic';get('search').value='';redraw();get('search').focus()};
redraw();
"""


def _digest(text):
    return b64encode(sha256(text.encode("utf8")).digest()).decode("ascii")


def _title(key):
    return escape(key.replace("_", " ").capitalize().replace("Cta", "CTA"))


def _panel(field, spec, group):
    choices = spec["values"]
    if not choices:
        group = "brand"
    scope = {
        "axes": "Whole ad",
        "frames": "Card or interval",
        "brand": "Brand field · whole ad",
    }[group]
    items = "".join(
        f'<div><dt class="label"><strong>{_title(key)}</strong><code>{escape(key)}</code></dt>'
        f"<dd>{escape(value)}</dd></div>"
        for key, value in choices.items()
    )
    if not choices:
        source = {
            "need": "needs",
            "messaging_theme": "themes",
            "intended_audience": "audiences",
        }[field]
        items = f"<div><dt><strong>From your brand file</strong></dt><dd>Supply the IDs under <code>{source}</code> in your private setup. This guide never reads your brand data.</dd></div>"
    return (
        f'<article id="f-{escape(field)}" data-title="{_title(field)}" data-group="{group}">'
        f'<div><div class="title"><span class="eyebrow">{scope}</span><code>{escape(field)}</code></div>'
        f"<h2>{escape(spec['question'])}</h2><p>{escape(spec['rule'])}</p></div>"
        f"<dl>{items}</dl></article>"
    )


def render_labels():
    """Always render the supplied generic strategy guide, without brand configuration."""
    guide = read(ROOT / "config/strategy-guide.json")
    fields = [
        (key, spec, group)
        for group in ("axes", "frames")
        for key, spec in guide[group].items()
    ]
    fields.sort(key=lambda item: item[0] != "hook_tactic")
    count = sum(len(spec["values"]) for _, spec, _ in fields)
    rules = "".join(f"<li>{escape(rule)}</li>" for rule in guide["rules"])
    panels = "".join(_panel(*args) for args in fields)
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'sha256-{_digest(_STYLE)}'; script-src 'sha256-{_digest(_SCRIPT)}'">
<title>Label explorer · Creative Signal Kit</title><style>{_STYLE}</style></head>
<body><header><div><div class="word"><svg aria-hidden="true" width="32" height="23" viewBox="0 0 32 22"><path d="M2 10v2m5-7v12m6-16v20m6-17v14m6-11v8m5-5v2" stroke="currentColor" stroke-width="2.8" stroke-linecap="round"/></svg>Creative Signal Kit</div>
<span class="badge">{escape(guide["version"])} · Offline</span></div></header>
<main><div class="head"><div><h1>Label explorer</h1><p>Look up a label, check the rule and decide what the ad actually shows.</p></div>
<div class="metrics"><div><strong>{len(guide["axes"])}</strong>Ad fields</div><div><strong>{len(guide["frames"])}</strong>Visual fields</div><div><strong>{count}</strong>Built-in choices</div></div></div>
<div class="bar"><div class="tabs" role="group" aria-label="Field scope">
<button data-scope="all">All</button><button data-scope="axes">Whole ad</button><button data-scope="frames">Visual</button><button data-scope="brand">Brand</button></div>
<input id="search" type="search" aria-label="Search labels and definitions" placeholder="Try price comparison">
<button id="reset">Reset</button></div>
<div class="title small"><p id="count" role="status"></p>
<p><code>unclear</code> · Missing evidence &nbsp; <code>inapplicable</code> · Field cannot apply</p></div>
<div class="layout"><nav id="menu" aria-label="Choose a field"></nav>
<div><select id="chooser" aria-label="Choose a field"></select>
<div id="empty" hidden>Nothing matched. Try another phrase or reset the filters.</div><div id="fields">{panels}</div></div></div>
<details><summary>How to handle missing evidence and private labels</summary><ul>{rules}</ul></details>
<footer>Each choice belongs to one field. Brand fields use your private vocabulary. These independent labels describe creative content and cannot predict platform delivery.</footer></main>
<script>{_SCRIPT}</script></body></html>"""
