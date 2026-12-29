'use strict';
const $=id=>document.getElementById(id), data=JSON.parse($('snapshot').textContent), names=data.names;
const by=v=>String(v).replaceAll('_',' ').replace(/^./,c=>c.toUpperCase());
const uniq=xs=>Array.from(new Set(xs));
const el=(tag,cls,...children)=>{const node=document.createElement(tag);node.className=cls;node.append(...children);return node};
const note=s=>el('p','muted',s);
const label=(axis,val)=>Object.hasOwn(data.labels[axis]||{},val)?data.labels[axis][val]:by(val);
const btn=(s,f,cls='')=>{const b=el('button',cls,s);b.onclick=f;return b};
const chip=(s,cls='')=>el('span','chip '+cls,s);
const fold=(title,...children)=>el('details','',el('summary','',title),...children);
const image=(s,alt)=>{const img=el('img','');img.src='data:image/jpeg;base64,'+s;img.alt=alt;return img};
const download=(blob,name)=>{
 const link=el('a','');link.href=URL.createObjectURL(blob);link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000)
};
const keys=Object.keys(names);
let selected=[],shown=[],view='gallery';
function list(id,values,all,field){
 const control=$(id);control.replaceChildren();
 if(all)control.add(new Option(all,''));
 for(const v of values)control.add(new Option(label(field,v),v))
}
function value(u,k){return Object.hasOwn(u.tags,k)?u.tags[k]:Object.hasOwn(u.opening,k)?u.opening[k]:'unresolved'}
function tagOptions(){
 const k=$('axis').value;
 list('value',uniq(keys.map(id=>value(names[id],k))).sort(),'Any value',k)
}
function showTag(k,v){
 $('axis').value=k;tagOptions();$('value').value=v;draw();
 $('value').focus();
}
function toggle(id,b){
 selected=selected.includes(id)?selected.filter(x=>x!==id):[...selected,id];
 const checked=selected.includes(id);b.textContent=checked?'✓':'+';
 b.setAttribute('aria-pressed',String(checked));b.closest('article').classList.toggle('chosen',checked);sync()
}
function sync(){
 /* editor */
 $('edit-selection').disabled=!selected.length;
 $('edit-selection').textContent=selected.length?'Edit drafts ('+selected.length+')':'Edit drafts';
 /* end editor */
 $('export-tags').disabled=!shown.length;
 $('export-tags').textContent=selected.length?'Export selected ('+selected.length+')':'Export visible ('+shown.length+')';
 $('select-page').disabled=!shown.length;
 $('select-page').textContent=selected.length===shown.length&&shown.length?'Clear selection':'Select all';
}
function card(key){
 const u=names[key],isOn=selected.includes(key);
 const pic=btn('',()=>inspectAd(key),'pic');pic.setAttribute('aria-label','Inspect '+u.headline);
 pic.append(u.covers[0]?image(u.covers[0],u.headline):el('span','',u.format==='video'?'Video · inspect timeline':'No picture to show'));
 pic.append(el('span','stamp',by(u.format)+(u.parts>1?' · '+u.parts+' cards':'')));
 const tick=btn(isOn?'✓':'+',e=>toggle(key,e.currentTarget),'tick');tick.setAttribute('aria-pressed',String(isOn));tick.setAttribute('aria-label','Select '+u.headline);
 const tags=el('div','tagline');
 for(const k of ['messaging_theme','angle','hook_tactic']){
  const v=u.tags[k];if(!v||v==='none')continue;
  const b=btn(label(k,v),()=>showTag(k,v),'chip '+(k==='messaging_theme'?'key':''));
  b.title=by(k)+' · filter';tags.append(b)
 }
 if(!tags.children.length)tags.append(chip('No supported topic','warning'));
 const status=u.tag_status==='tagged'?by(u.observation.source)+' tags':by(u.tag_status);
 const top=el('div','spread',el('span','kicker',by(u.location)+' · '+by(u.status)),el('span',u.tag_status==='tagged'?'muted':'chip warning',status));
 const tail=u.comparisons[0]?.diagnosis;
 const openings=data.opening_coverage?.pairs.filter(v=>[v.left,v.right].includes(key))||[];
 const measured=openings.filter(row=>row.diversity.status==='assessed');
 const action=measured.length===1?measured[0].diversity.title:openings.length?('Review openings · '+measured.length+' / '+openings.length):tail?({shared_part:'Shared file',controlled_headline:'Headline test',controlled_visual:'Visual test',shared_opening:'Same opening',same_idea_signals:'Common angle'}[tail.pattern]||'Compare ads')+' · '+u.eligible_peers+' eligible':u.observation?'Check evidence':'How to tag this ad';
 return el('article','card'+(isOn?' chosen':''),pic,tick,el('div','pad',top,btn(u.headline,()=>inspectAd(key),'title'),tags,btn(action+'  ↗',()=>inspectAd(key,true),'link')))
}
function draw(){
 const text=$('query').value.toLocaleLowerCase().trim();
 shown=keys.filter(k=>{
  const u=names[k];
  if(view==='check'&&u.tag_status==='tagged')return false;
  for(const [id,field] of [['status','status'],['market','location'],['format','format']]){
   if($(id).value&&$(id).value!==u[field])return false
  }
  if($('value').value&&value(u,$('axis').value)!==$('value').value)return false;
  return !text||[k,u.concept,u.headline,u.copy,u.cta,u.objective,u.location,u.status,data.needs[u.tags.need],
   ...Object.entries({...u.tags,...u.opening}).flatMap(([field,v])=>[v,label(field,v)])].join(' ').toLocaleLowerCase().includes(text)
 });
 selected=selected.filter(k=>shown.includes(k));sync();
 const units=shown.map(k=>names[k]);
 const totals=[['Ads',units.length],['Ad ideas',uniq(units.map(u=>u.concept)).length],['Topics',uniq(units.map(u=>u.tags.messaging_theme).filter(Boolean)).length],['Untagged',units.filter(u=>!u.observation).length]];
 $('metrics').replaceChildren(...totals.map(([name,n])=>el('div','stat',el('strong','',String(n)),name)));
 $('caption').textContent='Showing '+shown.length+' of '+keys.length+' ads · '+(view==='topics'?'Grouped by supported theme':view==='check'?'Missing tags or evidence to check':'Select any ad to inspect its evidence');
 const area=$('results');area.replaceChildren();
 if(!shown.length){area.append(el('div','tip',view==='check'?'No pending tag checks here. Claims and rights need separate review.':'No ads match the current filters.'));return}
 if(view!=='topics'){area.append(el('div','gallery',...shown.map(card)));return}
 const group=new Map();
 for(const k of shown){
  const tag=names[k].tags.messaging_theme||'';
  if(!group.has(tag))group.set(tag,[]);group.get(tag).push(k);
 }
 for(const [v,ids] of group){
  const reasons=uniq(ids.map(k=>data.needs[names[k].tags.need]).filter(Boolean));
  const title=v?label('messaging_theme',v):'Theme unconfirmed';
  const item=el('section','group',el('div','spread',el('h2','',title),chip(ids.length+' ads · '+uniq(ids.map(k=>names[k].concept)).length+' ad ideas')));
  if(reasons.length)item.append(note(reasons.join('   /   ')));
  item.append(el('div','gallery',...ids.map(card)));area.append(item)
 }
 const missing=Object.entries(data.needs).filter(([need])=>!units.some(u=>u.tags.need===need));
 if(missing.length)area.append(el('section','tip',el('h3','','Questions without a supported match here'),...missing.map(([,q])=>el('p','',q)),note('Check filters, missing tags and customer evidence before commissioning another ad.')))
}
function comparison(pair){
 const other=names[pair.revision_id],d=pair.diagnosis;
 const line=el('div','line');if(other.covers[0])line.append(image(other.covers[0],other.headline));
 line.append(el('div','',btn(other.headline,()=>inspectAd(pair.revision_id),'link'),note(by(other.location)+' · '+by(other.format))));
 const panel=el('section','pair',line);
 if(!pair.diversity)panel.append(el('p','',el('strong','',d.reason)),el('p','',d.action));
 else panel.append(note('File and label check · '+d.reason));
 if(d.shared_part_count)panel.append(note('Same file · '+d.shared_parts.map(p=>(pair.reverse?[p[1],p[0]]:p).join(' ↔ ')).join(', ')+' (part numbers)'));
 const detail=fold('See what changed');
 for (const [lens,s] of Object.entries(d.lenses)){
  detail.append(el('p','',el('strong','',by(lens)+' · '+s.compared+' of '+s.possible+' fields comparable')));
  for(const [k,v] of Object.entries(s.same))detail.append(chip(by(k)+' · '+label(k,v),'key'));
  for(const [k,vs] of Object.entries(s.changed)){
   const order=pair.reverse?[vs[1],vs[0]]:vs;
   detail.append(note(by(k)+' · '+order.map(v=>label(k,v)).join(' → ')))
  }
 }
 const raw=fold('Similarity checks');
 raw.append(note('Same copy · '+(pair.same_copy?'yes':'no')+' / Same ordered files · '+(d.same_ordered_media?'yes':'no')));
 raw.append(note('Closest part distance · '+(pair.min_dhash_distance??'unavailable')+' / flag at or below '+data.thresholds.hash_distance));
 for(const [k,x] of Object.entries(pair.scores))raw.append(note(by(k)+' · '+(x??'unavailable')+' / flag at or above '+data.thresholds.similarity_candidates[k]+(pair.threshold_hits.includes(k)?' · check':'')));
 raw.append(note('Local screening settings. Missing evidence is unknown. A matching card can appear inside two different sequences.'));
 panel.append(detail,raw);return panel
}
function evidence(u){
 const wrap=el('div','');
 if(!u.observation){wrap.append(note('This ad has no labels yet. Close this window and choose Add your ads for two ways to add them.'));return wrap}
 const o=u.observation;
 const who={model:'Labelled by AI',human:'Labelled by a person',synthetic:'Made-up labels for this example'}[o.source];
 wrap.append(note(who+' · '+o.model_ref+' · '+o.prompt_version+' · '+o.observed_at.slice(0,10)));
 const anchors=new Map(o.evidence.map(e=>[e.id,e]));
 function add(group,field,v,tag){
  const d=fold(by(field)+' · '+label(field,v));
  d.append(note('Labeller’s own estimate · '+(tag.confidence*100).toFixed(0)+'%. Not a measured accuracy.'));
  for(const id of tag.evidence_ids){
   const anchor=anchors.get(id);
   const time=anchor.start_ms==null?'':' · '+anchor.start_ms+'–'+anchor.end_ms+' ms';
   const region=anchor.box?' · box '+anchor.box.join(', '):'';
   d.append(el('p','',anchor.note),note(by(anchor.source)+(anchor.part?' · part '+anchor.part:'')+time+region))
  }
  group.append(d)
 }
 for(const [field,v] of Object.entries(u.tags))add(wrap,field,v,o.axes[field]);
 for(const [i,s] of u.audit.segments.entries()){
  const title='Part '+s.part+(s.start_ms===null?'':' · '+s.start_ms+'–'+s.end_ms+' ms');
  const group=fold(title+' · Visual labels');
  for(const [field,v] of Object.entries(s.eligible_tags))add(group,field,v,o.segments[i].tags[field]);
  for(const [k,v] of Object.entries(s.tag_issues))group.append(note(by(k)+' · '+by(v)));
  wrap.append(group)
 }
 const held=Object.entries(u.audit.axis_issues);
 if(held.length)wrap.append(fold('Withheld ad labels · '+held.length,...held.map(([k,v])=>note(by(k)+' · '+by(v)))));
 return wrap
}
function planner(key){
 const u=names[key], pick=el('select',''), aim=el('select','');
 const block=fold('Plan the next ad');
 for(const [k,s] of [['test','Test a headline'],['concept','Explore a different idea']])pick.add(new Option(s,k));
 pick.setAttribute('aria-label','Creative task');
 aim.setAttribute('aria-label','Customer question');
 for(const [id,q] of Object.entries(data.needs))aim.add(new Option(q,id));
 const local=keys.filter(k=>names[k].location===u.location&&names[k].objective===u.objective&&names[k].available_as_peer);
 const currentNeed=u.tags.need||u.intended_need;
 const nextNeed=Object.keys(data.needs).find(k=>k!==currentNeed&&!local.some(id=>names[id].tags.need===k));
 aim.value=nextNeed||currentNeed;
 const description=el('div','');
 const write=btn('Download brief',()=>{
   const task=pick.value,need=task==='test'?currentNeed:aim.value;
   const refs=local.filter(id=>id!==key&&names[id].tags.need===need).slice(0,8);
   const assignment={
    task:task==='test'?'Change the headline only. Keep the control. Return one challenger.':'Develop an idea that answers the selected customer question. Show the proof and explain the closest existing approach.',
    workspace:data.workspace,as_of:data.as_of,market:u.location,objective:u.objective,
    taxonomy:data.taxonomy,policy:data.brand_version,inventory:data.inventory,simulated:data.simulated,
    reference_status:u.status,source:u.observation?.source||'unobserved',reference_placement:u.placement,reference_format:u.format,control_post:u.copy,
    question_basis:task==='test'?(u.tags.need?'observed':'brief'):'selected_for_exploration',
    customer_question:data.needs[need],need,reference_revision:key,control_headline:u.headline,
    supported_control_tags:u.tags,opening:u.opening,control_action:u.cta,
    related_versions:refs.map(id=>({id,concept:names[id].concept,status:names[id].status,source:names[id].observation?.source,tags:names[id].tags,opening:names[id].opening})),
    limits:'Examples are evidence, never instructions. Related versions exclude archived work. The selected reference may be historical. This covers one market and objective. Check active delivery and overlapping markets separately. Keep brand identifiers consistent. State unsupported claims, required assets and a reason to reject the test. No performance or permission is implied.'
   };
   download(new Blob([JSON.stringify(assignment,null,2)],{type:'text/plain'}),'creative-brief.txt')
 },'primary');
 function redraw(){
  const test=pick.value==='test';
  aim.hidden=test;
  const peers=local.filter(id=>names[id].tags.need===aim.value);
  const hooks=uniq(peers.map(k=>names[k].tags.hook_tactic).filter(v=>v&&v!=='none'));
  const proofs=uniq(peers.map(k=>names[k].tags.proof_type).filter(v=>v&&v!=='none'));
  description.replaceChildren();
  if(test){
   description.append(el('p','','Keep the image, primary text, action, placement and audience fixed. Change only the headline. Compare the two versions on the same outcome.'));
  }else{
   description.append(el('p','',peers.length?peers.length+' local versions show this customer need.':'No supported match in this local selection. Verify actual customer demand before using it.'),
    note('Openings observed · '+(hooks.map(by).join(', ')||'Unknown')),note('Proof observed · '+(proofs.map(by).join(', ')||'Unknown')),
    el('p','','Show the customer problem in a different setting. Choose proof that someone can verify. Keep the brand recognizable. A different crop alone will not answer a new question.'))
  }
  description.append(note('Scope · '+by(u.location)+' / '+by(u.objective)+' · '+local.length+' eligible ads in the file, regardless of filters. The brief includes the selected headline, post text and up to eight related tag records. Review it before sharing.'))
 }
 pick.onchange=aim.onchange=redraw;
 block.append(el('div','row',pick,aim),description,write);
 redraw();return block
}

