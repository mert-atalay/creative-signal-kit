'use strict';
const $ = id => document.getElementById(id);
const data = JSON.parse($('snapshot').textContent);
const names = data.names;
const labels = {spend:'Spend', ctr:'Outbound CTR', q:'Qualified inquiries', cpq:'Cost / qualified', imp:'Impressions', clicks:'Outbound clicks', cpc:'Cost / click', leads:'Inquiries', cpl:'Cost / inquiry'};
const by = (value='')=> value.replaceAll('_',' ').replace(/^./,s=>s.toUpperCase());
const tagLabel=(axis,value)=>Object.hasOwn(data.design.labels[axis]||{},value)?data.design.labels[axis][value]:by(value);
const uniq = xs=>[...new Set(xs)];
const desc = ['spend','ctr','q','cpq'];
const rates = new Set(['cpq','cpc','cpl']);
const el=(tag,cls,...children)=>{const a=document.createElement(tag);a.className=cls;a.append(...children);return a};
const btn=(title,action,cls='')=>{const b=el('button',cls,title);b.onclick=action;return b};
const control=(item,press)=>item.setAttribute('aria-pressed',String(press));
const date=x=>new Date(x+'T00:00:00Z');
const pretty=x=>date(x).toLocaleDateString('en-US',{timeZone:'UTC',month:'short',day:'numeric',year:'numeric'});
const move=(s,d)=>new Date(date(s).getTime()+d*86400000).toISOString().slice(0,10);
let mode='creatives', metric=data.preferences?.sort || 'ctr', selected=[], currency, scope, dates, previous, rows;
let pattern=null, visibleKeys=[];
const number=(n,k)=>n.toLocaleString('en-US',{maximumFractionDigits:k,minimumFractionDigits:k});
const fmt=(m,n)=>n==null?'—':m==='ctr'?number(n,2)+'%':m==='spend'||rates.has(m)?currency+' '+number(n,m==='spend'&&n>=1000?0:2):number(n,0);
const ratio=(a,b)=>b&&a!=null?a/b:null;
function totals(v) {
 const sum=j=>!v.length||v.some(r=>r[j]==null)?null:v.reduce((s,x)=>s+Number(x[j]),0);
 const spend=sum(1),imp=sum(2),clicks=sum(3),leads=sum(4),q=sum(5);
 return {spend,imp,clicks,leads,q,ctr:imp?100*clicks/imp:null,cpq:ratio(spend,q),cpc:ratio(spend,clicks),cpl:ratio(spend,leads)};
}
function indices(end,n){return Array.from({length:n},(_,i)=>move(end,i+1-n))}
function series(list){
 const now=[],old=[],daily=new Map();
 let paired=!!previous.length && list.length>0;
 for (const item of list) {
  let base=null;
  for(const d of dates.concat(previous)){
   const row=item.days.get(d);
   if(!row){paired=false;continue}
   const panel=row[6].join('.');
   if(base!=null&&panel!==base)paired=false;
   base=panel;
   if(d<dates[0])old.push(row);
   else {
    now.push(row);if(!daily.has(d))daily.set(d,[]);daily.get(d).push(row);
   }
  }
 }
 return {now:totals(now),old:paired?totals(old):null,days:dates.map(d=>totals(daily.get(d)||[])),count:now.length}
}
function delta(s,m){
 const a=s.now[m], b=s.old?.[m];
 if(a==null||b==null||(!b && m!=='ctr'))return el('span','faint','No comparable period');
 const change=m==='ctr'?a-b:100*(a-b)/b;
 const cls=Math.abs(change)<0.005||m==='spend'?'':(rates.has(m)?change<0:change>0)?' good':' bad';
 const out=el('span','delta'+cls,(change>0?'↗ +':change<0?'↘ −':'→ ')+number(Math.abs(change),m==='ctr'?2:1)+(m==='ctr'?' pp':'%'));
 out.title='Previous '+fmt(m,b)+' · '+pretty(previous[0])+' – '+pretty(previous.at(-1));
 return out;
}
function spark(s,m){
 const vals=s.days.map(x=>x[m]),ok=vals.filter(x=>x!=null);
 if(ok.length<2)return el('span','faint','Limited data');
 const low=Math.min(...ok), high=Math.max(...ok);
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
 const points=vals.map((y,i)=>y==null?null:[3+134*i/(vals.length-1),high===low?20:36-32*(y-low)/(high-low)]);
 svg.setAttribute('viewBox','0 0 140 40');svg.setAttribute('preserveAspectRatio','none');svg.setAttribute('class','line');
 svg.setAttribute('role','img');svg.setAttribute('aria-label',labels[m]+' daily range '+fmt(m,low)+' to '+fmt(m,high));
 const path=document.createElementNS(svg.namespaceURI,'path');
 path.setAttribute('d',points.map((v,i)=>v?(points[i-1]?'L':'M')+v.join(','):'').join(' '));
 for(const [k,v] of Object.entries({stroke:'currentColor','stroke-width':2.6,fill:'none','stroke-linejoin':'round','stroke-linecap':'round','vector-effect':'non-scaling-stroke'}))path.setAttribute(k,v);
 svg.append(path);
 for(const [i,v] of points.entries())if(v&&(i===points.length-1||(!points[i-1]&&!points[i+1]))){
  const circle=document.createElementNS(svg.namespaceURI,'circle');
  circle.setAttribute('cx',v[0]);circle.setAttribute('cy',v[1]);circle.setAttribute('r',3);circle.setAttribute('fill','currentColor');svg.append(circle)
 }
 return svg
}
function values(s,keys){
 const line=el('div','mini');
 for(const k of keys)line.append(el('div','',el('span','',labels[k]),el('strong','',fmt(k,s.now[k]))));
 return line
}
function headline(s,m){
 return el('div','',el('small','',labels[m]),el('div','value',fmt(m,s.now[m])),delta(s,m));
}
function tags(u){
 return el('div','tags',...['angle','hook_tactic','headline_tactic'].filter(k=>u.tags[k]&&!['unclear','inapplicable'].includes(u.tags[k])&&!(k==='headline_tactic'&&u.tags.hook_tactic===u.tags.headline_tactic)).map((k,i)=>{
  const a=el('span','tag'+(i===0?' primary':''),(k==='angle'?'':(k==='hook_tactic'?'Hook · ':'Title · '))+by(u.tags[k]));a.title=by(k);return a
 }))
}
function photo(src,alt){
 const im=el('img','');im.alt=alt;im.src='data:image/jpeg;base64,'+src;return im
}
function compareState(){
 $('compare').disabled=selected.length!==2;
 $('compare').textContent=selected.length>2?'Pick 2 to compare':'Compare ('+selected.length+'/2)';
 $('edit-selection').disabled=!selected.length;
 $('edit-selection').textContent=selected.length?'Edit drafts ('+selected.length+')':'Edit drafts';
 $('select-visible').disabled=!visibleKeys.length;
 $('select-visible').textContent=selected.length&&selected.length===visibleKeys.length?'Clear selection':'Select all';
}
function setVisible(items){
 visibleKeys=items.map(i=>i.key);
 selected=selected.filter(k=>visibleKeys.includes(k));
 compareState();
}
function watch(item){
 const {now:n,old:o}=item.series;
 return item.unit.status==='active' && o && [n,o].every(s=>s.imp>=1000 && s.q>=10 && s.cpq>0 && s.ctr>0)
   && n.ctr<=o.ctr*0.8 && n.cpq>=o.cpq*1.2;
}
function card(item,i){
 const u=item.unit,s=item.series,article=el('article','card');
 const pic=el('div','picture',u.covers[0]?photo(u.covers[0],u.headline):el('span','muted','No verified cover'));
 pic.append(el('span','stamp','#'+String(i+1).padStart(2,'0')),el('span','type',by(u.format)+(u.parts>1?' · '+u.parts+' cards':'')));
 if (watch(item)) pic.append(el('span','watch','Review trend'));
 const checked=selected.includes(item.key);
 const pick=btn(checked?'✓':'+',()=>{
  if(checked)selected=selected.filter(k=>k!==item.key);
  else selected=[...selected,item.key];
  draw();
  const buttons=document.querySelectorAll('.pick');buttons[i]?.focus({preventScroll:true})
 },'pick');
 pick.setAttribute('aria-label','Select '+u.headline);control(pick,checked);
 article.classList.toggle('selected',checked);
 const info=el('div','cardbody',el('div','spread',el('span','cap muted',by(u.location)),el('span','muted',by(u.status))),btn(u.headline,()=>inspect([item]),'cardtitle'),tags(u));
 const secondary=uniq(['spend','ctr','q','cpq','clicks','imp']).filter(k=>k!==metric&&s.now[k]!=null);
 info.append(el('div','compareline',headline(s,metric),spark(s,metric)),values(s,secondary.slice(0,3)));
 article.append(pic,pick,info);return article
}
function table(entries,field){
 const t=el('table',''), keys=uniq([metric,'spend','imp','ctr','clicks','leads','q','cpq']);
 t.append(el('thead','',el('tr','',...[by(field),'Daily trend','Change',...keys.map(k=>labels[k])].map(label=>el('th','',label)))));
 const body=el('tbody','');
 for(const {label,s,click,pressed} of entries){
  const cell=el('td','',click?btn(label,click):label);
  if(pressed!==undefined)control(cell.firstChild,pressed);
  body.append(el('tr','',cell,el('td','',spark(s,metric)),el('td','',delta(s,metric)),...keys.map(k=>el('td','',fmt(k,s.now[k])))))
 }
 t.append(body);return el('div','scroll',t)
}
function describe(item,compact){
 const u=item.unit,s=item.series;
 const a=el('section',''),b=el('section','');
 if (watch(item)) a.append(el('p','tag','Review trend · In two complete windows, outbound CTR fell at least 20% and cost per qualified inquiry rose at least 20%. Inspect audience mix and the destination before replacing the creative. This cannot establish fatigue.'));
 a.dataset.revision=item.key;
 const covers=u.covers.filter(Boolean);
 if(covers.length){
  const im=photo(covers[0],u.headline);im.className='photo';a.append(im);
  if(covers.length>1)a.append(el('div','row',...u.covers.map((source,i)=>{
   const button=btn('Card '+(i+1),()=>{im.src='data:image/jpeg;base64,'+source},'control');button.disabled=!source;return button
  })))
 }else a.append(note('No verified preview in this export.'));
 a.append(el('h3','',u.headline),el('p','',u.copy),note(u.cta+' · '+by(u.location)+' · '+by(u.format)));
 b.append(note('Revision · '+item.key+'   /   '+by(u.placement)),headline(s,metric),spark(s,metric),values(s,['spend','imp','ctr']),values(s,['clicks','leads','q']),values(s,['cpc','cpl','cpq']));
 const source=el('details','',el('summary','','Daily results'));
 for(const [i,d] of dates.entries())source.append(el('div','spread',pretty(d),fmt(metric,s.days[i][metric])));
 b.append(source,el('h3','','Creative signals'));
 for(const [k,v] of Object.entries(u.tags))if(!['unclear','inapplicable'].includes(v)){
  const d=el('details','',el('summary','',by(k)+' · '+tagLabel(k,v)));
  for(const n of u.notes[k]||[])d.append(note(n));
  b.append(d)
 }
 if(compact){a.append(b);return [a]}
 return [a,b]
}
const note=s=>el('p','muted',s);
function inspect(items){
 $('name').textContent=items.length===2?'Side-by-side · '+labels[metric]:'Creative details';
 $('detail').replaceChildren(...items.flatMap(x=>describe(x,items.length>1)));
 $('dialog').showModal();$('dialog').scrollTop=0
}
function order(a,b){
 const x=a.now[metric],y=b.now[metric];
 return x==null?(y==null?0:1):y==null?-1:rates.has(metric)?x-y:y-x
}
function draw(){
 const scopeRows=rows.filter(i=>(!$('location').value||i.unit.location===$('location').value)&&(!$('format').value||i.unit.format===$('format').value));
 const items=scopeRows.filter(u=>u.series.count).sort((a,b)=>order(a.series,b.series));
 const total=series(scopeRows.filter(u=>u.series.count||previous.some(d=>u.days.has(d))));
 if(mode!=='patterns'||!items.length)setVisible(items);
 const context=items.length+(items.length===1?' creative · ':' creatives · ')+pretty(dates[0])+' – '+pretty(dates.at(-1))+' · '+currency;
 $('caption').textContent=context+(data.preferences?' · Primary metric: '+labels[data.preferences.sort]+(total.now[data.preferences.sort]==null?' (unavailable)':''):'');
 $('kpis').replaceChildren();
 const baseKpis=total.now.q==null?['spend','ctr','clicks','cpc']:desc;
 const chosen=data.preferences?.sort;
 const showKpis=chosen&&!baseKpis.includes(chosen)?[chosen,...baseKpis.slice(0,3)]:baseKpis;
 for(const m of showKpis){
  const b=btn(el('small','',labels[m]),()=>{$('sort').value=m;metric=m;draw()},'kpi');
  const change=delta(total,m);
  b.append(el('div','spread',el('span','big',fmt(m,total.now[m])),spark(total,m)),change);
  if(change.classList.contains('delta'))b.append(el('span','muted','  vs prior '+dates.length+' days'));
  control(b,metric===m);$('kpis').append(b)
 }
 $('group').hidden=mode!=='patterns';
 const dest=$('results');dest.replaceChildren();
 if(!items.length){dest.append(el('p','empty','No mapped creative delivery for these filters.'));return}
 if(mode==='creatives')dest.append(el('div','grid',...items.map(card)));
 if(mode==='table')dest.append(el('div','box',table(items.map(i=>({label:i.unit.headline,s:i.series,click:()=>inspect([i])})),'creative')));
 if(mode==='patterns'){
  const key=$('group').value,groups=new Map();
  for(const i of scopeRows){
   const dim={revision_id:i.key,location_id:i.unit.location,concept_id:i.unit.concept,execution_id:i.unit.execution,placement:i.unit.placement,format:i.unit.format};
   const value=Object.hasOwn(dim,key)?dim[key]:(i.unit.tags[key]||'unclear');
   if(!groups.has(value))groups.set(value,[]);groups.get(value).push(i)
  }
  const entries=Array.from(groups,([k,list])=>({
   label:tagLabel(key,k)+' ('+list.filter(u=>u.series.count).length+')',
   s:series(list),pressed:pattern===k,click:()=>{
    pattern=k;draw();
    dest.querySelector('td button[aria-pressed=true]')?.focus({preventScroll:true})
   }
  })).filter(e=>e.s.count).sort((x,y)=>order(x.s,y.s));
  const subset=items.filter(i=>groups.get(pattern)?.includes(i));
  if(!subset.length)pattern=null;
  setVisible(subset);
  const instruction=pattern===null?'Select a row label to see its creatives.':'Select all applies only to the '+subset.length+' displayed creative'+(subset.length===1?'':'s')+'.';
  const area=el('div','box',el('h2','',by(key)),note('Each revision contributes to one row. '+instruction));
  area.append(table(entries,key));dest.append(area,el('div','grid',...subset.map(card)))
 }
}
function refresh(){
 scope=data.scopes[Number($('account').value)];currency=scope.currency;
 const days=Object.values(scope.series).flat().map(r=>r[0]).sort();
 const end=days.at(-1), range=Number($('range').value);
 dates=indices(end,range||Math.round((date(end)-date(days[0]))/86400000)+1);
 previous=range?indices(move(dates[0],-1),range):[];
 rows=Object.entries(scope.series).filter(([k])=>k).map(([key,v])=>({unit:names[key],key,days:new Map(v.map(row=>[row[0],row]))}));
 for(const r of rows)r.series=series([r]);
 const missed=(scope.series['']||[]).filter(r=>dates.includes(r[0]));
 $('notice').hidden=!missed.length;
 $('notice').textContent=missed.length+' days include unassigned, draft or incomplete delivery excluded here. Excluded spend '+fmt('spend',totals(missed).spend)+'. See the full analysis for reconciliation.';
 $('foot').textContent='Source through '+scope.data_through+' · '+data.tz+' · '+scope.attribution+' · Status as of '+data.through.slice(0,10)+'. Trends use supplied days only. Change requires identical coverage in both windows. Lines use each series’ own scale. '+data.duplicates+' duplicate rows removed.';
 draw()
}
$('brand').textContent=data.brand;
$('mode').textContent=data.synthetic?'Synthetic demo':'Private export';
data.scopes.forEach((s,i)=>$('account').add(new Option([s.platform,s.account_ref,s.currency,s.objective,s.attribution,s.data_through].join(' · '),i)));
$('account').hidden=data.scopes.length===1;
for(const k of ['location','format'])for(const value of uniq(Object.values(names).map(u=>u[k])))$(k).add(new Option(by(value),value));
for(const k of uniq([...(data.preferences?.report_by||[]),'angle',...Object.values(names).flatMap(u=>Object.keys(u.tags))]))$('group').add(new Option(by(k),k));
for(const [k,label] of Object.entries(labels))$('sort').add(new Option(label,k));
$('sort').value=metric;
for (const button of document.querySelectorAll('nav button'))button.onclick=()=>{
 mode=button.dataset.mode;for(const b of document.querySelectorAll('nav button'))control(b,b===button);draw()
};
for(const id of ['account','range'])$(id).onchange=()=>{selected=[];if(id==='account'){pattern=null;$('location').value='';$('format').value=''} refresh()};
for(const id of ['location','format','group','sort'])$(id).onchange=()=>{if(id==='group')pattern=null;metric=$('sort').value;draw()};
$('select-visible').onclick=()=>{
 selected=selected.length===visibleKeys.length?[]:[...visibleKeys];draw()
};
$('compare').onclick=()=>inspect(selected.map(k=>rows.find(x=>x.key===k)));
$('close').onclick=()=>$('dialog').close();
refresh();

// The offline tour can open the two fictional controls or a copy of one.
// Use fixed example IDs only. Links cannot inject edits or trigger exports.
window.addEventListener('load', () => {
 const route=window.location.hash;
 if(!data.synthetic || !['#compare-example','#edit-example'].includes(route))return;
 const pair=['field','detail'].map(key=>rows.find(r=>r.key===key));
 if(!pair.every(r=>r?.unit.location==='northport' && r.series.count))return;
 $('location').value='northport';
 $('sort').value=metric='cpq';
 draw();
 if(route==='#compare-example')inspect(pair);
 else openStudio(['detail']);
},{once:true});
