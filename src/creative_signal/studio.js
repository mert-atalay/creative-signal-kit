// This file is bundled into the offline board. Original rows are read-only.
const studio=$('studio'), saved=new Map(), kit=data.design;
let working=[], active=0, frame=0, historyStack=[],generation=0,pending=false,dirty=false;
const current=()=>working[active];
const targets=()=> $('apply-all').checked?working:[current()];
function notifyEdit(message='',bad=false){
 $('edit-notice').textContent=message;
 $('edit-notice').classList.toggle('error',bad)
}
function startDraft(key){
 const u=names[key],p=kit.sizes[u.placement];
 return {source:key,revision:kit.draft_ids[key],headline:u.headline,primary:u.copy,cta:u.cta,location:u.location,
  placement:u.placement,host:kit.hosts[u.location],width:p[0],height:p[1],layout:'split',
  images:Array.from({length:u.parts},(_,i)=>u.covers[i]?'data:image/jpeg;base64,'+u.covers[i]:null),logo:null}
}
function options(id,values){
 const node=$(id);node.replaceChildren();
 for(const [name,value] of values)node.add(new Option(name,value))
}
function record(){
 historyStack.push({working:working.map(x=>({...x,images:[...x.images]})),active,frame});
 if(historyStack.length>15)historyStack.shift();
 dirty=true;$('undo-edit').disabled=false
}
const editorBody=studio.querySelector('.studio-body');
function goToEditorSection(preview){
 const anchor=preview ? $('dimensions') : $('edit-headline');
 anchor.focus({preventScroll:true});
 editorBody.scrollTop=preview ? 0 : $('preview-zone').offsetHeight;
}
$('jump-to-preview').onclick=()=>goToEditorSection(editorBody.scrollTop>30);
editorBody.addEventListener('scroll',()=>{
 $('jump-to-preview').textContent=editorBody.scrollTop>30?'Preview':'Edit copy';
});
function openStudio(keys,fromFile){
 if(!keys.length||keys.some(k=>!Object.hasOwn(names,k)))return;
 keys=uniq(keys);
 if(!fromFile && keys.some(k=>names[k].parts<1))return;
 if(keys.some(k=>kit.sizes[names[k].placement].some(n=>n<320||n>4096))){alert('Choose a configured design size between 320 and 4096 pixels.');return}
 if(keys.length>80||keys.reduce((s,k)=>s+names[k].parts,0)>80||keys.some(k=>names[k].parts>20)){
  alert('Choose at most 80 parts in total and 20 per ad version.');return
 }
 const viewer=$('dialog')||$('inspect');if(viewer.open)viewer.close();
 active=frame=0;working=[];historyStack=[];dirty=false;pending=false;
 for(const key of keys){
  const existing=fromFile?.get(key)||saved.get(key);
  working.push(existing?{...existing,images:[...existing.images]}:startDraft(key))
 }
 $('apply-all').checked=false;
 $('apply-box').hidden=working.length<2;
 $('bulk-label').textContent='Apply my next changes to all '+working.length+' drafts';
 $('draft-picker').hidden=working.length===1;
 $('reset-edit').title='Reset the selected draft only';
 $('studio-title').textContent=working.length===1?'Edit draft':'Edit '+working.length+' drafts';
 const titles=working.map(x=>names[x.source].headline);
 options('current-draft',working.map((x,i)=>[titles.indexOf(titles[i])===titles.lastIndexOf(titles[i])?
  titles[i]:titles[i]+' · '+x.revision,i]));
 options('edit-cta',uniq([...kit.actions,...working.map(x=>x.cta)]).map(x=>[x,x]));
 options('edit-location',Object.keys(kit.hosts).map(x=>[by(x),x]));
 options('edit-placement',Object.keys(kit.sizes).filter(x=>kit.sizes[x].every(n=>n>=320&&n<=4096)).map(x=>[by(x),x]));
 for(const detail of $('fields').querySelectorAll('details'))detail.open=false;
 studio.showModal();populate();
 editorBody.scrollTop=0;$('fields').scrollTop=0;studio.scrollTop=0;
 $('jump-to-preview').textContent='Edit copy';
 $('studio-title').focus({preventScroll:true});
}
// The editor never copies memory into a working draft or a design download.
function showMemory(d){
 const slot=$('draft-memory'),source=names[d.source];
 const hint=kit.advice&&Object.hasOwn(kit.advice,d.source)?kit.advice[d.source]:null;
 if(!hint||d.location!==source.location||d.placement!==source.placement){
  slot.replaceChildren();slot.hidden=true;delete slot.dataset.source;return
 }
 if(slot.dataset.source===d.source)return;
 slot.dataset.source=d.source;
 slot.dataset.status=hint.status;
 const detail=document.createElement('details'),title=document.createElement('summary');
 title.textContent=(hint.status==='review'?'Review before reuse':'Learning for this ad')+' · '+hint.as_of;
 const list=document.createElement('ul');
 for(const message of hint.summary){
  const item=document.createElement('li');
  item.textContent=message;list.append(item)
 }
 detail.append(title,list);slot.replaceChildren(detail);slot.hidden=false
}
function populate(){
 const d=current();
 showMemory(d);
 $('current-draft').value=String(active);
 for(const k of ['headline','primary','cta','location','layout','placement'])$('edit-'+k).value=d[k];
 $('undo-edit').disabled=!historyStack.length;
 $('part-strip').hidden=d.images.length===1;
 $('remove-logo').disabled=!targets().some(x=>x.logo);
 $('current-draft').title=names[d.source].headline+' · '+d.revision;
 $('reset-edit').setAttribute('aria-label','Reset draft '+(active+1)+' only');
 $('draft-picker').querySelector('label').textContent='Draft '+(active+1)+' of '+working.length;
 $('prev-frame').disabled=frame===0;
 $('next-frame').disabled=frame===d.images.length-1;
 $('frame-name').textContent='Part '+(frame+1)+' / '+d.images.length;
 $('change-photo').textContent=$('apply-all').checked?'Replace part '+(frame+1)+' for all':d.images[frame]?'Replace photo':'Add photo';
 $('dimensions').textContent=d.width+' × '+d.height+' · '+d.revision;
 $('destination').textContent='Destination · '+d.host;
 $('edit-placement').title=d.width+' × '+d.height+' pixels';
 $('hint').textContent=names[d.source].format==='video'?'Storyboard cover only. Return the actual video for review.':'Check the crop and logo before production.';
 notifyEdit($('apply-all').checked?'Editing all '+working.length+' drafts. Location changes clear the logo.':working.length===1?'Your original ad stays unchanged.':'Editing draft '+(active+1)+' of '+working.length+'. The original ads stay unchanged.');
 paint();
}
function loadPixels(src){
 if(!src)return Promise.resolve(null);
 return new Promise((done,reject)=>{const im=new Image();im.onload=()=>done(im);im.onerror=reject;im.src=src})
}
function colour(hex){
 const rgb=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);
 return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722
}
function contrasting(bg,fg){
 const a=colour(bg),b=colour(fg);return ((Math.max(a,b)+.05)/(Math.min(a,b)+.05))>=4.5?fg:a>.18?'#111111':'#ffffff'
}
function cover(ctx,img,x,y,w,h,contain=false){
 const scale=(contain?Math.min:Math.max)(w/img.width,h/img.height);
 const a=img.width*scale,b=img.height*scale;
 ctx.save();ctx.beginPath();ctx.rect(x,y,w,h);ctx.clip();ctx.drawImage(img,x+(w-a)/2,y+(h-b)/2,a,b);ctx.restore()
}
function writeLines(ctx,str,x,y,width,height,max,ink,center=false){
 const words=str.trim().split(/\s+/);let size=max,lines;
 while(size>=3){
  ctx.font='bold '+size+'px Arial';lines=[''];
  for(const w of words){
   const last=lines.length-1;const next=(lines[last]+' '+w).trim();
   if(lines[last]&&ctx.measureText(next).width>width)lines.push(w);else lines[last]=next;
  }
  if(lines.length*size*1.06<=height&&lines.every(l=>ctx.measureText(l).width<=width))break;
  size*=.93
 }
 ctx.fillStyle=ink;ctx.textAlign=center?'center':'left';ctx.textBaseline='middle';
 lines.forEach((v,j)=>ctx.fillText(v,center?x+width/2:x,y+height/2+(j-(lines.length-1)/2)*size*1.06,width))
}
async function paint(){
 const token=++generation,d=current(),canvas=$('render');
 $('save-proof').disabled=true;
 canvas.setAttribute('aria-label','Preview of '+d.revision+', part '+(frame+1)+'. '+d.headline+' — '+d.cta);
 try{
  const [im,mark]=await Promise.all([loadPixels(d.images[frame]),loadPixels(d.logo)]);
  if(token!==generation)return;
  const w=canvas.width=d.width,h=canvas.height=d.height,m=Math.min(w,h),ctx=canvas.getContext('2d');
  const [bg,fg='#ffffff',accent='#c1f175']=kit.palette,ink=contrasting(bg,fg);
  ctx.fillStyle=bg;ctx.fillRect(0,0,w,h);
  if(im){
   if(d.layout==='overlay'){cover(ctx,im,0,0,w,h);ctx.fillStyle=bg;ctx.globalAlpha=.66;ctx.fillRect(0,0,w,h);ctx.globalAlpha=1}
   else if(d.layout==='split')cover(ctx,im,0,0,w,h*.6);
   else cover(ctx,im,w*.58,h*.06,w*.36,h*.24)
  }
  if(!im&&d.layout==='split'){
   ctx.fillStyle=accent;ctx.globalAlpha=.12;ctx.fillRect(w*.06,h*.17,w*.88,h*.395);ctx.globalAlpha=1;
   writeLines(ctx,'Add a photo',w*.11,h*.31,w*.78,h*.1,m*.052,ink,true);
  }
  if(mark)cover(ctx,mark,w*.06,h*.05,w*.31,h*.09,true);
  else {
   ctx.fillStyle=bg;ctx.fillRect(w*.05,h*.045,w*.32,h*.067);
   writeLines(ctx,data.brand,w*.065,h*.048,w*.29,h*.06,m*.045,ink)
  }
  const type=d.layout==='type';
  writeLines(ctx,d.headline,w*.064,h*(type?.33:.618),w*.872,h*(type?.43:.205),m*(type?.145:.096),ink);
  ctx.fillStyle=accent;ctx.fillRect(w*.064,h*.851,w*.43,h*.092);
  writeLines(ctx,d.cta,w*.08,h*.857,w*.398,h*.08,m*.04,contrasting(accent,bg),true);
  $('save-proof').disabled=pending
 }catch{if(token===generation)notifyEdit('This image could not be decoded. Replace it before export.',true)}
}
function setField(key,value){
 if(!working.length||pending)return;
 record();
 for(const d of targets()){
  if(key==='location'&&d.location!==value){d.host=kit.hosts[value];d.logo=null}
  if(key==='placement')[d.width,d.height]=kit.sizes[value];
  d[key]=value
 }
 if(['headline','primary'].includes(key)){
  if(key==='headline')paint();
  notifyEdit($('apply-all').checked?'Editing all '+working.length+' drafts.':key==='primary'?'Post text stays off the artwork.':'Your original ad stays unchanged.')
 }
 else populate()
}
for(const k of ['headline','primary','cta','location','layout','placement']){
 const input=$('edit-'+k);
 input.addEventListener(k==='primary'||k==='headline'?'input':'change',()=>setField(k,input.value))
}
$('current-draft').onchange=()=>{active=Number($('current-draft').value);frame=0;populate()};
$('prev-frame').onclick=()=>{frame--;populate()};
$('next-frame').onclick=()=>{frame++;populate()};
$('apply-all').onchange=populate;
$('reset-edit').onclick=()=>{if(!pending){record();const d=current();working[active]={...startDraft(d.source),revision:d.revision};frame=0;populate()}};
$('undo-edit').onclick=()=>{if(historyStack.length&&!pending){({working,active,frame}=historyStack.pop());populate()}};
$('remove-logo').onclick=()=>setField('logo',null);
for(const type of ['photo','logo']){
 const file=$(type+'-file'),logo=type==='logo';
 $('change-'+type).onclick=()=>file.click();
 file.onchange=async()=>{
  const img=file.files[0];file.value='';if(!img||pending)return;
  const affected=targets(),slot=frame,session=working;
  if(logo&&uniq(affected.map(x=>x.location)).length>1)return notifyEdit('Choose one location for each logo. Turn off bulk changes to set it per draft.',true);
  if(!logo&&affected.some(x=>x.images.length<=slot))return notifyEdit('Some drafts lack this part. Choose a shared part or edit individually.',true);
  let url;pending=true;$('fields').inert=true;
  $('part-strip').inert=true;$('save-proof').disabled=true;
  try{
   if(img.size>8*1024*1024||!['image/jpeg','image/png','image/webp'].includes(img.type))throw Error();
   const decoded=await createImageBitmap(img);if(decoded.width*decoded.height>40000000){decoded.close();throw Error()}
   const scale=Math.min(1,2048/Math.max(decoded.width,decoded.height));
   const c=document.createElement('canvas');c.width=Math.max(1,Math.round(decoded.width*scale));c.height=Math.max(1,Math.round(decoded.height*scale));
   const ctx=c.getContext('2d');if(!logo){ctx.fillStyle='#ffffff';ctx.fillRect(0,0,c.width,c.height)}
   ctx.drawImage(decoded,0,0,c.width,c.height);decoded.close();
   url=c.toDataURL(logo?'image/png':'image/jpeg',.93);
   if(url.length>11184835)throw Error();
   if(session!==working)return;
   record();for(const d of affected){if(logo)d.logo=url;else d.images[slot]=url}
   populate();notifyEdit('Updated '+affected.length+(affected.length===1?' draft.':' drafts.')+' Check rights and crop.')
  }catch{notifyEdit('Choose a JPEG, PNG or WebP under 8 MiB and 40 megapixels.',true)}
  finally{pending=false;$('fields').inert=false;$('part-strip').inert=false;paint()}
 }
}
function downloadDraft(blob,name){
 const link=el('a','');link.href=URL.createObjectURL(blob);link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000)
}
function makePacket(){
 const slides=working.reduce((s,d)=>s+d.images.length,0);
 if(working.length===0||slides>80||kit.palette.length>10||data.brand.length>120)throw Error('Use at most 80 parts, ten colours and 120 brand characters.');
 for(const d of working){
  if(!d.headline.trim()||!d.primary.trim()||!d.cta.trim()||d.headline.length>180||d.primary.length>2000||d.cta.length>60||/[\r\n]/.test(d.headline+d.cta))throw Error('Check the headline, copy and call to action on '+d.revision+'.');
  if(!kit.actions.includes(d.cta))throw Error('Select a configured CTA for '+d.revision+'.');
  if(Math.min(d.width,d.height)<320||Math.max(d.width,d.height)>4096)throw Error('Choose a placement with both sides between 320 and 4096 pixels.');
 }
 const packet={schema:'creative-signal/design-v1',brand:data.brand,palette:kit.palette,drafts:working};
 const out=new Blob([JSON.stringify(packet)],{type:'application/json'});
 if(out.size>32*1024*1024)throw Error('Export a smaller selection. Design files are limited to 32 MiB.');
 return out
}
function keep(download){
 if(pending)return;
 try{
  const out=makePacket();
  for(const d of working)saved.set(d.source,{...d,images:[...d.images]});
  dirty=false;updateSaved();
  if(download){downloadDraft(out,'design.json');notifyEdit('Design downloaded. Check each layer after import.')}
  else studio.close();
 }catch(e){notifyEdit(e.message,true)}
}
function updateSaved(){
 $('drafts-banner').hidden=!saved.size;
 $('draft-count').textContent=saved.size+' local draft(s) · Download before closing this tab.';
 $('all-drafts').textContent='Reopen drafts'
}
$('save-edit').onclick=()=>keep(false);$('export-design').onclick=()=>keep(true);
$('save-proof').onclick=()=>{const name=current().revision+'-'+(frame+1)+'-preview.png';const preview=el('a','');preview.download=name;preview.href=$('render').toDataURL('image/png');document.body.append(preview);preview.click();preview.remove()};
$('exit-edit').onclick=()=>{if(!pending&&(!dirty||confirm('Discard changes since the last save?')))studio.close()};
studio.oncancel=e=>{e.preventDefault();$('exit-edit').click()};
$('all-drafts').onclick=()=>openStudio([...saved.keys()]);
$('edit-selection').onclick=()=>openStudio(selected);
$('quick-edit').onclick=()=>openStudio($('inspect')?[$('detail').dataset.revision]:Array.from($('detail').querySelectorAll('[data-revision]'),x=>x.dataset.revision));