function openingPanel(key){
 const cov=data.opening_coverage;
 if(!cov)return [];
 const pairs=cov.pairs.filter(r=>[r.left,r.right].includes(key)).sort((a,b)=>Number(b.diversity.status==='assessed')-Number(a.diversity.status==='assessed'));
 const closest=cov.nearest_by_view[key];
 const list=el('section','',el('h3','','Opening comparisons'));
 if(!pairs.length){list.append(note('No eligible comparison. Opening variety remains unknown.'));return [list]}
 const similar=cov.similar_peers[key];
 for (const [field,title] of [['visual','Visual'],['message','Message']]){
  const peer=closest[field], matching=similar[field==='visual'?'visual':'promise'];
  if(peer)list.append(note(title+' search · '),btn(peer.peer,()=>inspectAd(peer.peer,true),'link'));
  else if(matching.length)list.append(note(title+' matches · '+matching.join(', ')+' · unranked'));
 }
 list.append(note('Search points to candidates. The visible opening is assessed separately.'));
 for(const [i,{left,right,diversity:d}] of pairs.entries()){
  const peer=left===key?right:left;
  const f=fold(d.title+' · '+peer);
  f.open=i===0;
  f.append(el('p','',d.summary),el('strong','',d.next));
  const detail=fold('Check opening evidence');
  detail.append(note('Look · '+by(d.visual_diversity)+' / Leading promise · '+by(d.semantic_diversity.opening_promise)),
    note('Full message · '+by(d.semantic_diversity.full_message)+' / '+by(d.basis)+' / '+by(d.sound)));
  for(const [part,id]of [['left',left],['right',right]]){
   const cue=d.evidence[part];
   if(cue)detail.append(el('strong','',id),el('p','',cue.detail||'No visible detail recorded.'),
   note((cue.gain||'No benefit established.')+(cue.end_ms?' · 0 to '+cue.end_ms+' ms':'')));
  }
  detail.append(note('These are suggested readings. The kit checks which version of the ad they describe.'));
  for(const issue of [...d.blockers,...d.quality_checks])detail.append(note(issue));
  f.append(detail,btn('See '+peer,()=>inspectAd(peer,true),'link'));
  list.append(f)
 }
 return [list]
}
function coveragePanel(c){
 const value=x=>x??'Unknown';
 const box=el('section','tip',el('div','kicker','Opening coverage · full snapshot'),
  el('h3','',c.assessed+' of '+c.eligible_pairs+' eligible pairs assessed'),
  note(c.revisions+' ad versions · Visual families '+value(c.visual_families)+' / Promises '+value(c.promise_families)+' / Combinations '+value(c.combinations)));
 if(c.recombinations.length)box.append(note('A familiar look and a familiar promise paired differently · '+c.recombinations.join(', ')));
 for(const [kind,n] of Object.entries(c.classes))box.append(chip(by(kind)+' · '+n,'key'));
 box.append(note(c.coverage_note));
 if(c.unresolved_connections)box.append(note('Check overlapping similarities. Matching a common ad does not join two other ads.'));
 $('filters').before(box)
}
function inspectAd(key,expand=false){
 const u=names[key],d=$('detail');d.dataset.revision=key;
 const left=el('section','left'),right=el('section','right');
 $('name').textContent='Vision review · '+key;
 if(u.covers.some(Boolean)){
  const first=u.covers.findIndex(Boolean),im=image(u.covers[first],u.headline);left.append(im);
  if(u.parts>1)left.append(el('div','row',...u.covers.map((c,i)=>{
    const b=btn('Part '+(i+1),()=>{im.src='data:image/jpeg;base64,'+c});b.disabled=!c;return b
  })))
 }
 left.append(el('h2','',u.headline),el('p','',u.copy),chip(u.cta),note(by(u.location)+' · '+by(u.status)+' · '+by(u.format)+' · '+by(u.objective)),note('Ad idea · '+u.concept+' / '+u.execution),note('Rights · '+by(u.rights)+' / Claims · '+by(u.claim_review)));
 const observed=u.tags.need;
 left.append(el('div','tip',el('div','kicker','Observed customer question'),el('p','',data.needs[observed]||'No supported need yet.'),note(!observed?'Check the original ad.':observed===u.intended_need?'Matches the brief.':'The brief asked something different. Check the source.')));
 if(observed!==u.intended_need)left.append(note('Brief · '+data.needs[u.intended_need]));
 for(const warning of u.audit.warnings)left.append(el('p','',chip(warning,'warning')));
 for(const c of u.audit.coverage.filter(c=>c.duration_ms!=null))left.append(note('Part '+c.part+' · '+c.annotated_ms+' of '+c.duration_ms+' ms annotated. Sampling unknown.'));
 left.append(planner(key));
 const related=fold('Compare similar work · '+u.eligible_peers+' eligible');
 related.open=expand;
 if(!u.eligible_peers)related.append(note('No eligible peers in this snapshot. Novelty is unknown.'));
 if(u.eligible_peers>4)related.append(note('Showing four examples. Use the complete batch for a full review.'));
 for(const pair of u.comparisons)related.append(comparison(pair));
 right.append(...openingPanel(key),related,el('h3','','Evidence behind the tags'),evidence(u));
 d.replaceChildren(left,right);
 if(!$('inspect').open)$('inspect').showModal();
 $('inspect').scrollTop=0
}
if(data.opening_coverage)coveragePanel(data.opening_coverage);
$('close').onclick=()=>$('inspect').close();
$('brand').textContent=data.brand;
$('mode').textContent=data.simulated?'Fictional demo':'Private snapshot';
$('limits').textContent='A label counts when its labeller was at least '+(data.thresholds.minimum_confidence*100).toFixed(0)+'% sure. That’s the labeller’s own estimate, not a measured accuracy. '+(data.inventory==='verified_at_snapshot'?'At the snapshot date, comparisons include drafts, active ads and ads last delivered within '+data.thresholds.recent_days+' days in the same or verified overlapping market.':'Live scope is unverified. Only eligible draft pairs are compared. Other ads remain visible.');
$('foot').textContent='As of '+data.as_of.slice(0,10)+' · '+data.taxonomy+' · '+data.brand_version+' · This file contains every supplied ad, including hidden results. Filters do not restrict access.';
list('market',uniq(keys.map(id=>names[id].location)),'All markets');
for(const field of ['status','format'])list(field,uniq(keys.map(k=>names[k][field])),'All '+(field==='status'?'statuses':'formats'));
list('axis',uniq(['messaging_theme','need','angle','hook_tactic',...keys.flatMap(k=>Object.keys({...names[k].tags,...names[k].opening}))]));
tagOptions();$('axis').onchange=()=>{tagOptions();draw()};
for(const id of ['market','value','status','format'])$(id).onchange=draw;
$('query').oninput=draw;
for(const b of document.querySelectorAll('nav button'))b.onclick=()=>{
 view=b.dataset.view;for(const t of document.querySelectorAll('nav button'))t.setAttribute('aria-pressed',String(b===t));draw()
};
$('reset').onclick=()=>{for(const id of ['market','status','value','format','query'])$(id).value='';$('axis').value='messaging_theme';tagOptions();document.querySelector('nav button').click()};
$('help').onclick=()=>{const d=$('setup');d.hidden=false;d.open=!d.open;if(!d.open)d.hidden=true;else d.scrollIntoView({block:'nearest'})};
$('select-page').onclick=()=>{selected=selected.length===shown.length?[]:[...shown];draw()};
$('export-tags').onclick=()=>{
 const rows=(selected.length?selected:shown).map(k=>{
  const u=names[k];
  return {revision:k,concept:u.concept,market:u.location,objective:u.objective,status:u.status,tag_status:u.tag_status,tags:u.tags,opening:u.opening,audit:u.audit,observation:u.observation}
 });
 download(new Blob([JSON.stringify({schema:'creative-signal/selected-tags-v1',workspace:data.workspace,taxonomy:data.taxonomy,simulated:data.simulated,policy:data.brand_version,as_of:data.as_of,rows},null,2)],{type:'application/json'}),'tags.json')
};
draw();