// Reload only data for the matching local sources. No remote images or file paths.
$('load-design').onclick=()=>$('design-file').click();
$('design-file').onchange=async()=>{
 const input=$('design-file'),f=input.files[0];input.value='';if(!f)return;
 try{
  const require=ok=>{if(!ok)throw Error()};
  require(f.size<=32*1024*1024);
  const p=JSON.parse(await f.text());
  require(p.schema==='creative-signal/design-v1'&&p.brand===data.brand&&JSON.stringify(p.palette)===JSON.stringify(kit.palette));
  require(Array.isArray(p.drafts)&&p.drafts.length&&p.drafts.length<=80);
  const fromFile=new Map(),ids=new Set();
  for(const row of p.drafts){
   require(Object.hasOwn(names,row.source)&&!fromFile.has(row.source));
   const sample=startDraft(row.source);
   require(Object.keys(row).length===Object.keys(sample).length&&Object.keys(sample).every(k=>Object.hasOwn(row,k)));
   require(row.revision===sample.revision&&!ids.has(row.revision));
   require(Object.hasOwn(kit.hosts,row.location)&&row.host===kit.hosts[row.location]&&kit.actions.includes(row.cta));
   require(['split','type','overlay'].includes(row.layout)&&Object.hasOwn(kit.sizes,row.placement));
   require(kit.sizes[row.placement][0]===row.width&&kit.sizes[row.placement][1]===row.height);
   require(typeof row.headline==='string'&&row.headline.length<=180&&typeof row.primary==='string'&&row.primary.length<=2000);
   require(Array.isArray(row.images)&&row.images.length===names[row.source].parts);
   for(const src of [...row.images,row.logo]){
    if(src===null)continue;
    require(typeof src==='string'&&src.length<=11184835&&src.startsWith(src===row.logo?'data:image/png;base64,':'data:image/jpeg;base64,'));
    const image=await loadPixels(src);require(Math.max(image.width,image.height)<=4096);
   }
   ids.add(row.revision);fromFile.set(row.source,row);
  }
  openStudio([...fromFile.keys()],fromFile);dirty=true;
 }catch{alert('Use a valid design.json from the original report. A newer report can use a different version name.')}
};
