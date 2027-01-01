const token=new URLSearchParams(location.search).get("t"),$=id=>document.getElementById(id);
// key, label, hint, what the list is for, what it says when it is empty
const STATUSES=[
  ["analyzed","To review","Items waiting for your decision","Check the name and group that Sorta suggests, then approve or skip. Approving does not copy or move anything yet.","Nothing left to review."],
  ["approved","Approved","Items ready to go into the library","","Nothing is approved. Approve items under To review, then copy them into the library from here."],
  ["applied","In library","Items already copied or moved into the library","These are done. If you change the group of an item and save, its file moves to the folder of that group.","The library is empty. Items appear here after you copy or move them from Approved."],
  ["flagged","Problems","Damaged, poor or near-identical items, and extra copies","Damaged, very blurry or almost identical items. Open one to keep it, or set them aside together with extra identical copies.","No problem items."],
  ["quarantined","Set aside","Files moved to _To Verify, with a way to put them back"],
  ["skipped","Skipped","Items you chose to leave where they are","These stay where they are. Approve one to change your mind.","Nothing is skipped."],
  ["trashed","In Trash","Items whose originals you moved to the Trash","Undo puts the latest ones back. For older ones, use Put Back in the Trash, then read their folder again under Start.","Nothing here."],
  ["missing","Not found","Items whose files are not where Sorta saw them","Their files were deleted, renamed or moved outside Sorta, or their disk is not connected. An item comes back when its file does. If you moved it, read its new folder under Start.","Nothing is missing."],
  ["pending","Not analyzed","Found but not analyzed yet. Choose their folder under Start","The AI has not read these yet. Choose their folder under Start to continue.","Everything is analyzed."],
  ["error","Failed","Items that could not be analyzed","The AI could not read these. Open one to see why.","Nothing failed."],
  ["","All items","All items except those in the Trash","Every item Sorta knows, except those in the Trash.","Nothing here yet. Choose a folder under Start."]];
let status="analyzed",files=[],current=null,seq=0,msgTimer,pane="",drawing=false,dirty=false,poll,pressed=null,writing=0,last={},elsewhere=0,advancing=false,opener=null;
let view="one";  // or "list": one item large with the others in a strip, or the old and new names below each other
const PAGE=60,MAX_PAGE=300,narrow=matchMedia("(max-width:1000px)");
let shown={q:null,total:0,confident:0};  // what the list shows now, null for nothing yet; the actions above it cover exactly this
const filters=new Set();  // chosen in the Filter list, such as "type:invoice"
const picked=new Set();let pickedFrom=null,asking=0;  // the ids of the selected items, and the last one clicked
const items=n=>`${n} item${n===1?"":"s"}`;
const people=new Set(),held=new Set();

const describe=(n,hint)=>{n.dataset.hint=hint;n.setAttribute("aria-description",hint);return n};
function el(tag,{hint,...props}={},...kids){
  const n=Object.assign(document.createElement(tag),props);
  if(hint)describe(n,hint);
  n.append(...kids.filter(k=>k!=null));
  return n;
}
// Line icons from Lucide (ISC licence), drawn here because the page loads nothing from elsewhere.
const ICONS={start:["M12 8v8","M8 12h8","M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0"],analyzed:["M22 12h-6l-2 3h-4l-2-3H2","M5.500 5 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.500-7z"],approved:["M20 6 9 17l-5-5"],
  applied:["M4 4v16","M9 4v16","M14 4l5 16"],flagged:["M12 7v6","M12 16.500v.1","M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0"],"":["M4 6h16","M4 12h16","M4 18h16"],arrow:["M5 12h14","M13 6l6 6-6 6"],
  folder:["M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-8l-2-3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2z"],names:["M4 7h10","M18 7h2","M4 17h2","M10 17h10","M18 7a2 2 0 1 1-4 0 2 2 0 0 1 4 0","M10 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0"],
  workflows:["M6 3v12","M18 9a9 9 0 0 1-9 9","M21 6a3 3 0 1 1-6 0 3 3 0 0 1 6 0","M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0"],people:["M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2","M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0"],
  skipped:["M5 4l10 8-10 8z","M19 5v14"],quarantined:["M3 4h18v5H3z","M5 9v11h14V9","M10 13h4"],trashed:["M3 6h18","M8 6V4h8v2","M6 6l1 14h10l1-14"],missing:["M9.500 9a2.500 2.500 0 1 1 3.500 2.300c-.7.300-1 .8-1 1.700","M12 16.500v.1","M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0"],
  pending:["M12 7v5l3 2","M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0"]};ICONS.groups=ICONS.folder;ICONS.error=ICONS.flagged;
function icon(name){
  const NS="http://www.w3.org/2000/svg",svg=document.createElementNS(NS,"svg");
  for(const [k,v] of Object.entries({viewBox:"0 0 24 24",class:"icon","aria-hidden":"true"}))svg.setAttribute(k,v);
  svg.append(...ICONS[name].map(d=>{const path=document.createElementNS(NS,"path");path.setAttribute("d",d);return path}));return svg;
}
/** A path that breaks after _ and / only, with the name of the file standing out. */
function pathName(path){
  const cut=path.lastIndexOf("/")+1,soft=text=>text.split(/(?<=[_/])/).flatMap(part=>[part,el("wbr")]);
  return [el("span",{},...soft(path.slice(0,cut))),el("b",{},...soft(path.slice(cut)))];
}
const BUSY="busy";  // stays until the next message, because the work still runs
function say(text,sticky=false){
  const m=$("msg");clearTimeout(msgTimer);
  if(!text){m.replaceChildren();return}
  m.replaceChildren(text,...(sticky===true?[el("button",{type:"button",textContent:"Dismiss",onclick:()=>m.replaceChildren()})]:[]));
  if(!sticky)msgTimer=setTimeout(()=>m.replaceChildren(),6000);
}
const edited=()=>dirty||!!$("f-newtag")?.value.trim();  // a tag that was typed but not added yet counts too
function canLeave(){
  if(!edited())return true;
  if(!confirm("Discard unsaved edits to this item?"))return false;
  dirty=false;detail();return true;
}
addEventListener("beforeunload",e=>{if(edited())e.preventDefault()});
// The button behind the current action, if a button started it.
for(const type of ["click","keydown"])document.addEventListener(type,e=>{pressed=type==="click"?e.target.closest("button"):null},true);

class Busy extends Error{}
const stillBusy=()=>new Busy(Date.now()-writing>700?"Still working on the last change. Try again when it is done":"");
/** One change at a time: a second one is not sent, and the button that started it stays disabled until the answer is there. */
async function change(send){
  if(writing)throw stillBusy();
  const b=pressed,focused=b&&document.activeElement===b;
  writing=Date.now();if(b)b.disabled=true;
  try{return await send()}finally{
    writing=0;
    if(b&&!held.has(b.id)){b.disabled=false;if(focused&&document.activeElement===document.body)b.focus()}
  }
}
const api=(path,body)=>body===undefined?request(path):change(()=>request(path,body));
async function request(path,body){
  const headers={};
  if(token)headers["X-Sorta-Token"]=token;
  if(body!==undefined)headers["Content-Type"]="application/json";
  const r=await fetch(path,{method:body!==undefined?"POST":"GET",headers,body:body!==undefined?JSON.stringify(body):undefined})
    .catch(()=>{throw new Error("Sorta is not running. Start it again with: sorta review")});
  const data=await r.json();
  if(!r.ok)throw new Error(data.error);
  if(body!==undefined&&side&&CHANGES_SETUP.test(path))refreshUnder();
  return data;
}
const guard=fn=>async(...a)=>{try{return await fn(...a)}catch(e){if(e.message||!(e instanceof Busy))say(e.message,!(e instanceof Busy))}};
const preview=f=>{
  const label=f.kind==="folder"?`FOLDER${f.file_count?` (${f.file_count})`:""}`:f.name.split(".").pop().toUpperCase();
  const words=f.excerpt||f.opening,none=()=>{
    if(!words)return el("div",{className:"thumb",textContent:label});
    const sheet=el("div",{className:"sheet"},el("span",{textContent:label}),el("p",{textContent:words}));sheet.setAttribute("aria-hidden","true");
    return el("div",{className:"thumb paper"},sheet);  // the title below names the document
  };
  if(f.kind==="folder"||(f.kind==="document"&&!/\.pdf$/i.test(f.name)))return none();
  const q=token?`?t=${encodeURIComponent(token)}`:"";
  const i=el("img",{className:"thumb",alt:"",loading:"lazy",src:`/api/files/${f.id}/preview${q}`});
  i.onerror=()=>i.replaceWith(none());
  return i;
};
const queue=()=>status==="flagged"?"status:analyzed issue:any":status?"status:"+status:"";
/** What the user looks for: the chosen filters and the typed words. */
const wantedText=()=>[...filters,$("q").value.trim()].filter(Boolean).join(" ");
const query=()=>[wantedText(),queue()].filter(Boolean).join(" ");

/** Queue, search and order live in the address, so that a reload keeps them. Built from scratch: the token never gets in.
    Another list is a new step for the Back button of the browser; `listed` is null while no list was remembered. */
let address="/",listed=null,returning=false;
function remember(){
  if(returning)return;
  const p=new URLSearchParams(),queue=pane||status||"all",q=$("q").value.trim(),order=$("order").value;
  if(queue!=="analyzed")p.set("queue",queue);
  if(q)p.set("q",q);
  for(const f of filters)p.append("filter",f);
  if(order!=="relevance")p.set("order",order);
  if(view!=="one")p.set("view",view);
  if(side&&side!=="new-group")p.set("setup",side);
  address=String(p)?`/?${p}`:"/";
  history[listed!==null&&listed!==queue?"pushState":"replaceState"](null,"",address);
  listed=queue;
}
/** `append` shows one more page, `keep` reloads as many items as are shown now. */
async function load({append=false,keep=false}={}){
  remember();setButtons();
  const mine=++seq,other=shown.q!==query();
  // The items of another list must not stay under the new title, nor its buttons.
  const slow=other?setTimeout(()=>{if(mine===seq)noList("Loading…")},150):0;
  try{await fetchList(mine,append,keep)}
  catch(e){
    if(mine!==seq)return;
    if(other)noList("This list could not be loaded.",el("button",{type:"button",textContent:"Try again",hint:"Load this list again",onclick:guard(()=>refresh(false))}));
    throw e;
  }finally{clearTimeout(slow)}
}
function noList(text,...more){
  files=[];elsewhere=0;shown={q:null,total:0,confident:0};picked.clear();$("more").hidden=true;drawPicked();
  $("grid").replaceChildren(el("p",{className:"dim",textContent:text}),...more);arrange();
}
async function fetchList(mine,append,keep){
  const order=$("order").value,text=wantedText(),wanted=query(),q=encodeURIComponent(wanted);
  const want=append?files.length+PAGE:keep?Math.max(PAGE,files.length):PAGE;
  let got=append?files:[],total,sure=0,more=0;
  do{
    const page=await api(`/api/files?order=${order}&offset=${got.length}&limit=${Math.min(MAX_PAGE,want-got.length)}&q=${q}`);
    if(mine!==seq)return;
    total=page.total;sure=page.confident;got=got.concat(page.files);
    if(!page.files.length)break;
  }while(got.length<Math.min(want,total));
  if(!total&&text&&status){
    more=(await api(`/api/files?limit=1&q=${encodeURIComponent(text)}`)).total;
    if(mine!==seq)return;
  }
  if(shown.q!==wanted)picked.clear();  // another list or search: nothing hidden stays selected
  else if(picked.size){
    const still=new Set((await api("/api/ids?q="+q)).ids);if(mine!==seq)return;
    for(const id of picked)if(!still.has(id))picked.delete(id);
  }
  if(!append){const found=await api("/api/facets?q="+encodeURIComponent(queue()));if(mine!==seq)return;drawFilters(found)}
  files=got;elsewhere=more;shown={q:wanted,total,confident:sure};
  $("total").textContent=items(total);drawView();
  $("more").hidden=!!pane||files.length>=total;
  if(current&&!files.some(f=>f.id===current.id)&&!edited()&&!advancing&&!pane){current=null;detail()}
  draw();openFirst(mine);
}
const desk=()=>view==="one"&&!narrow.matches&&!pane&&files.length>0;
/** Put the parts of the page where the view wants them. The picture is moved and not drawn again, so that typed text stays. */
function arrange(){
  const on=desk(),picture=$("picture"),body=document.body.classList;
  body.toggle("desk",on);body.toggle("alone",!current&&!on);$("stage").hidden=!on;
  if(picture&&on&&picture.parentNode!==$("stage"))$("stage").replaceChildren(picture);
  if(picture&&!on&&$("stage").contains(picture))$("detail").querySelector(".change").before(picture);
  for(const name of ["one","list"])$("view-"+name).ariaPressed=String(view===name);
}
/** One at a time starts with the first item. A click that was faster wins. */
const openFirst=guard(async mine=>{
  if(!desk()||current||advancing)return;
  const first=await request("/api/files/"+files[0].id);
  if(mine!==seq||current||!desk())return;
  dirty=false;current=first;detail();markCurrent();
});
for(const name of ["one","list"])$("view-"+name).onclick=()=>{if(view===name)return;view=name;remember();draw();openFirst(seq);cardOf(current?.id)?.scrollIntoView({block:"nearest",inline:"nearest"})};
const boxOf=id=>[...document.querySelectorAll(".pick")].find(n=>n.dataset.id===String(id));
const cards=()=>[...document.querySelectorAll(".card")],cardOf=id=>cards().find(c=>c.dataset.id===String(id));
function markCurrent(){for(const c of cards()){const on=c.dataset.id===String(current?.id);c.classList.toggle("on",on);c.ariaPressed=String(on)}}
function draw(){
  const at=document.activeElement,had=$("grid").contains(at),place=cards().indexOf(at),rows=!desk();arrange();
  $("grid").replaceChildren(...files.map(f=>{
    const card=el("button",{type:"button",className:"card",onclick:guard(()=>openItem(f.id))},preview(f),
      el("div",{className:"info"},el("strong",{textContent:f.title||f.name}),
        el("div",{className:"dim",textContent:rows?f.was:[f.date,f.category].filter(Boolean).join(", ")}),
        f.issue?el("div",{className:"dim bad",textContent:f.issue_note}):f.error?el("div",{className:"dim bad",textContent:f.error}):f.confidence==="low"?el("div",{className:"dim bad",textContent:"Low confidence"}):null),
      ...(rows&&f.goes?[icon("arrow"),el("div",{className:"goes"},...pathName(f.goes))]:[]));
    card.dataset.id=f.id;
    const box=el("input",{type:"checkbox",className:"pick",checked:picked.has(f.id),ariaLabel:`Select ${f.title||f.name}`,onclick:e=>pick(f.id,box.checked,e.shiftKey)});
    box.dataset.id=f.id;
    const ok=rows&&["analyzed","skipped"].includes(f.status)?el("button",{type:"button",id:"ok-"+f.id,className:"ok",ariaLabel:`Approve ${f.title||f.name}`,hint:"Mark it as ready for the library. No file moves yet",onclick:()=>approveRow(f.id)},icon("approved")):null;
    return el("div",{className:"cell"},card,box,...(ok?[ok]:[]));
  }));
  drawPicked();
  if(!files.length){
    const label=STATUSES.find(([key])=>key===status)[1];
    const empty=elsewhere?`Nothing in ${label}. ${elsewhere} match${elsewhere===1?"":"es"} in all items.`:wantedText()?"Nothing matches.":STATUSES.find(([key])=>key===status)[4];
    $("grid").append(el("p",{className:"dim",textContent:empty}));
    if(status==="analyzed"&&!elsewhere&&!wantedText())$("grid").append(el("button",{type:"button",className:"main",textContent:"Choose a folder",hint:"Point Sorta at a folder and choose what to do with it",onclick:guard(()=>openStart())}));
    if(elsewhere)$("grid").append(el("button",{type:"button",textContent:"Show all matches",hint:"Search all items, whatever their status",onclick:guard(async()=>{status="";await refresh(false)})}));
  }
  markCurrent();
  if(had)(at.className==="pick"&&boxOf(at.dataset.id)||cardOf(at.dataset.id)||cards()[Math.min(Math.max(place,0),files.length-1)])?.focus({preventScroll:true});
}

/** Approve from the list, and go on with the row that takes its place. */
async function approveRow(id){
  const place=files.findIndex(f=>f.id===id);
  await batch("ok-"+id,"/api/batch","Approving",r=>`${r.changed} approved`,()=>({ids:[id],action:"approve"}))();
  if(document.activeElement===document.body)cards()[Math.min(place,files.length-1)]?.focus({preventScroll:true});
}
function navBtn(key,props,...kids){
  const b=el("button",{type:"button",...props},...kids);
  b.dataset.navKey=key;
  return b;
}
const sideBtn=(key,label,hint,open,note="")=>navBtn("pane:"+key,{hint,className:side===key?"open":"",ariaExpanded:String(side===key),onclick:guard(()=>side===key?closeSide():open())},el("span",{},icon(key),label),el("span",{textContent:note}));
const paneBtn=(key,label,hint,open,note="")=>navBtn("pane:"+key,{hint,className:pane===key?"on":"",ariaCurrent:pane===key?"page":"",onclick:guard(()=>open())},el("span",{},icon(key),label),el("span",{textContent:note}));
async function overview(){
  const focusedKey=document.activeElement?.closest?.("#nav")?document.activeElement.dataset.navKey:null;
  const o=await api("/api/overview"),all=Object.entries(o.counts).reduce((a,[k,n])=>["flagged","trashed","missing"].includes(k)?a:a+n,0),nav=[
    paneBtn("start","Start","Choose a folder and what to do with it",openStart)];
  for(const [key,label,hint] of STATUSES){
    const isQ=key==="quarantined";
    const n=isQ?(o.set_aside||0):(key?o.counts[key]||0:all);
    if(!n&&["pending","error","skipped","quarantined","trashed","missing"].includes(key))continue;
    const on=isQ?pane==="quarantined":(key===status&&!pane);
    nav.push(navBtn("status:"+key,{hint,className:on?"on":"",ariaCurrent:on?"page":"",onclick:guard(async()=>{
      if(!canLeave())return;
      if(isQ){await openQuarantined()}else{status=key;showPeople(false);await refresh(false)}
    })},el("span",{},icon(key),label),el("span",{textContent:n})));
  }
  nav.push(
    el("h2",{className:"setup",textContent:"Set up"}),
    sideBtn("groups","Groups","Add or describe the groups that items are sorted into",openGroups,o.moves?`${o.moves} to move`:""),
    sideBtn("names","File names","Choose how files and folders in the library are named",openNames),
    sideBtn("workflows","Workflows","Your own rules for names and folders, and taking them to another computer",openWorkflows),
    sideBtn("people","People (faces)","Name the faces in your photos",openPeople));
  people.clear();for(const [n] of o.facets.person)people.add(n);
  $("queues").replaceChildren(...nav);
  if(focusedKey){
    const target=[...$("nav").querySelectorAll("button")].find(b=>b.dataset.navKey===focusedKey);
    if(target)target.focus();
  }
  last=o;drawView();
}
function setButtons(){
  const other=shown.q!==query();  // the list on its way is not the one shown
  const off={apply:other||status!=="approved"||!shown.total,undo:!last.undoable||working>0,confident:other||!shown.confident};
  for(const id in off)$(id).disabled=off[id]||held.has(id);
  $("undo").textContent=last.undo_work?`Undo ${last.undo_work}`:"Undo";
}
const FACETS={type:"Type",year:"Year",org:"Organization",person:"Person",place:"Place",topic:"Topic",event:"Event"};
/** One list to filter by, with what occurs in the open list, and a chip for each filter in use. */
function drawFilters(found){
  const s=$("filter"),chips=$("chips"),name=f=>{const i=f.indexOf(":");return `${FACETS[f.slice(0,i)]}: ${f.slice(i+1)}`};
  const at=chips.contains(document.activeElement);
  s.replaceChildren(el("option",{value:"",textContent:"Filter",hidden:true}),...Object.entries(FACETS).flatMap(([facet,group])=>found[facet].filter(([n])=>!filters.has(`${facet}:${n}`)).map(([n,times])=>{
    const o=el("option",{value:`${facet}:${n}`,textContent:n});Object.assign(o.dataset,{group,note:times});return o})));
  s.disabled=s.options.length<2;chips.hidden=!!pane||!filters.size;
  const drop=f=>guard(async()=>{f?filters.delete(f):filters.clear();await refresh(false)});
  chips.replaceChildren(...[...filters].map(f=>el("button",{type:"button",textContent:name(f)+" ×",ariaLabel:`Remove the filter ${name(f)}`,hint:"Stop filtering by this",onclick:drop(f)})),
    ...(filters.size>1?[el("button",{type:"button",className:"link",textContent:"Clear filters",hint:"Show the whole list again",onclick:drop()})]:[]));
  if(at)(chips.querySelector("button")||s).focus({preventScroll:true});
}
$("filter").onchange=guard(async()=>{const f=$("filter").value;if(!f)return;filters.add(f);$("filter").selectedIndex=0;await refresh(false);$("filter").focus({preventScroll:true})});
function pick(id,on,range){
  const order=files.map(f=>f.id),a=order.indexOf(pickedFrom),b=order.indexOf(id);
  for(const x of range&&a>=0?order.slice(Math.min(a,b),Math.max(a,b)+1):[id])on?picked.add(x):picked.delete(x);
  pickedFrom=id;drawPicked();
}
/** Show what is selected, and offer the operations that fit it, each with the number of items it changes. */
const drawPicked=guard(async()=>{
  for(const n of document.querySelectorAll(".pick"))n.checked=picked.has(Number(n.dataset.id));
  const all=$("pick-all"),mine=++asking,ids=[...picked];
  all.checked=!!ids.length&&ids.length>=shown.total;all.indeterminate=!!ids.length&&!all.checked;
  $("total").textContent=ids.length?`${ids.length} of ${items(shown.total)} selected`:`Select all ${items(shown.total)}`;
  if(!ids.length){$("selection").replaceChildren();drawView();return}
  const box=$("selection"),at=()=>box.contains(document.activeElement)?document.activeElement.id:null,was=at();
  for(const b of box.querySelectorAll("button"))b.disabled=true;  // their numbers are of the selection before
  const can=await request("/api/selection",{ids});  // it only counts, so it needs no turn among the changes
  if(mine!==asking)return;
  const focus=at()||(document.activeElement===document.body?was:null),typed=$("p-tag")?.value||"";
  const send=(id,doing,done,body)=>batch(id,"/api/batch",doing,done,()=>({ids:[...picked],...body}))  /* what is ticked at that moment */;
  const act=(id,n,label,hint,onclick,className="")=>n?el("button",{type:"button",id,className,textContent:label,hint,onclick}):null;
  const choose=(id,label,values,hint,go)=>{if(!values.length)return null;const s=el("select",{id,ariaLabel:label,hint,onchange:()=>go(s.value)()},el("option",{value:"",textContent:label+"…",hidden:true}),...values.map(value=>el("option",{value,textContent:value})));return s};
  const tag=el("input",{id:"p-tag",value:typed,placeholder:"Add tag, e.g. topic:garden",ariaLabel:"Add a tag to the selected items",hint:"Press Enter to add the tag to the selected items"});
  tag.onkeydown=e=>{if(e.key==="Enter"&&tag.value.trim()&&!held.has("p-tag")){const value=tag.value.trim();tag.value="";send("p-tag","Adding the tag",r=>`Tag added to ${items(r.changed)}`,{action:"tag",tag:value})()}};
  const toGroup=value=>send("p-group","Changing the group",r=>`${items(r.changed)} now in ${value}`,{action:"group",group:value});
  const regroup=choose("p-group","Change group",can.group?can.groups:[],"Put the selected items into another group. Files in the library move to its folder",toGroup);
  if(regroup)offerNew(regroup,()=>can.sections,name=>toGroup(name)());
  const rows=[
    [act("p-approve",can.approve,`Approve ${can.approve}`,"Mark the selected items as ready for the library. No file moves yet",send("p-approve","Approving",r=>`${r.changed} approved`,{action:"approve"}),"main"),
     act("p-skip",can.skip,`Skip ${can.skip}`,"Leave the selected items where they are",send("p-skip","Skipping",r=>`${r.changed} skipped`,{action:"skip"})),
     act("p-review",can.review,`Back to review ${can.review}`,"Take back the approval or the skip",send("p-review","Taking back",r=>`${r.changed} back in To review`,{action:"review"})),
     act("p-copy",can.library,`Copy ${can.library} to library`,"Approve the selected items and copy them into the library. The originals stay. You can undo this",send("p-copy","Copying",r=>`${r.applied} copied into the library`,{action:"library",move:false})),
     act("p-move",can.library,`Move ${can.library} to library`,"Approve the selected items and move the originals into the library. You can undo this",send("p-move","Moving",r=>`${r.applied} moved into the library`,{action:"library",move:true}))],
    [regroup,
     can.group&&!can.groups.length?el("span",{className:"dim",textContent:"To change the group, select only documents or only videos."}):null,
     tag,choose("p-untag","Remove tag",can.tags,"Take a tag off the selected items",value=>send("p-untag","Removing the tag",r=>`${value} removed from ${items(r.changed)}`,{action:"untag",tag:value}))],
    [act("p-rename",can.rename,`Rename ${can.rename}…`,"First shows the new names. The files stay in their folders",()=>renameSheet(ids)),
     act("p-aside",can.aside,`Set aside ${can.aside}`,"Move the originals to _To Verify, to look at them later. You can undo this",send("p-aside","Setting aside",r=>`${r.moved} set aside`,{action:"aside"})),
     act("p-trash",can.trash,`Move originals of ${can.trash} to Trash…`,"First shows the files, and which have a copy in the library",()=>trashSheet({ids}),"danger"),
     el("button",{type:"button",id:"p-clear",className:"quiet",textContent:"Clear selection",hint:"Select nothing. Shortcut: Esc",onclick:clearPicked})]];
  box.replaceChildren(...rows.map(r=>r.filter(Boolean)).filter(r=>r.length).map(r=>el("div",{className:"row"},...r)));
  drawView();if(focus)($(focus)||$("p-clear")).focus({preventScroll:true});
});
function clearPicked(){const inside=$("selection").contains(document.activeElement);picked.clear();drawPicked();if(inside)$("pick-all").focus()}
$("pick-all").onclick=guard(async()=>{
  if(picked.size>=shown.total)picked.clear();
  else for(const id of (await api("/api/ids?q="+encodeURIComponent(shown.q))).ids)picked.add(id);
  drawPicked();
});
/** A question in a sheet: what will happen to which files. Cancel has the focus. */
function sheet(title,parts,button){
  const box=$("plan"),cancel=el("button",{type:"button",textContent:button?"Cancel":"Close",onclick:()=>box.close()});
  box.setAttribute("aria-labelledby","plan-title");
  box.replaceChildren(el("h3",{id:"plan-title",textContent:title}),...parts,el("div",{className:"row end"},cancel,...(button?[button]:[])));
  box.showModal();cancel.focus();return box;
}
const listOf=(rows,line)=>el("div",{className:"list"},...rows.slice(0,300).map(line),rows.length>300?el("p",{className:"dim",textContent:`and ${rows.length-300} more`}):"");
const renameSheet=guard(async ids=>{
  if(!canLeave())return;
  const plan=await request("/api/batch/names",{ids});
  const go=el("button",{type:"button",className:"main",textContent:`Rename ${count(plan.length,"file")}`,hint:"You can undo this",onclick:()=>{$("plan").close();batch("p-rename","/api/batch","Renaming",r=>`${r.renamed} renamed. Undo restores the old names`,()=>({ids,action:"rename"}))()}});
  sheet(`Rename ${count(plan.length,"file")}?`,[el("p",{textContent:"The files stay in their folders. The names come from your patterns and rules."}),
    listOf(plan,i=>el("p",{},el("b",{textContent:i.new}),el("br"),el("span",{className:"dim",textContent:`Now ${i.old} in ${i.folder}`})))],go);
});
/** Ask before originals go to the Trash: one file of each item, or the particular files given. Identical copies stay unless
    their box is ticked, and files without another copy go only when theirs is. */
const trashSheet=guard(async what=>{
  if(!canLeave())return;
  const plan=await request("/api/trash/plan",what),safe=plan.filter(i=>i.copy),alone=plan.filter(i=>!i.copy);
  const line=i=>el("p",{},el("b",{textContent:i.title}),el("br"),el("span",{className:"dim",textContent:i.paths[0]}),
    ...(i.copy?[el("br"),el("span",{className:"dim",textContent:`Stays: ${i.copy}${i.others.length>(i.filed?0:1)?` and ${count(i.others.length-(i.filed?0:1),"more copy","more copies")}`:""}`})]:[]));
  const twins=what.ids?plan.filter(i=>i.others.length):[],extra=twins.reduce((n,i)=>n+i.others.length,0),last=twins.filter(i=>!i.filed);
  if(!plan.length)return void sheet("No originals to move",[el("p",{textContent:"The originals of these items are already gone from their folders, or were moved into the library."})]);
  const agree=el("input",{type:"checkbox",id:"t-alone",onchange:()=>label()}),copies=el("input",{type:"checkbox",id:"t-copies",onchange:()=>label()});
  const go=el("button",{type:"button",id:"t-go",className:"danger",hint:"You can undo this until the Trash is emptied",onclick:()=>{
    const chosen=[...safe,...(agree.checked?alone:[])],agreed=[...(agree.checked?alone:[]),...(copies.checked?last:[])].map(i=>i.key);
    const body=what.ops?{ops:chosen.map(i=>i.key)}:{files:chosen.map(i=>({id:i.key,paths:[...i.paths,...(copies.checked?i.others:[])]}))};
    $("plan").close();batch("p-trash","/api/trash","Moving to Trash",r=>`${count(r.trashed,"file")} moved to the Trash`,()=>({...body,alone:agreed}))()}});
  const label=()=>{const n=safe.length+(agree.checked?alone.length:0)+(copies.checked?extra:0);go.disabled=!n;go.textContent=`Move ${count(n,"file")} to Trash`};label();
  sheet("Move originals to the Trash?",[el("p",{textContent:"Undo puts them back until you empty the Trash. Library files stay."}),
    ...(safe.length?[el("h4",{textContent:`${count(safe.length,"file")} with another copy`}),el("p",{className:"dim",textContent:"Sorta checks each copy again first, and leaves the original in place if the copy is not identical."}),listOf(safe,line)]:[]),
    ...(extra?[el("label",{className:"tick"},copies,el("span",{textContent:`Also move ${count(extra,"identical copy","identical copies")} of these files.${last.length?` After you empty the Trash, nothing remains of ${items(last.length)}.`:""}`}))]:[]),
    ...(alone.length?[el("h4",{textContent:`${count(alone.length,"file")} without another copy`}),el("label",{className:"tick"},agree,el("span",{textContent:"Move these too. After you empty the Trash, they are gone for good."})),listOf(alone,line)]:[])],go);
});
/** The title of the list, what it is for, and the actions for exactly the items in it. */
function drawView(){
  const [,label,,about]=STATUSES.find(([key])=>key===status),n=shown.total,move=$("apply-mode").value==="move",searched=!!wantedText();
  const waiting=last.counts?.approved||0,sure=$("confident"),apply=$("apply"),next=$("next");
  $("view-title").textContent=label;
  sure.hidden=status!=="analyzed"||!shown.confident;apply.hidden=$("apply-mode").hidden=status!=="approved"||!n;$("triage").hidden=status!=="flagged";
  $("actions").hidden=picked.size>0||[...$("actions").children].every(x=>x.hidden);$("selection").hidden=!picked.size;$("bar").hidden=!!pane||!n&&!searched;
  sure.textContent=`Approve ${shown.confident} the AI is sure about…`;describe(sure,"First shows which items these are. No files move yet");
  apply.textContent=`${move?"Move":"Copy"} ${items(n)} to library`;describe(apply,`${move?"Move":"Copy"} the ${items(n)} in this list into the library. You can undo this`);
  const ready=!n?"":move?`Ready. The originals leave their folders and go to ${last.library||"the library"}.`:`Ready. Copies go to ${last.library||"the library"}, and the originals stay where they are.`;
  $("view-text").textContent=(status==="approved"?ready:about)+(searched&&n&&["analyzed","approved"].includes(status)?" The button covers only the items you see here.":"");
  document.body.classList.toggle("picking",picked.size>0);
  next.hidden=status!=="analyzed"||!waiting||picked.size>0;next.firstElementChild.textContent=`Next step: ${items(waiting)} approved, not in the library yet.`;
  setButtons();
}
/** After a change the list keeps its length and place; a new search or queue starts at the top. */
const refresh=(keep=true)=>Promise.all([pane==="quarantined"?loadQuarantined():pane==="start"?api("/api/start").then(s=>drawWork(s.job)):load({keep}),overview()]);

async function show(id){
  if(current?.id!==id){if(!canLeave())return;drawing=false}
  const other=current?.id!==id;
  dirty=false;const got=await api("/api/files/"+id);
  // The item may be open by now, as the first one opens by itself. It is then drawn again only if it changed, and never over typed text.
  if(current?.id===id&&(edited()||JSON.stringify(got)===JSON.stringify(current)))return;
  current=got;detail();markCurrent();
  if(other)$("detail").scrollTop=0;
}
/** Show an item because the user asked for it. In a narrow window its details then cover the list. */
async function openItem(id){
  const from=pressed;
  if(current?.id!==id||!edited())await show(id);
  if(current?.id!==id)return;
  opener=from;
  if(narrow.matches){closeSide(false);cover(true);$("back").focus()}
}
function cover(on){
  document.body.classList.toggle("reading",on);
  rest();
}
narrow.onchange=()=>{cover(document.body.classList.contains("reading")&&narrow.matches);draw()};
function closeDetails(){
  if(!document.body.classList.contains("reading")){if(document.activeElement===document.body)document.querySelector("#nav [aria-current=page]")?.focus();return}
  cover(false);
  const card=pane?null:cardOf(current?.id),to=card||(opener?.isConnected?opener:pane?$("people").querySelector("button"):cards()[0]);
  to?.focus({preventScroll:true});card?.scrollIntoView({block:"nearest"});
}
const nothingOpen=()=>[el("p",{className:"dim",textContent:"Select an item to see its details."}),el("h2",{textContent:"Keyboard"}),
  el("div",{className:"keys dim"},...[["J, K","next, previous"],["A","approve"],["S","skip"],["X","tick"],["/","search"],["⌘ Z or Ctrl Z","undo"]].flatMap(([k,what])=>[el("kbd",{textContent:k}),el("span",{textContent:what})]))];
$("detail").replaceChildren(...nothingOpen());
/** Close the details beside the list. */
function leaveDetails(){
  if(!canLeave())return;
  if(document.body.classList.contains("reading"))return closeDetails();
  const card=cardOf(current?.id);current=null;detail();markCurrent();card?.focus({preventScroll:true});
}
/** What is around the new place of an item in the library now. */
function placeBox({folders,before,after},target){
  const file=name=>el("li",{className:"file",textContent:name}),inside=[before&&file(before),el("li",{className:"lands"},icon("arrow"),el("span",{},...pathName(target.split("/").pop()))),after&&file(after)].filter(Boolean);
  return [el("h2",{textContent:"Its place in your library"}),el("ul",{id:"f-place"},...(folders.length?folders.flatMap(d=>[el("li",{className:d.here?"here":""},icon("folder"),el("span",{textContent:d.name}),el("span",{className:"dim",textContent:d.files||(d.here?"new":"0")})),...(d.here?inside:[])]):inside))];
}
function detail(){
  $("stage").replaceChildren();
  const f=current,box=$("detail"),at=box.contains(document.activeElement)?document.activeElement:null;
  if(!f){box.replaceChildren(...nothingOpen());arrange();if(at||document.body.classList.contains("reading"))closeDetails();return}
  const filed=f.status==="applied",markDirty=()=>{dirty=true};
  const field=(name,node)=>{node.id="f-"+name;node.addEventListener("input",markDirty);node.addEventListener("change",markDirty);return node};
  const tags=el("div",{id:"tags"},...f.tags.map(t=>el("button",{type:"button",textContent:t+" ×",hint:"Remove this tag",onclick:guard(()=>save({tags:f.tags.filter(x=>x!==t)}))})));
  const add=el("input",{id:"f-newtag",placeholder:"Add tag, e.g. topic:garden or org:acme",ariaLabel:"Add tag",hint:"Press Enter to add the tag. Approve and Save add it too"});
  add.onkeydown=guard(async e=>{if(e.key==="Enter"&&add.value.trim()){await save({});$("f-newtag").focus()}});
  const cat=field("category",el("select",{disabled:!f.category||["quarantined","trashed","missing"].includes(f.status)},...(f.category&&!f.categories.includes(f.category)?[f.category]:[]).concat(f.categories).map(c=>el("option",{textContent:c,value:c,selected:c===f.category}))));
  offerNew(cat,()=>sectionsOf(f.kind),name=>{
    const s=$("f-category");if(current?.id!==f.id||!s)return;
    if(![...s.options].some(o=>o.value===name))s.append(el("option",{value:name,textContent:name}));
    s.value=name;s.dispatchEvent(new Event("change",{bubbles:true}));s.focus();say(`${name} is chosen here. Approve or Save to keep it`);
  });
  const source={content:"from the text",metadata:f.kind==="video"?"from the video":"from the photo",filename:"from the file name",modified:"from the file's change date",user:"set by you"}[f.date_source]||"not known yet";
  const facts=Object.entries(f.meta).map(([k,v])=>`${k}: ${v}`).join(", ");
  const ready=["analyzed","approved","skipped"].includes(f.status);
  const first=[ready&&f.status!=="approved"?el("button",{type:"button",id:"approve",className:"main",textContent:"Approve",hint:"Save your edits and mark it as ready for the library. No file moves yet. Shortcut: A",onclick:press("approved"),ariaDisabled:resting?"true":null}):null,
      f.status==="approved"?el("button",{type:"button",id:"unapprove",textContent:"Back to review",hint:"Save your edits and take the approval back",onclick:press("analyzed"),ariaDisabled:resting?"true":null}):null,
      ready&&f.status!=="skipped"?el("button",{type:"button",id:"skip",textContent:"Skip",hint:"Save your edits and leave the file where it is. Shortcut: S",onclick:press("skipped"),ariaDisabled:resting?"true":null}):null].filter(Boolean);
  const decisions=el("div",{className:"decisions"},first.length?el("div",{className:"row"},...first):"",el("div",{className:"row"},...[
      el("button",{type:"button",textContent:"Save",hint:filed?"Save your edits. A new group moves the file to that folder":"Save your edits without approving",onclick:guard(async()=>{await save({});say("Saved")})}),
      f.kind==="folder"&&!filed?el("button",{type:"button",textContent:"Split into files",hint:"List each file in this folder as its own item. The files stay where they are",onclick:guard(async()=>{if(!canLeave())return;const r=await api(`/api/files/${f.id}/split`,{});current=null;detail();await refresh();say(`Split folder into ${r.new+r.duplicate+r.unchanged} files`)})}):null,
      f.paths.length===1?el("button",{type:"button",id:"trash",className:"danger",textContent:"Original to Trash…",hint:"First shows the file, and whether there is another copy",onclick:()=>trashSheet({ids:[f.id]})}):null,
      f.status==="missing"?null:el("button",{type:"button",textContent:f.finder?"Show in Finder":"Show in folder",hint:"Open the folder that holds this file",onclick:guard(()=>api(`/api/files/${f.id}/reveal`,{}))})].filter(Boolean)));
  box.replaceChildren(...[el("button",{type:"button",id:"back",textContent:"Back",hint:"Return to the list",onclick:leaveDetails}),el("div",{id:"picture"},markable(f)),
    el("div",{className:"change"},...(f.paths.length&&!filed&&f.status!=="quarantined"?[el("h2",{className:"now",textContent:`Now in ${f.paths[0].split("/").slice(-2,-1)[0]||"/"}`}),el("div",{className:"path old",textContent:f.paths[0].split("/").pop()})]:[]),
    ready?withSet(el("h2",{textContent:"Will go to"}),"Make a rule…","Name and place files like this one your own way",()=>openRuleFor(f)):el("h2",{textContent:filed?"In the library at":f.status==="quarantined"?"Set aside at":f.status==="trashed"?"In the Trash at":f.status==="missing"?"Last seen at":"Will go to"}),el("div",{id:"f-target",className:"path"},...(f.target?pathName(f.target):["Not analyzed yet"]))),
    f.issue?el("p",{className:"bad",textContent:f.issue_note}):null,
    f.error&&f.error!==f.issue_note?el("p",{className:"bad",textContent:f.error}):null,
    f.issue&&f.status==="analyzed"?el("button",{type:"button",textContent:"Not a problem",hint:"Take it off the Problems list and do not list it again",onclick:guard(()=>save({keep:true}))}):null,
    el("label",{textContent:"Title"},field("title",el("input",{value:f.title}))),
    withSet(el("label",{textContent:"Group"},cat),"Edit groups…","Describe, add or check groups, beside this item",openGroups),
    el("label",{textContent:`Date (${source})`},field("date",el("input",{type:"date",value:f.date,disabled:filed}))),
    f.file_name?withSet(el("label",{textContent:"New file name"},field("file",el("input",{value:f.file_name,spellcheck:false}))),"Name patterns…","How Sorta makes this name from date, title, type and so on",openNames):null,
    ...(f.place?placeBox(f.place,f.target):[]),
    el("label",{textContent:"Summary"},field("summary",el("textarea",{value:f.summary,rows:3}))),
    el("h2",{textContent:"Tags"}),tags,add,
    f.status==="quarantined"?el("button",{type:"button",textContent:"Put back",hint:"Return it to its original folder and do not list it as a problem again",onclick:guard(async()=>{if(!canLeave())return;const r=await api(`/api/files/${f.id}/put-back`,{});say(r.errors.length?r.errors[0][1]:"Back in its original place",r.errors.length>0);await show(f.id);await refresh()})}):null,
    f.proposed?el("p",{textContent:`Suggested group: ${f.proposed}. ${f.proposed_note} Decide under Groups.`}):null,
    f.kind==="folder"&&f.entries?.length?el("details",{},el("summary",{textContent:`Files inside (${f.entries.length})`}),el("pre",{textContent:f.entries.map(e=>e.path).join("\n")})):null,
    ...faceBox(f),
    f.paths.length?el("h2",{textContent:f.paths.length>1?`Original (${f.paths.length} identical copies)`:"Original"}):null,...f.paths.map(p=>f.paths.length>1?el("div",{className:"copy"},el("span",{className:"path",textContent:p}),
      el("button",{type:"button",className:"link danger",textContent:"To Trash…",ariaLabel:`Move ${p} to Trash…`,hint:"Only this file. The other copies stay",onclick:()=>trashSheet({files:[{id:f.id,paths:[p]}]})})):el("div",{className:"path",textContent:p})),
    facts?el("h2",{textContent:"Details"}):null,facts?el("div",{className:"path",textContent:facts}):null,
    f.excerpt?el("h2",{textContent:"Text found"}):null,f.excerpt?el("pre",{textContent:f.excerpt}):null,decisions].filter(Boolean));arrange();
  // the same control of the new item keeps the focus
  if(at)([...box.querySelectorAll(at.id?"#"+at.id:"button")].find(n=>at.id||n.textContent===at.textContent)||$("back")).focus({preventScroll:true});
}
async function save(extra){
  const typed=$("f-newtag").value.trim();
  if(typed)extra={...extra,tags:[...(extra.tags||current.tags),typed]};
  const body={title:$("f-title").value,summary:$("f-summary").value,...extra};
  if(["analyzed","approved","skipped"].includes(current.status)&&current.date){body.category=$("f-category").value;body.date=$("f-date").value}
  if(current.file_name&&$("f-file").value!==current.file_name)body.file_name=$("f-file").value;
  if(current.status==="applied")body.category=$("f-category").value;
  current=await api("/api/files/"+current.id,body);dirty=false;detail();await refresh();
}
const decide=guard(async s=>{
  if(!current||!["analyzed","approved","skipped"].includes(current.status))return;
  const id=current.id,i=files.findIndex(f=>f.id===id);
  if(pane||i<0){await save({status:s});return}  // opened from a pane, so there is no next one in a list
  const at=$("detail").contains(document.activeElement)&&document.activeElement.id;
  advancing=true;try{await save({status:s})}finally{advancing=false}
  if(current?.id!==id||edited())return;  // the user went on, or typed, in the meantime
  const stays=files.some(f=>f.id===id),next=files[stays?i+1:Math.min(i,files.length-1)];
  if(next){await show(next.id);if(at)$(at)?.focus({preventScroll:true});if(!document.body.classList.contains("reading"))cardOf(next.id)?.scrollIntoView({block:"nearest"})}
  else if(!stays){current=null;detail()}
});
/** After a decision the next item takes the same place, so its buttons rest a moment: a double click must not decide about it unseen. */
let resting=false;
const press=s=>async()=>{
  if(resting)return;
  resting=true;
  try{await decide(s)}finally{setTimeout(()=>{resting=false;for(const b of document.querySelectorAll("#detail [aria-disabled=true]"))b.removeAttribute("aria-disabled")},500)}
};
const step=guard(async d=>{const i=files.findIndex(f=>f.id===current?.id),n=files[i<0?0:i+d];if(!n)return;
  await show(n.id);
  const card=cardOf(current?.id);if(cards().includes(document.activeElement))card?.focus({preventScroll:true});
  card?.scrollIntoView({block:"nearest"});
});
document.addEventListener("keydown",e=>{  // in a text field, the browser undoes the typing instead
  if(!(e.metaKey||e.ctrlKey)||e.shiftKey||e.altKey||e.repeat||e.key.toLowerCase()!=="z"||$("plan").open||e.target.matches("textarea,select,input:not([type=checkbox])"))return;
  e.preventDefault();$("undo").click();
});
document.onkeydown=e=>{
  if(side&&e.key==="Escape"&&!$("plan").open){e.preventDefault();return closeSide()}
  if(e.target.closest?.("#side"))return;
  if(pane||$("plan").open||e.metaKey||e.ctrlKey||e.altKey||/INPUT|TEXTAREA|SELECT/.test(e.target.tagName))return;
  if(e.repeat&&!/^[jk]$/i.test(e.key))return;  // a held key steps through the list, but decides only once
  const act={a:()=>decide("approved"),s:()=>decide("skipped"),j:()=>step(1),k:()=>step(-1),"/":()=>$("q").focus(),x:()=>current&&files.some(f=>f.id===current.id)&&pick(current.id,!picked.has(current.id)),escape:()=>picked.size&&clearPicked()}[e.key.toLowerCase()];
  if(act){e.preventDefault();act()}
};

$("triage").onclick=guard(async()=>{
  const plan=await api("/api/triage"),box=$("plan"),close=()=>box.close(),closeBtn=el("button",{type:"button",textContent:plan.length?"Cancel":"Close",onclick:close});
  box.setAttribute("aria-labelledby","plan-title");
  box.replaceChildren(
    el("h3",{id:"plan-title",textContent:plan.length?`Set aside ${items(plan.length)}?`:"Nothing to set aside"}),
    el("p",{textContent:plan.length?"These are all problem items and extra copies, whatever you searched for. They leave their current place and wait in “_To Verify” inside the library. You can undo this, put single files back, or move them to the Trash from there.":"No duplicates, damaged or poor files were found."}),
    el("div",{className:"list"},...plan.slice(0,300).map(i=>el("p",{},el("b",{textContent:i.folder+": "}),i.src,el("br"),el("span",{className:"dim",textContent:i.note})))),
    plan.length>300?el("p",{className:"dim",textContent:`and ${plan.length-300} more`}):"",
    el("div",{className:"row end"},closeBtn,...(plan.length?[el("button",{type:"button",className:"main",textContent:`Set aside ${items(plan.length)}`,hint:"Move the listed files to _To Verify. You can undo this",onclick:guard(async()=>{close();await batch("triage","/api/triage","Setting aside",r=>`${r.moved} set aside for checking`)()})})]:[]))
  );
  box.showModal();closeBtn.focus();
});

async function openQuarantined(){showPeople("quarantined");await loadQuarantined();await overview()}
async function loadQuarantined(){
  const items=await api("/api/quarantined"),box=$("people");
  const restore=guard(async opId=>{
    const r=await api(`/api/quarantined/${opId}/put-back`,{});
    say(r.errors.length?r.errors[0][1]:"Back in its original place",r.errors.length>0);
    await refresh();
  });
  box.replaceChildren(
    el("h3",{textContent:`Set aside (${items.length})`}),
    el("p",{className:"dim",textContent:items.length?"Every file currently in “_To Verify”, including duplicates and problem files. Put back any file to restore it to its original location, or move what you do not want to the Trash.":"Nothing is set aside."}),
    items.length?el("button",{type:"button",id:"p-trash",className:"danger",textContent:`Move all ${items.length} to Trash…`,hint:"First shows the files, and which have another copy",onclick:()=>trashSheet({ops:items.map(i=>i.op_id)})}):"",
    ...items.map(i=>el("div",{className:"group"},
      el("b",{textContent:i.title}),
      el("span",{className:"dim",textContent:`  (${i.action==="duplicate"?"Duplicate":"Problem"})`}),
      el("div",{className:"dim",textContent:i.reason}),
      el("div",{className:"path",textContent:"Was: "+i.src}),
      el("div",{className:"path",textContent:"Now: "+i.dst}),
      el("div",{className:"row"},
        el("button",{type:"button",className:"main",textContent:"Put back",hint:"Return this file to its original folder",onclick:()=>restore(i.op_id)}),
        el("button",{type:"button",className:"danger",textContent:"Move to Trash…",ariaLabel:`Move ${i.title} to Trash…`,hint:"First shows the file, and whether there is another copy",onclick:()=>trashSheet({ops:[i.op_id]})}),
        el("button",{type:"button",textContent:"Show details",hint:"Open the details of this item",onclick:guard(()=>openItem(i.file_id))})
      )
    ))
  );
}

const crop=(id,props={},from="faces")=>{
  const q=token?`?t=${encodeURIComponent(token)}`:"";
  return el("img",{src:`/api/${from}/${id}/crop${q}`,loading:"lazy",alt:"Face",...props});
};
// Set up opens beside the work, from the sidebar and from every place where a setting is used.
const SIDES={groups:"Groups",names:"File names",workflows:"Workflows",people:"People","new-group":"New group"};
let side="",sideFrom=null,under;
function showSide(name){
  if(side===name)return;
  if(!side)sideFrom=pressed?.isConnected?pressed:document.activeElement;
  side=name;$("side").hidden=false;$("side-title").textContent=SIDES[name];$("side-close").hidden=name==="new-group";  // that one ends with its own buttons
  $("side-body").replaceChildren();$("side").scrollTop=0;
  closeMenu(false);rest();remember();markSides();$("side-title").focus({preventScroll:true});
}
function closeSide(refocus=true){
  if(!side)return;
  side="";$("side").hidden=true;$("side-body").replaceChildren();clearTimeout(poll);rest();remember();markSides();
  const back=sideFrom?.isConnected?sideFrom:sideFrom?.id&&$(sideFrom.id)||document.querySelector("#nav [aria-current=page]");sideFrom=null;
  if(refocus)back?.focus({preventScroll:true});
}
$("side-close").onclick=()=>closeSide();
const markSides=()=>{for(const b of document.querySelectorAll("#nav [aria-expanded]")){const on=b.dataset.navKey==="pane:"+side;b.classList.toggle("open",on);b.ariaExpanded=String(on)}};
/** In a narrow window, what lies underneath cannot be reached. */
function rest(){
  const reading=document.body.classList.contains("reading");
  for(const n of document.querySelectorAll("header,nav,main,aside"))n.inert=narrow.matches&&(!!side||reading&&n.tagName!=="ASIDE");
}
/** After a change in the panel, bring what lies underneath up to date, and leave what the user typed there. */
function refreshUnder(){
  clearTimeout(under);under=setTimeout(guard(async()=>{
    if(pane==="start"&&wish.config){wish.config=await request("/api/config",{});syncSettings({});drawSettings("rename")}
    await refresh();
    if(!current)return;
    if(!edited())return void await show(current.id);
    const f=await api("/api/files/"+current.id),s=$("f-category");if(f.id!==current?.id||!s)return;
    const file=$("f-file"),{file_name,target,categories}=f;
    if(file&&file.value===current.file_name)file.value=file_name;
    $("f-target").textContent=target||"Not analyzed yet";
    Object.assign(current,{file_name,target,categories});const value=s.value;
    s.replaceChildren(...[...new Set([value,...f.categories])].map(c=>el("option",{value:c,textContent:c,selected:c===value})));
  }),150);
}
const CHANGES_SETUP=/^\/api\/(groups|names|layout|rules|rules\/decline|workflow|moves|rename|faces|people\/(rename|take-out))$/;
/** A small button beside a setting that is used here. It opens the panel where the setting is made. */
const setLink=(textContent,hint,open)=>el("button",{type:"button",className:"link",textContent,hint,onclick:guard(async()=>open())});
const withSet=(node,...link)=>el("div",{className:"set"},node,setLink(...link));
const SECTIONS_OF={document:["document"],video:["media"]},sectionsOf=kind=>SECTIONS_OF[kind]||["media","document"];
/** Offer "New group…" at the end of a list of groups. `use` gets the group that was added. */
function offerNew(select,sections,use){select.makeNew=typed=>openNewGroup(typed,sections(),[...select.options].map(o=>o.value).filter(Boolean),use);return select}
function openNewGroup(typed,sections,known,use){
  closeSide(false);showSide("new-group");
  if(typed)wish.group.name=typed;
  const name=el("input",{id:"g-name",value:wish.group.name,placeholder:"e.g. Rental Flat",oninput:()=>{wish.group.name=name.value}}),
    about=el("textarea",{id:"g-about",rows:3,value:wish.group.about,placeholder:"e.g. Lease, rent, repairs and bills for the flat at 5 Hill Road",oninput:()=>{wish.group.about=about.value}}),
    section=el("select",{id:"g-section"},...sections.map(s=>el("option",{value:s,textContent:SECTIONS[s]})));
  const add=el("button",{type:"button",id:"g-add",className:"main",textContent:"Add and use here",hint:"Save the group and choose it where you came from",onclick:guard(async()=>{
    const same=known.find(k=>k.toLowerCase()===name.value.trim().toLowerCase());
    let made=same;
    if(!same){const before=new Set((await api("/api/groups")).groups.map(g=>g.name)),r=await api("/api/groups",{name:name.value,description:about.value,section:section.value});made=r.groups.find(g=>!before.has(g.name))?.name}
    if(!made)throw new Error("This name belongs to a group for other kinds of files. Choose another name");
    wish.group={name:"",about:""};closeSide();await use(made);
  })});
  name.onkeydown=e=>{if(e.key==="Enter")about.focus()};
  $("side-body").replaceChildren(el("p",{className:"dim",textContent:"The AI sorts by the description, so say in your own words what belongs in the group."}),
    el("label",{textContent:"Name"},name),el("label",{textContent:"What belongs in it"},about),el("label",{textContent:"For"},section),
    el("div",{className:"row"},add,el("button",{type:"button",textContent:"Cancel",hint:"Go back without a new group",onclick:()=>closeSide()})),
    el("div",{className:"links"},setLink("See all groups…","Change, check or remove groups",openGroups)));
  (typed?about:name).focus();
}
/** A rule that starts from an item: files with the same type and organization. */
function openRuleFor(f){
  wish.rule={when:f.tags.filter(t=>/^(type|org):/.test(t)).join(" "),name:"",folder:"",at:-1};
  return openWorkflows().then(()=>{$("rule-when")?.scrollIntoView({block:"center"});$(wish.rule.when?"rule-folder":"rule-when")?.focus({preventScroll:true})});
}
/** In a narrow window the menu lies above the list, so it closes once a list was chosen. */
function setMenu(open){
  if(!open&&narrow.matches&&$("nav").contains(document.activeElement))$("nav-toggle").focus({preventScroll:true});
  $("nav").classList.toggle("open",open);$("nav-toggle").setAttribute("aria-expanded",String(open));
}
function showPeople(name){
  closeSide(false);setMenu(false);
  const other=!!name&&pane!==name;
  pane=name||"";$("people").hidden=!pane;$("grid").hidden=$("view").hidden=$("bar").hidden=!!pane;if(pane)$("chips").hidden=true;
  if(other&&current&&!edited())current=null;  // the details of an item from another list would only confuse here
  if(other&&!current)detail();
  arrange();
  if(pane)$("more").hidden=true;remember()}
async function openPeople(){showSide("people");const p=await api("/api/people");if(side!=="people")return;drawPeople(p);await overview()}
/** Offer to turn face recognition on, show how far that is, and say so when it is done. */
let turningOn=false;
function drawFacesOff(p){
  const box=$("side-body"),j=p.job;
  if(j.running){
    turningOn=true;
    if(!$("faces-step"))box.replaceChildren(el("h3",{textContent:"Turning on face recognition"}),el("p",{id:"faces-step",role:"status"}),el("p",{className:"dim",textContent:"This can take a few minutes. You can close this panel and go on working."}));
    $("faces-step").textContent=j.step+(j.total?`: ${j.done} of ${count(j.total,"photo or video","photos and videos")}`:"…");
    return;
  }
  turningOn=false;
  const command=text=>el("pre",{textContent:text});
  box.replaceChildren(...[el("h3",{textContent:"Face recognition is off"}),
    el("p",{textContent:"Sorta can find the faces in your photos, group similar ones and recognize the people you name. Your photos and faces stay on this computer."}),
    j.error?el("p",{className:"bad",textContent:j.error}):null,
    ...(p.package||p.installs?[el("p",{className:"dim",textContent:`${p.package?"This downloads two small models (39 MB) if they are missing":"This installs the free OpenCV package from PyPI, and downloads two small models (39 MB) if they are missing"}. Then Sorta looks through the photos it knows.`}),
      el("button",{type:"button",id:"faces-on",className:"main",textContent:"Turn on",hint:"Set up face recognition on this computer",onclick:guard(async()=>{drawPeople(await api("/api/people/setup",{}));$("side-title").focus({preventScroll:true})})})]
     :[el("p",{textContent:"It needs one more package, which Sorta cannot add by itself here. In the folder of Sorta, run these in the terminal, then start sorta review again:"}),command('uv tool install ".[faces]" --force\nsorta faces setup')])].filter(Boolean));
}
/** Follow the setup, also while the panel is closed. */
async function followFaces(){
  for(;;await new Promise(r=>setTimeout(r,700))){
    const p=await api("/api/people");
    if(side==="people")p.ready?drawPeople(p):drawFacesOff(p);
    if(p.job.running)continue;
    if(p.job.error)say(p.job.error,true);else{say("Face recognition is on");await refresh();if(current&&!edited())await show(current.id)}
    return;
  }
}
/** The name of a person, with a button that turns it into a field. */
function personName(name){
  const row=el("div",{className:"copy"});
  const rest=()=>{
    const b=el("button",{type:"button",className:"link",textContent:"Rename…",ariaLabel:"Rename "+name,hint:"Change the name everywhere, also in the files named after this person",onclick:()=>{
      const i=el("input",{value:name,maxLength:60,ariaLabel:"New name for "+name}),go=()=>i.value.trim()===name?back():renamePerson(name,i.value),back=()=>rest().focus();
      i.onkeydown=e=>{if(e.key==="Enter")go()};
      row.replaceChildren(i,el("button",{type:"button",className:"main",textContent:"Save name",onclick:go}),el("button",{type:"button",textContent:"Cancel",onclick:back}));
      i.focus();i.select()}});
    row.replaceChildren(el("b",{className:"path",textContent:name}),b);return b;
  };
  rest();return row;
}
/** Rename a person at once if nothing else is touched. Otherwise show the files that follow, or that two people become one. */
const renamePerson=guard(async(name,to)=>{
  if(!canLeave())return;
  say("Looking for files named after "+name+"…",BUSY);
  const plan=await request("/api/people/rename/plan",{name,to}),n=plan.files.length;say("");
  const follow=el("input",{type:"checkbox",id:"n-files",checked:true});
  const go=guard(async()=>{
    $("plan").close();say("Renaming…",BUSY);
    const r=await api("/api/people/rename",{name,to,files:follow.checked,merge:!!plan.joins}),failed=r.errors.length;
    if(side==="people")drawPeople(r.page);
    say(`${name} is now ${r.name}.`+(r.renamed?` ${count(r.renamed,"file")} renamed. Undo restores the old file names.`:"")
      +(failed?` ${failed} failed (${r.errors.map(([file,why])=>`${file}: ${why}`).join("; ")}).`:"")
      +(r.examples?` Rename the folder ${r.examples} too, or learning from it again brings the old name back.`:""),!!(failed||r.examples));
  });
  if(!n&&!plan.joins)return void await go();
  sheet(plan.joins?`Join ${name} and ${plan.joins}?`:`Rename ${name} to ${plan.name}?`,[
    plan.joins?el("p",{textContent:`You already have someone called ${plan.joins}. Both become one person, with all their faces and examples. This cannot be undone.`}):null,
    ...(n?[el("label",{className:"tick"},follow,el("span",{textContent:`Also rename ${count(n,"file")} named after ${name}. You can undo this part.`})),
      listOf(plan.files,i=>el("p",{},el("b",{textContent:i.new}),el("br"),el("span",{className:"dim",textContent:`Now ${i.old}, in ${i.folder}`})))]:[])].filter(Boolean),
    el("button",{type:"button",className:"main",textContent:plan.joins?"Join":"Rename",onclick:go}));
});
function drawPeople(p){
  const box=$("side-body");
  if(!p.ready){const follow=p.job.running&&!turningOn;drawFacesOff(p);if(follow)guard(followFaces)().finally(()=>{turningOn=false});return}
  const send=guard(async(ids,action,person)=>{drawPeople(await api("/api/faces",{ids,action,person}));await overview()});
  const takeOut=guard(async ids=>{drawPeople(await api("/api/people/take-out",{ids}));await overview()});
  const namer=(label,go)=>{const i=el("input",{placeholder:"Name",ariaLabel:label});i.setAttribute("list","names");i.onkeydown=e=>{if(e.key==="Enter"&&i.value.trim())go(i.value)};
    return [i,el("button",{type:"button",textContent:"Save name",hint:"Use this name for all the faces selected here",onclick:()=>i.value.trim()?go(i.value):i.focus()})]};
  box.replaceChildren(el("datalist",{id:"names"},...p.people.map(x=>el("option",{value:x.name}))),
    el("h3",{textContent:"Is this right?"}),el("p",{className:"dim",textContent:p.ask.length?"The least certain matches come first. A No teaches Sorta to tell look-alikes apart.":"No open questions."}),
    el("div",{className:"faces"},...p.ask.map(a=>el("div",{className:"ask"},crop(a.id),el("div",{textContent:a.name+"?"}),
      el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:"Yes",hint:"Add this face to the person's examples",ariaLabel:"Yes, "+a.name,onclick:()=>send([a.id],"name",a.name)}),el("button",{type:"button",textContent:"No",hint:"Remember that this is someone else",ariaLabel:"No, not "+a.name,onclick:()=>send([a.id],"reject")}))))),
    el("h3",{textContent:"Who is this?"}),el("p",{className:"dim",textContent:p.groups.length?"Similar faces are grouped. Click a face that does not belong to leave it out, then name the group.":"No unnamed faces."}),
    ...p.groups.map(ids=>{const off=new Set(),chosen=()=>ids.filter(i=>!off.has(i));
      const pics=ids.slice(0,24).map(id=>{const b=el("button",{type:"button",className:"face",ariaPressed:"true",hint:"Leave this face out of the group, or add it back",onclick:()=>{off.has(id)?off.delete(id):off.add(id);b.ariaPressed=String(!off.has(id))}},crop(id));return b});
      return el("div",{className:"group"},el("div",{className:"faces"},...pics),ids.length>24?el("div",{className:"dim",textContent:`and ${ids.length-24} more like these`}):"",
        el("div",{className:"row"},...namer("Name for this group",n=>send(chosen(),"name",n)),el("button",{type:"button",textContent:"Not someone I know",hint:"Treat these faces as strangers",onclick:()=>send(chosen(),"ignore")})))}),
    p.more?el("p",{className:"dim",textContent:`${p.more} more groups appear as you answer these.`}):"",
    el("h3",{textContent:"People"}),...(p.people.length?p.people.map(x=>el("div",{className:"group"},personName(x.name),`${x.examples} examples, ${x.counter} counter-examples, found on ${x.faces} faces`+(x.examples<5?". Five or more examples work better.":""),
      x.ids.length?el("details",{},el("summary",{textContent:"Examples"}),el("p",{className:"dim",textContent:"Click a picture that is wrong or poor to take it out of the examples."}),el("div",{className:"faces"},...x.ids.map(id=>el("button",{type:"button",className:"face",hint:"Take out of the examples",ariaLabel:"Take out this example of "+x.name,onclick:()=>takeOut([id])},crop(id,{alt:"No picture"},"people"))))):"")):[el("p",{className:"dim",textContent:"Nobody named yet."})]));
}
function faceBox(f){
  if(!f.faces)return ["photo","video"].includes(f.kind)?[withSet(el("h2",{textContent:"Faces"}),"Turn on…","Let Sorta recognize the people you name",openPeople),el("p",{className:"dim",textContent:"Face recognition is off."})]:[];
  const send=guard(async(id,action,person)=>{if(!canLeave())return;await api("/api/faces",{ids:[id],action,person});await show(f.id);await overview()});
  const row=x=>{const i=el("input",{placeholder:"Name",value:x.person||x.guess||"",ariaLabel:"Name of this face"});i.setAttribute("list","known");const go=()=>i.value.trim()?send(x.id,"name",i.value):i.focus();
    i.onkeydown=e=>{if(e.key==="Enter")go()};
    const state=x.label==="user"?`Example of ${x.person}`:x.person?`Recognized as ${x.person}`:x.label==="ignored"?"Marked as a stranger":x.guess?`Maybe ${x.guess}?`:"Not recognized";
    return el("div",{className:"facerow"},crop(x.id),el("div",{},el("div",{className:"dim",textContent:state}),el("div",{className:"row"},i,el("button",{type:"button",textContent:x.label==="user"?"Change person":"Add to examples",hint:x.label==="user"?"This face is someone else. To rename a person everywhere, choose Edit people…":"Use the typed name for this face and learn from it",onclick:go}),
      x.label==="user"?el("button",{type:"button",textContent:"Take out",hint:"Stop using this face as an example",onclick:()=>send(x.id,"release")}):x.person||x.guess?el("button",{type:"button",textContent:"No",hint:"Remember that this is someone else",ariaLabel:"No, not "+(x.person||x.guess),onclick:()=>send(x.id,"reject")}):x.label!=="ignored"?el("button",{type:"button",textContent:"Stranger",hint:"Mark as someone you do not know",onclick:()=>send(x.id,"ignore")}):null)))};
  return [withSet(el("h2",{textContent:"Faces"}),"Edit people…","Name faces and correct examples, beside this item",openPeople),el("datalist",{id:"known"},...[...people].map(n=>el("option",{value:n}))),...f.faces.map(row),
    f.faces.length?null:el("p",{className:"dim",textContent:"No faces found in this item."}),
    el("button",{type:"button",id:"mark",hint:"Draw a box around a head that was not found",textContent:drawing?"Now draw a box around the head":"Mark a face that was missed",onclick:()=>{if(!canLeave())return;drawing=!drawing;detail();$("detail").scrollTop=0}})];
}
function markable(f){
  const img=preview(f);if(!f.faces)return img;
  const wrap=el("div",{className:"mark"+(drawing?" on":"")},img);if(!drawing)return wrap;
  const area=()=>{const r=img.getBoundingClientRect(),s=Math.min(r.width/img.naturalWidth,r.height/img.naturalHeight),w=img.naturalWidth*s,h=img.naturalHeight*s;
    return {x:r.left+(r.width-w)/2,y:r.top+(r.height-h)/2,w,h}};
  let start,box;img.draggable=false;
  wrap.onpointerdown=e=>{start=[e.clientX,e.clientY];box=el("div",{className:"box"});wrap.append(box);wrap.setPointerCapture(e.pointerId)};
  const edges=e=>[Math.min(start[0],e.clientX),Math.min(start[1],e.clientY),Math.abs(e.clientX-start[0]),Math.abs(e.clientY-start[1])];
  wrap.onpointermove=e=>{if(!start)return;const [x,y,w,h]=edges(e),r=wrap.getBoundingClientRect();Object.assign(box.style,{left:x-r.left+"px",top:y-r.top+"px",width:w+"px",height:h+"px"})};
  wrap.onpointerup=guard(async e=>{if(!start)return;const [x,y,w,h]=edges(e),a=area(),cut=v=>Math.max(0,Math.min(1,v));start=null;
    const l=cut((x-a.x)/a.w),t=cut((y-a.y)/a.h),b=[l,t,cut((x+w-a.x)/a.w)-l,cut((y+h-a.y)/a.h)-t];
    if(w<8||h<8||b[2]<=0||b[3]<=0){box.remove();return}
    try{await api(`/api/files/${f.id}/face`,{box:b});drawing=false;await show(f.id);say("Face added. Type a name to make it an example");const i=[...document.querySelectorAll(".facerow input")].pop();i.focus();i.scrollIntoView({block:"center"})}catch(err){box.remove();throw err}});
  return wrap;
}
async function openNames(){showSide("names");const p=await api("/api/names");if(side!=="names")return;drawNames(p);await overview()}
function drawNames(p){
  const rename=guard(async ids=>{const r=await api("/api/rename",{ids});say(r.errors.length?r.errors[0][1]:`${r.renamed} renamed. Undo restores the old names`,r.errors.length>0);await openNames()});
  const axisSel=el("select",{id:"layout-axis",hint:"Applies to items you file from now on. Filed items stay where they are"},
    ...p.layouts.map(a=>el("option",{value:a,textContent:LAYOUTS[a],selected:a===p.layout})));
  const saveAxis=guard(async()=>{drawNames(await api("/api/layout",{layout:axisSel.value}));if(current&&!edited())await show(current.id);say(`Folders set to ${LAYOUTS[axisSel.value].toLowerCase()} for items you file from now on`)});
  const editor=(section,label)=>{
    const i=el("input",{id:"p-"+section,value:p.patterns[section],spellcheck:false});
    const keep=guard(async pattern=>{drawNames(await api("/api/names",{section,pattern}));say("Pattern saved")});
    i.onkeydown=e=>{if(e.key==="Enter")keep(i.value)};
    const samples=p.sample[section].length?p.sample[section].map(([a,b])=>el("p",{className:"path"},el("span",{className:"dim",textContent:a+" → "}),b)):[el("p",{className:"dim",textContent:"No analyzed items in this section yet for a sample."})];
    return el("div",{className:"group"},el("label",{textContent:label},i),el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:"Save pattern",hint:"Use this pattern for new files. Filed ones are listed below to rename",onclick:()=>keep(i.value)}),el("button",{type:"button",textContent:"Use default",hint:"Go back to the pattern Sorta came with",onclick:()=>keep("")})),...samples);
  };
  $("side-body").replaceChildren(
    el("h3",{textContent:"Folders"}),
    el("p",{className:"dim",textContent:"The library has one level of folders. Everything else is in the file name and the tags. Items the AI could not make out go to _To Review."}),
    el("div",{className:"group"},el("label",{textContent:"Folders in the library"},axisSel),el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:"Save folders",hint:"Use this choice for items you file from now on",onclick:saveAxis}))),
    el("h3",{textContent:"File names"}),el("p",{className:"dim",textContent:"Files get these names when they are filed. {a|b} uses the first one that is known. What a file is comes last. Equal names get a short code before that."}),
    editor("media","Photos and videos"),editor("document","Documents"),
    el("details",{},el("summary",{textContent:"Parts you can use"}),...Object.entries(p.parts).map(([k,v])=>el("div",{},el("code",{textContent:`{${k}}`}),"  "+v))),
    el("h3",{textContent:"Already filed"}),el("p",{className:"dim",textContent:p.renames.length?"These do not follow the patterns yet. Nothing is renamed until you choose it.":"All filed items follow the patterns."}),
    p.renames.length>1?el("button",{type:"button",className:"main",textContent:`Rename all ${p.renames.length}`,hint:"Rename every filed item that does not follow the pattern. You can undo this",onclick:()=>rename(p.renames.map(r=>r.id))}):"",
    ...p.renames.slice(0,300).map(r=>el("div",{className:"group"},el("div",{className:"dim path",textContent:r.old}),el("div",{className:"path",textContent:r.new}),el("div",{className:"row"},el("button",{type:"button",textContent:"Rename",hint:"Rename this file in the library. You can undo this",onclick:()=>rename([r.id])}),el("button",{type:"button",textContent:"Show details",hint:"Open the details of this item",onclick:guard(()=>openItem(r.id))})))));
}
async function openGroups(){showSide("groups");const g=await api("/api/groups");if(side!=="groups")return;drawGroups(g);await overview()}
const filling=()=>/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)||menu.contains(document.activeElement);  // a redraw would interrupt the user
function drawGroups(g){
  const box=$("side-body"),save=guard(async b=>{drawGroups(await api("/api/groups",b));say("Saved")}),j=g.job;
  const check=guard(async group=>{drawGroups(await api("/api/resort",{group}))});
  const decideMoves=guard(async(ids,accept)=>{const r=await api("/api/moves",{ids,accept});say(r.errors.length?r.errors[0][1]:accept?`${r.moved} moved. Undo reverses it`:"Kept where it is",r.errors.length>0);await openGroups()});
  clearTimeout(poll);if(j.running)poll=setTimeout(guard(async()=>{if(side==="groups"&&!filling())await openGroups();else if(side==="groups")drawGroupsLater()}),1000);
  const name=el("input",{id:"g-name",value:wish.group.name,oninput:()=>{wish.group.name=name.value},placeholder:"Name, e.g. Rental Flat"}),about=el("textarea",{id:"g-about",rows:2,value:wish.group.about,oninput:()=>{wish.group.about=about.value},placeholder:"What belongs here? e.g. Lease, rent, repairs and bills for the flat at 5 Hill Road"}),
    section=el("select",{id:"g-section"},el("option",{value:"document",textContent:"Documents"}),el("option",{value:"media",textContent:"Photos and videos"}));
  const item=x=>{const t=el("textarea",{rows:2,value:x.description,ariaLabel:"Description of "+x.name});return el("div",{className:"group"},el("b",{textContent:x.name}),el("span",{className:"dim",textContent:`  ${x.used} item${x.used===1?"":"s"}`}),t,
    el("div",{className:"row"},el("button",{type:"button",textContent:"Save description",hint:"The AI uses this text when it sorts",onclick:()=>save({name:x.name,description:t.value})}),el("button",{type:"button",textContent:"Check sorted items for this group",hint:"The AI suggests items that fit here. Nothing moves until you accept",disabled:j.running,onclick:()=>check(x.name)}),x.custom?el("button",{type:"button",textContent:"Remove",hint:"Remove this group. Only possible when it holds no items",onclick:()=>save({remove:x.name})}):null))};
  const list=(title,rows)=>rows.length?el("details",{open:rows[0].custom},el("summary",{textContent:title}),...rows.map(item)):"";
  box.replaceChildren(el("h3",{textContent:"Suggested moves"}),
    el("p",{className:"dim",textContent:j.running?`Checking sorted items: ${j.done} of ${j.total||"…"}`:j.error?j.error:g.moves.length?"Nothing moves until you accept it.":"No suggestions. After adding a group, check the items you already sorted."}),
    g.moves.length>1?el("button",{type:"button",className:"main",textContent:`Accept all ${g.moves.length}`,hint:"Accept every suggestion below. Filed items move to the new folder; undo moves them back",onclick:()=>decideMoves(g.moves.map(m=>m.id),true)}):"",
    ...g.moves.map(m=>el("div",{className:"group"},el("button",{type:"button",className:"link",textContent:m.title,hint:"Open the details of this item",onclick:guard(()=>openItem(m.id))}),el("div",{textContent:`${m.old} → ${m.new}`}),el("div",{className:"dim",textContent:m.note}),
      el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:m.filed?"Move":"Change group",hint:m.filed?"Move the file to the new group's folder. You can undo this":"Change the group. The file is not moved",onclick:()=>decideMoves([m.id],true)}),el("button",{type:"button",textContent:"Keep where it is",hint:"Decline. This suggestion does not come back",onclick:()=>decideMoves([m.id],false)})))),
    el("h3",{textContent:"New group"}),el("p",{className:"dim",textContent:"The AI sorts by the description, so say what belongs in the group in your own words."}),
    el("label",{textContent:"Name"},name),el("label",{textContent:"Description"},about),el("label",{textContent:"For"},section),
    el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:"Add and check sorted items",hint:"Save the group, then let the AI suggest sorted items that fit it",disabled:j.running,onclick:guard(async()=>{const before=new Set(g.groups.map(x=>x.name)),r=await api("/api/groups",{name:name.value,description:about.value,section:section.value});
      const added=r.groups.find(x=>!before.has(x.name));wish.group={name:"",about:""};if(!added){drawGroups(r);return say("That group exists; its description was updated")}await check(added.name)})}),
      el("button",{type:"button",textContent:"Check everything against all groups",hint:"The AI compares every sorted item with all groups. This can take a while",disabled:j.running,onclick:()=>check(null)})),
    list("Your groups",g.groups.filter(x=>x.custom)),list("Built-in document groups",g.groups.filter(x=>!x.custom&&x.section==="document")),list("Built-in photo and video groups",g.groups.filter(x=>!x.custom&&x.section==="media")));
}
function drawGroupsLater(){poll=setTimeout(guard(async()=>{if(side!=="groups")return;filling()?drawGroupsLater():await openGroups()}),1000)}

// Start: a folder, one or more tasks with their settings, then a list of proposals for each task.
const TASKS=[["sort","Sort into folders","Files go into folders of your library, by group, date, person or place."],
  ["rename","Rename files","Files get clear names, such as 2025_07_Umowa_najmu_contract.pdf, and stay in this folder."],
  ["clean","Find duplicates and bad files","Lists identical, damaged and very blurry files, to set aside for checking."],
  ["search","Tag for search","Files get descriptions and tags, so that you can search them here. They stay where they are."]];
const LAYOUTS={category:"One per group",year:"One per year",month:"One per month",type:"One per type, such as Contract",person:"One per person",place:"One per place"};
const CLEAN={duplicate:"Identical copies",similar:"Near-identical photos",damaged:"Damaged files","low-quality":"Very blurry, dark or tiny photos","same-name":"Different files with the same name (only shown)"};
const SECTIONS={document:"Documents",media:"Photos and videos"};
const SAMPLE={document:{yyyy:"2024",mm:"03",dd:"12",title:"Umowa_najmu_mieszkania",type:"contract",org:"acme",place:"warsaw",group:"contracts",unique:"4821",original:"scan 4821"},
  media:{yyyy:"2025",mm:"07",dd:"14",who:"Anna",title:"Cake_in_the_garden",event:"birthday",shot:"portrait",type:"photo",place:"lisbon",group:"events",unique:"4821",original:"IMG_4821"}};
const KINDS={document:"Documents",photo:"Photos",video:"Videos",folder:"Folders"};
const typeName=t=>t==="folder"?"Whole folders":t.toUpperCase();
const wish={folder:"",tasks:new Set(["sort"]),later:new Set(),types:null,config:null,job:null,view:"",clashes:false,move:false,open:new Set(),rule:null,group:{name:"",about:""}};
const lists={},ticks={},shownRows={},ROWS=100;  // proposals by task, the user's own ticks, and how many rows are drawn
let following=false,saving=Promise.resolve();
const count=(n,one,many=one+"s")=>`${n} ${n===1?one:many}`;
/** Save small edits one after the other. A click that follows waits for them, instead of being lost. */
const later=fn=>saving=saving.then(guard(fn));
async function openStart(){
  showPeople("start");
  const s=await api("/api/start");
  if(pane!=="start")return;
  if(!wish.folder&&s.job.folder){wish.folder=s.job.folder;wish.tasks=new Set(s.job.tasks);wish.later=new Set(s.job.types.filter(t=>!t.on&&t.done<t.total).map(t=>t.type))}
  wish.config=s.config;drawStart(s);await Promise.all([drawWork(s.job),overview()]);
}
/** List the file types of the chosen folder. This needs no AI. */
async function loadTypes(){
  const folder=wish.folder,box=$("s-kinds");if(!box)return;
  const note=text=>box.replaceChildren(el("p",{className:"dim",textContent:text}));
  if(wish.typesOf!==folder)wish.types=null;  // the list of the same folder stays until the new one is there
  wish.typesOf=folder;
  if(!folder.trim())return note("Choose a folder first. Its file types are then listed here.");
  if(!wish.types)note("Looking which file types are in the folder…");
  let found,problem;
  try{found=await request("/api/start/types?folder="+encodeURIComponent(folder))}catch(e){problem=e.message}
  if(folder!==wish.folder||$("s-kinds")!==box)return;
  if(problem){wish.types=null;return note(problem)}
  wish.types=found;drawTypes();
}
function drawTypes(){
  const box=$("s-kinds");if(!box||!wish.types)return;
  if(!wish.types.length)return box.replaceChildren(el("p",{className:"dim",textContent:"No photos, videos or documents that Sorta can read were found in this folder."}));
  box.replaceChildren(...Object.entries(KINDS).map(([kind,label])=>{
    const types=wish.types.filter(t=>t.kind===kind);if(!types.length)return null;
    const set=(type,on)=>{on?wish.later.delete(type):wish.later.add(type)};
    const boxes=types.map(t=>el("input",{type:"checkbox",value:t.type,checked:!wish.later.has(t.type),onchange:e=>{set(t.type,e.target.checked);sum()}}));
    const all=types.length>1?el("input",{type:"checkbox",onchange:()=>{boxes.forEach(b=>{b.checked=all.checked;set(b.value,all.checked)})}}):null;
    const sum=()=>{if(all){all.checked=boxes.some(b=>b.checked);all.indeterminate=all.checked&&!boxes.every(b=>b.checked)}};sum();
    return el("div",{className:"kinds",role:"group",ariaLabel:label},all?el("label",{className:"tick"},all,el("b",{textContent:label})):el("b",{textContent:label}),
      ...types.map((t,i)=>el("label",{className:"tick"},boxes[i],el("span",{textContent:typeName(t.type)}),
        el("span",{className:"dim",textContent:!t.unread?`${t.total}, all read`:(t.unread<t.total?`${t.unread} of ${t.total} not read`:String(t.total))+(t.pace?`, ${about(t.unread*t.pace)}`:"")}))))}).filter(Boolean));
}
const typedPatterns=()=>Object.fromEntries([...document.querySelectorAll("#people input[data-pattern]")].map(n=>[n.dataset.pattern,n.value]));
const about=seconds=>seconds<90?"about a minute":seconds<5400?`about ${Math.round(seconds/60)} minutes`:`about ${count(Math.round(seconds/3600),"hour")}`;
/** Read the chosen folder: the ticked file types, or only those in `types`. */
const begin=(again,types)=>guard(async()=>{
  await saving;
  const patterns=typedPatterns();if(Object.keys(patterns).length)await api("/api/config",{patterns});
  if(!types&&wish.types?.length&&wish.types.every(t=>wish.later.has(t.type)))throw new Error("Choose at least one type of file to read");
  const r=await api("/api/start",{folder:wish.folder,tasks:[...wish.tasks],...(types?{types}:{later:[...wish.later]}),again});
  wish.folder=$("s-folder").value=r.job.folder;wish.config=r.config;
  for(const o of [lists,ticks,shownRows])for(const k in o)delete o[k];
  await drawWork(r.job);$("work").scrollIntoView({block:"start"});followReading();
})();
function drawStart(s){
  const path=el("input",{id:"s-folder",value:wish.folder,placeholder:"~/Downloads",spellcheck:false,ariaLabel:"Folder",oninput:()=>{wish.folder=path.value},onchange:()=>loadTypes()});
  const use=folder=>{path.value=wish.folder=folder;loadTypes()};
  path.onkeydown=e=>{if(e.key==="Enter")begin(false)};
  $("people").replaceChildren(el("div",{className:"start"},
    el("h3",{textContent:"1. Choose a folder with photos and documents"}),
    el("div",{className:"row"},path,s.chooser?el("button",{type:"button",id:"s-choose",textContent:"Choose…",hint:"Opens the folder window of your computer",onclick:guard(async()=>{const r=await api("/api/choose-folder",{});if(r.folder)use(r.folder)})}):null),
    s.places.length?el("div",{className:"row"},...s.places.map(p=>el("button",{type:"button",textContent:p.name,hint:p.path,onclick:()=>use(p.path)}))):null,
    el("fieldset",{},el("legend",{textContent:"2. Choose what to do, one or more"}),el("div",{className:"tasks"},...TASKS.map(taskCard))),
    el("fieldset",{id:"s-types"},el("legend",{textContent:"3. Choose which file types to read now"}),el("div",{id:"s-kinds"}),
      el("p",{className:"dim",textContent:"One type is read after the other. The rest waits until you ask for it. You can change this beside the progress while Sorta reads."})),
    el("details",{id:"ai",className:"task",open:wish.open.has("ai"),ontoggle:e=>{e.target.open?wish.open.add("ai"):wish.open.delete("ai")}},el("summary",{id:"ai-now",textContent:"AI model"}),el("div",{id:"ai-form"})),
    el("p",{id:"s-rules",className:"dim"}),
    el("div",{className:"row"},el("button",{type:"button",id:"s-begin",className:"main",textContent:"Read this folder",hint:"Find out what is in it. No file is moved or renamed until you confirm",onclick:()=>begin(false)})),
    el("p",{className:"dim",textContent:"Sorta only reads the folder at first, with AI on your own computer. Nothing is moved or renamed until you confirm."}),
    el("div",{id:"work"})));
  guard(async()=>drawAI(await request("/api/ai")))();
  guard(loadRules)();
  loadTypes();
}
/** Rules of the user, what Sorta suggests, and the file for another computer. */
async function openWorkflows(){
  showSide("workflows");
  const [s,start]=await Promise.all([request("/api/rules"),api("/api/start")]);
  if(side!=="workflows")return;
  wish.learn=start.job.running?"":start.job.folder||"";
  $("side-body").replaceChildren(el("div",{className:"start",id:"rules"},
    el("p",{className:"dim",textContent:"A workflow is how you like your files named and placed. It is made of your rules, groups, name patterns and task settings, and you can take it to another computer."}),
    el("h3",{id:"rules-now"}),el("div",{id:"rules-form"})));
  drawRules(s);await overview();
}
const loadRules=async()=>drawRules(await request("/api/rules"));
const ruleText=r=>[r.folder&&`folder ${r.folder}`,r.name&&`name ${r.name}`].filter(Boolean).join(", ");
/** The user's own rules, what Sorta suggests from their habits, and the file that takes all of it to another computer. */
function drawRules(s,learned=false){
  const plain=({when,name,folder})=>({when,name,folder}),mine=s.rules.map(plain),tips=s.suggestions;
  wish.tips=tips.length;
  if($("s-rules"))$("s-rules").replaceChildren(...(mine.length?[`${count(mine.length,"rule")} of your own also ${mine.length===1?"applies":"apply"}. `,el("button",{type:"button",textContent:"See rules…",hint:"Your rules for names and folders",onclick:guard(openWorkflows)})]:[]));
  if(wish.job&&!wish.job.running&&$("r-notes"))drawNotes(wish.job);
  if(!$("rules-form"))return;
  $("rules-now").textContent=`My rules (${mine.length})`+(tips.length?`, ${count(tips.length,"suggestion")}`:"");
  const save=(rules,done)=>later(async()=>{const next=await request("/api/rules",{rules});done?.();drawRules(next);if(wish.job&&!wish.job.running)await refresh()});
  const draft=wish.rule??={when:"",name:"",folder:"",at:-1};
  const tried=el("div",{id:"rule-try",className:"dim path"});let wait;
  const attempt=()=>{clearTimeout(wait);wait=setTimeout(async()=>{
    if(!draft.when.trim()||!(draft.name.trim()||draft.folder.trim()))return tried.replaceChildren();
    const asked=JSON.stringify(draft);
    let lines;try{const r=await request("/api/rules/try",plain(draft));lines=[`Fits ${count(r.matches,"file")} that Sorta knows`,...r.sample.map(([a,b])=>`${a} → ${b}`)]}catch(e){lines=[e.message]}
    if(asked===JSON.stringify(draft))tried.replaceChildren(...lines.map(textContent=>el("div",{textContent})));
  },300)};
  const field=(key,label,placeholder)=>el("label",{},label,el("input",{id:"rule-"+key,value:draft[key],placeholder,spellcheck:false,oninput:e=>{draft[key]=e.target.value;attempt()}}));
  const edit=(r,at)=>{wish.rule={...plain(r),at};drawRules(s);$("rule-when").focus()},clear=()=>{wish.rule=null};
  const store=()=>{const next=[...mine];draft.at<0?next.push(plain(draft)):next[draft.at]=plain(draft);save(next,clear)};
  const swap=(i,j)=>{const next=[...mine];[next[i],next[j]]=[next[j],next[i]];save(next,clear)};
  const file=el("input",{type:"file",accept:".json,application/json",hidden:true,onchange:()=>later(async()=>{
    const picked=file.files[0];file.value="";if(!picked)return;
    let read;try{read=JSON.parse(await picked.text())}catch{throw new Error("This is not a Sorta workflow file")}
    say((await request("/api/workflow",{workflow:read})).message);
    wish.config=await request("/api/config",{});syncSettings({});await loadRules();if(wish.job&&!wish.job.running)await refresh();
  })});
  const folder=wish.learn;
  $("rules-form").replaceChildren(...[
    el("p",{className:"dim",textContent:"Files that a search finds get the name and the folder you say. The first rule that fits wins; all other files follow the general settings."}),
    ...s.rules.map((r,i)=>el("div",{className:"rule"},el("div",{className:"path"},el("b",{textContent:r.when}),el("div",{textContent:ruleText(r)}),el("div",{className:"dim",textContent:`fits ${count(r.matches,"file")}`})),
      el("div",{className:"row"},i?el("button",{type:"button",textContent:"Up",ariaLabel:`Move up ${r.when}`,hint:"Ask this rule earlier",onclick:()=>swap(i,i-1)}):null,
        el("button",{type:"button",textContent:"Change",ariaLabel:`Change ${r.when}`,onclick:()=>edit(r,i)}),el("button",{type:"button",textContent:"Remove",ariaLabel:`Remove ${r.when}`,onclick:()=>save(mine.filter((_,k)=>k!==i),clear)})))),
    tips.length?el("h4",{textContent:"Suggested from what you did by hand"}):null,
    ...tips.map(r=>el("div",{className:"rule tip"},el("div",{className:"path"},el("b",{textContent:r.when}),el("div",{textContent:ruleText(r)}),el("div",{className:"dim",textContent:`seen in ${count(r.examples,"file")}, such as ${r.sample.join(", ")}`})),
      el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:"Add",ariaLabel:`Add ${r.when}`,onclick:()=>save([...mine,plain(r)])}),el("button",{type:"button",textContent:"Change first",ariaLabel:`Change first ${r.when}`,onclick:()=>edit(r,-1)}),
        el("button",{type:"button",textContent:"No",ariaLabel:`No to ${r.when}`,hint:"Sorta will not suggest this again",onclick:()=>later(async()=>drawRules(await request("/api/rules/decline",plain(r))))})))),
    learned&&!tips.length?el("p",{className:"dim",textContent:"No clear habit was found in this folder. At least three similar files are needed."}):null,
    folder?el("button",{type:"button",id:"rules-learn",textContent:`Learn from ${folder.split("/").pop()}`,hint:`Use this if ${folder} is already in order. Sorta looks for the system in its names and subfolders`,onclick:()=>later(async()=>drawRules(await request("/api/rules?folder="+encodeURIComponent(folder)),true))}):el("p",{className:"dim",textContent:"To let Sorta learn from a folder that is already in order, read that folder under Start first."}),
    el("div",{className:"own"},el("b",{textContent:draft.at<0?"New rule":"Change the rule"}),field("when","Which files, written like a search","type:invoice org:acme"),field("folder","Folder in the library (optional)","Flat/{yyyy}"),field("name","Name (optional)","{yyyy}-{mm} {org} {title}"),tried,
      el("div",{className:"row"},el("button",{type:"button",id:"rule-save",textContent:draft.at<0?"Add rule":"Save rule",onclick:store}),draft.when||draft.at>=0?el("button",{type:"button",textContent:"Clear",onclick:()=>{clear();drawRules(s)}}):null)),
    el("details",{},el("summary",{textContent:"Parts of a name or folder"}),...Object.entries(s.parts).map(([k,v])=>el("div",{className:"dim"},el("code",{textContent:`{${k}}`}),"  "+v))),
    el("h4",{textContent:"Another computer"}),el("p",{className:"dim",textContent:"One file with your rules, groups and settings. It holds none of your files, but rules and groups may name people or companies."}),
    el("div",{className:"row"},el("a",{id:"flow-save",href:"/api/workflow"+(token?`?t=${encodeURIComponent(token)}`:""),download:"sorta-workflow.json",textContent:"Save my workflow"}),el("button",{type:"button",id:"flow-load",textContent:"Load a workflow…",hint:"Adds its rules after yours, and takes over its settings",onclick:()=>file.click()}),file)].filter(Boolean));
  attempt();
}
/** Which program and model read the files. Only servers on this computer can be chosen. */
function drawAI(a){
  if(!$("ai-form"))return;
  const save=changes=>later(async()=>{
    $("ai-now").textContent="AI model: checking…";
    try{drawAI(await request("/api/ai",{provider:a.provider,url:a.url,model:a.model,...changes}))}catch(e){drawAI(await request("/api/ai"));throw e}
    if(wish.job&&!wish.job.running)await refresh();
  });
  const named=a.providers.find(p=>p.key===a.provider).name,using=a.using||a.model;
  $("ai-now").textContent=a.error?`AI model: ${named} is not ready`:`AI model: ${using} (${named})`;
  const provider=el("select",{id:"ai-provider",disabled:!!a.fixed.provider,onchange:()=>save({provider:provider.value,url:"",model:""})},...a.providers.map(p=>el("option",{value:p.key,textContent:p.name,selected:p.key===a.provider})));
  const url=el("input",{id:"ai-url",value:a.url,spellcheck:false,disabled:!!a.fixed.url,onchange:()=>save({url:url.value})});
  const known=a.models.includes(using)?a.models:[using,...a.models].filter(Boolean);
  const model=el("select",{id:"ai-model",disabled:!!a.fixed.model||!known.length,onchange:()=>save({model:model.value})},...known.map(m=>el("option",{value:m,textContent:a.models.includes(m)?m:`${m} (not installed)`,selected:m===using})));
  $("ai-form").replaceChildren(...[el("label",{},"Program that runs the model",provider),el("label",{},"Address on this computer",url),el("label",{},"Model",model),
    a.error?el("p",{className:"bad",textContent:a.error}):null,
    a.vision===false?el("p",{className:"bad",textContent:"This model cannot see pictures. Photos are judged by their file name and detected objects only."}):null,
    Object.keys(a.fixed).length?el("p",{className:"dim",textContent:"Greyed out choices are set by an environment variable."}):null,
    el("p",{className:"dim",textContent:"In our tests Gemma 4 E4B put 2 to 3% of files in a wrong group, Gemma 4 E2B 13% and Qwen3-VL 2B 23%, some of them with high confidence. Smaller models are faster, but check their proposals."}),
    el("div",{className:"row"},el("button",{type:"button",textContent:"Check again",hint:"Look for the program and its models again",onclick:()=>later(async()=>drawAI(await request("/api/ai")))}))].filter(Boolean));
  wish.ai=using;
  if(wish.job&&!wish.job.running&&$("r-notes"))drawNotes(wish.job);
}
function taskCard([key,label,about]){
  const settings=el("div",{id:"settings-"+key}),box=el("input",{type:"checkbox",id:"task-"+key,checked:wish.tasks.has(key),onchange:()=>{box.checked?wish.tasks.add(key):wish.tasks.delete(key);drawSettings(key)}});
  const card=el("div",{className:"task"},el("label",{},box,el("b",{textContent:label}),el("span",{textContent:about})),settings);
  drawSettings(key,settings);return card;
}
/** Send a changed setting, then show what it does to the proposals. */
const configure=changes=>later(async()=>{
  try{wish.config=await request("/api/config",changes)}finally{syncSettings(changes)}
  if(wish.job&&!wish.job.running)await refresh();
});
function syncSettings(changes){
  if(!("patterns" in changes))for(const k of ["sort","clean"])if(!$("settings-"+k)?.contains(document.activeElement)||"own_only" in changes||!Object.keys(changes).length)drawSettings(k);
  for(const n of document.querySelectorAll("#people input[data-pattern]"))if(n!==document.activeElement&&"patterns" in changes&&!(n.dataset.pattern in changes.patterns))n.value=wish.config.patterns[n.dataset.pattern];
}
function drawSettings(key,box=$("settings-"+key)){
  if(!box)return;
  const c=wish.config,make={sort:sortSettings,rename:()=>[...patternFields("rename"),el("div",{className:"links"},setLink("Name patterns…","All parts of a name, and items already in the library",openNames),setLink("Rules…","Your own names for some files",openWorkflows))],clean:cleanSettings}[key];
  if(!make||!wish.tasks.has(key))return box.replaceChildren();
  const d=el("details",{open:wish.open.has(key),ontoggle:()=>{d.open?wish.open.add(key):wish.open.delete(key)}},el("summary",{textContent:"Settings"}),...make(c));
  box.replaceChildren(d);
}
function patternFields(where){
  const c=wish.config;
  return Object.entries({document:"Names of documents",media:"Names of photos and videos"}).map(([section,label])=>{
    const example=el("p",{className:"dim path"}),own="own";
    const input=el("input",{id:`${where}-${section}`,value:c.patterns[section],spellcheck:false,ariaLabel:label+", pattern"});input.dataset.pattern=section;
    const preset=el("select",{ariaLabel:label},...c.presets[section].map(([name,value])=>el("option",{value,textContent:name})),el("option",{value:own,textContent:"My own pattern"}));
    const show=()=>{preset.value=c.presets[section].some(([,v])=>v===input.value)?input.value:own;
      example.textContent="Example: "+input.value.replace(/\{([^{}]*)\}/g,(_,p)=>p.split("|").map(n=>SAMPLE[section][n]).find(Boolean)||"").replace(/([_\- ])[_\- ]*(?=[_\- ])/g,"").replace(/^[_\- ]+|[_\- ]+$/g,"")+(section==="document"?".pdf":".jpg")};
    const send=()=>{show();for(const n of document.querySelectorAll(`#people input[data-pattern=${section}]`))if(n!==input){n.value=input.value;n.oninput()}configure({patterns:{[section]:input.value}})};
    input.oninput=show;input.onchange=send;
    preset.onchange=()=>{if(preset.value===own)return input.focus();input.value=preset.value;send()};
    show();
    return el("div",{},el("label",{},label,preset),input,example);
  }).concat(el("details",{},el("summary",{textContent:"Parts of a pattern"}),el("p",{className:"dim",textContent:"{a|b} uses the first one that is known. If two names would be equal, a short code goes in front of the type."}),
    ...Object.entries(c.parts).map(([k,v])=>el("div",{className:"dim"},el("code",{textContent:`{${k}}`}),"  "+v))));
}
function sortSettings(c){
  const axis=el("select",{id:"c-layout",onchange:()=>configure({layout:axis.value})},...c.layouts.map(a=>el("option",{value:a,textContent:LAYOUTS[a],selected:a===c.layout})));
  const from=el("select",{id:"c-own",onchange:()=>configure({own_only:from.value==="own"})},el("option",{value:"all",textContent:"Mine and the built-in groups",selected:!c.own_only}),el("option",{value:"own",textContent:"Only mine; the rest goes to Other",selected:c.own_only}));
  const name=el("input",{placeholder:"Name, e.g. Rental Flat",ariaLabel:"Name of the new group"}),about=el("input",{placeholder:"What belongs in it? e.g. lease, rent and repairs of my flat",ariaLabel:"What belongs in the new group"}),
    section=el("select",{ariaLabel:"For"},...Object.entries(SECTIONS).map(([value,textContent])=>el("option",{value,textContent})));
  const change=body=>later(async()=>{await request("/api/groups",body);wish.config=await request("/api/config",{});drawSettings("sort");if(wish.job&&!wish.job.running)await refresh()});
  return [el("label",{},"Folders in the library",axis),el("label",{},"Groups that the AI sorts into",from),
    el("div",{className:"own"},el("b",{textContent:"My groups"}),...c.own.map(g=>el("div",{className:"row"},el("span",{},g.name,el("span",{className:"dim",textContent:` (${SECTIONS[g.section]}): ${g.description}`})),
      el("button",{type:"button",textContent:"Remove",ariaLabel:"Remove "+g.name,hint:"Only possible while no item is in this group",onclick:()=>change({remove:g.name})}))),
      c.own.length?null:el("p",{className:"dim",textContent:"None yet. Add one, and the AI uses it by its description."}),
      name,about,el("div",{className:"row"},section,el("button",{type:"button",id:"c-add",textContent:"Add group",hint:"The AI sorts by the description",onclick:()=>change({name:name.value,description:about.value,section:section.value})}))),
    ...patternFields("sort"),el("div",{className:"links"},setLink("Edit groups…","Descriptions of all groups, and checking sorted items",openGroups),setLink("Name patterns…","All parts of a name, and items already in the library",openNames),setLink("Rules…","Your own names and folders for some files",openWorkflows))];
}
function cleanSettings(c){
  const boxes=Object.entries(CLEAN).map(([value])=>el("input",{type:"checkbox",value,checked:c.clean.includes(value),onchange:()=>configure({clean:boxes.filter(b=>b.checked).map(b=>b.value)})}));
  return boxes.map(b=>el("label",{className:"tick"},b,el("span",{textContent:CLEAN[b.value]})));
}
/** How far the reading is, or what came out of it. */
async function drawWork(j){
  wish.job=j;
  if(pane!=="start"||!$("work"))return;
  $("s-begin").disabled=$("s-types").disabled=j.running;
  if(j.running){
    if(!$("w-stop"))$("work").replaceChildren(el("h3",{id:"w-title"}),el("progress",{id:"w-bar",ariaLabel:"Progress"}),el("p",{id:"w-now",className:"dim path"}),el("div",{id:"w-kinds",role:"group",ariaLabel:"Types of file to read now"}),
      el("div",{className:"row"},el("button",{type:"button",id:"w-stop",textContent:"Stop",hint:"Stop after the current file. What was read is kept",onclick:guard(async()=>{await api("/api/start/stop",{});say("Stopping after the current file")})})));
    const scanning=j.phase==="scan",bar=$("w-bar"),now=j.phase==="analyze"&&j.types.find(t=>t.type===j.type);
    $("w-title").textContent=scanning?`Looking through the folder: ${count(j.done,"file")}`:now?`Reading ${now.type==="folder"?"whole folders":typeName(now.type)+" files"}: ${now.done} of ${now.total}`:"Finishing";
    if(!now)bar.removeAttribute("value");else{bar.max=now.total;bar.value=now.done}
    drawQueue(j);
    $("w-now").textContent=j.name||j.folder;
    return;
  }
  if(!j.folder)return;
  const found=await Promise.all(j.tasks.map(t=>request(`/api/proposals?task=${t}&folder=${encodeURIComponent(j.folder)}`).catch(()=>[])));
  if(wish.job!==j||pane!=="start"||!$("work"))return;
  j.tasks.forEach((t,i)=>{lists[t]=found[i];ticks[t]??=new Map();shownRows[t]??=ROWS});
  if(!j.tasks.includes(wish.view))wish.view=j.tasks[0];
  if(!$("r-notes"))$("work").replaceChildren(el("h3",{textContent:"4. Check the proposals"}),el("div",{id:"r-notes"}),el("div",{id:"r-tabs",className:"row",role:"group",ariaLabel:"Proposals by task"}),el("div",{id:"r-list"}));
  drawNotes(j);drawTabs(j);drawList();
}
/** What is being read, what comes next and what waits for later. Only the texts change, so that a box keeps the focus. */
function drawQueue(j){
  const box=$("w-kinds"),types=j.phase==="scan"?[]:j.types.filter(t=>t.total);
  if(box.childElementCount!==types.length){box.rows=types.map(({type})=>{
    const tick=el("input",{type:"checkbox",onchange:async()=>{
      const on=tick.checked;tick.busy=(tick.busy||0)+1;
      on?wish.later.delete(type):wish.later.add(type);drawTypes();
      await later(()=>request("/api/start/type",{type,on}));tick.busy--;
    }}),state=el("span",{className:"dim"});
    return {type,tick,state,node:el("label",{className:"tick"},tick,el("span",{textContent:typeName(type)}),state)}});box.replaceChildren(...box.rows.map(r=>r.node))}
  for(const {type,tick,state} of box.rows||[]){
    const t=j.types.find(t=>t.type===type),left=t.total-t.done;
    tick.disabled=!left;if(!tick.busy)tick.checked=t.on;
    const time=t.pace&&left?`, ${about(left*t.pace)}${t.done?" left":""}`:"",some=t.done?`${t.done} of ${t.total} read`:`${t.total} found`;
    state.textContent=!left?`${t.total} read`:!t.on?`${some}, for later${t.pace?` (${about(left*t.pace)})`:""}`:type===j.type?`${t.done} of ${t.total} read${time}`:`${some}, next${time}`;
  }
}
function drawNotes(j){
  const f=j.found,note=(text,label,again)=>el("p",{className:"dim"},text+" ",label?el("button",{type:"button",textContent:label,hint:"Read the files of this folder again. What you corrected is kept",onclick:()=>begin(again)}):null);
  const on=j.types.filter(t=>t.on).map(t=>t.type),waits=j.error?[]:j.types.filter(t=>f.unread[t.type]&&!(j.stopped&&t.on));
  $("r-notes").replaceChildren(...[el("p",{className:"path",textContent:j.folder}),
    wish.tips?el("p",{className:"dim"},"Sorta noticed how you name or place files. ",el("button",{type:"button",textContent:"See the suggested rules",onclick:guard(openWorkflows)})):null,
    j.error?el("p",{className:"bad",textContent:j.error}):null,
    j.stopped?el("p",{className:"dim"},"You stopped the reading. ",el("button",{type:"button",textContent:"Continue",hint:"Read the rest of the types you had chosen",onclick:()=>begin(false,on)})):null,
    waits.length?el("div",{id:"r-later",className:"row",role:"group",ariaLabel:"File types not read yet"},el("span",{className:"dim",textContent:"Not read yet. Choose a type to read it now:"}),...waits.map(t=>el("button",{type:"button",hint:"The AI reads only this type",
      textContent:`${typeName(t.type)} (${f.unread[t.type]}${t.pace?", "+about(f.unread[t.type]*t.pace):""})`,onclick:()=>{wish.later.delete(t.type);drawTypes();begin(false,[t.type])}}))):null,
    !f.total&&!j.error&&!j.stopped?note("No photos, videos or documents that Sorta can read were found in this folder."):null,
    f.failed?note(`${count(f.failed,"file")} could not be read. See Failed on the left.`):null,
    f.outdated&&j.tasks.includes("sort")?note(`The groups have changed since ${count(f.outdated,"file")} ${f.outdated===1?"was":"were"} read.`,"Sort again",false):null,
    f.earlier?note(`${count(f.earlier,"file")} ${f.earlier===1?"was":"were"} read by an earlier version, which often translated titles.`,"Read again",true):null,
    !f.earlier&&wish.ai&&f.models.some(m=>m!==wish.ai)?note(`Some files were read with ${f.models.filter(m=>m!==wish.ai).join(", ")}.`,`Read again with ${wish.ai}`,true):null].filter(Boolean));
}
function drawTabs(j){
  const had=$("r-tabs").contains(document.activeElement)?document.activeElement.dataset.view:null;
  $("r-tabs").replaceChildren(...j.tasks.map(t=>{const on=t===wish.view,b=el("button",{type:"button",className:on?"main":"",ariaPressed:String(on),textContent:`${TASKS.find(([k])=>k===t)[1]} (${lists[t].length})`,
    onclick:()=>{wish.view=t;drawTabs(j);drawList()}});b.dataset.view=t;return b}));
  if(had)[...$("r-tabs").children].find(b=>b.dataset.view===had)?.focus();
}
const ticked=(t,r)=>ticks[t].get(r.key)??r.sure;
const chosenRows=t=>lists[t].filter(r=>!r.fixed&&ticked(t,r));
const NOTHING={sort:"Nothing left to sort in this folder.",rename:"All files here have their names.",clean:"No such files found.",search:"Nothing to search yet."};
/** Draw the list of the open tab. While its files stay the same, only the texts change, so that typing goes on undisturbed. */
function drawList(){
  const t=wish.view,clashes=lists[t].filter(r=>r.clash).length,only=wish.clashes&&clashes>0,rows=only?lists[t].filter(r=>r.clash):lists[t],box=$("r-list"),shown=rows.slice(0,shownRows[t]),sign=[t,only,clashes].join()+"\n"+shown.map(r=>r.key).join("\n");
  if(box.sign===sign&&rows.length){shown.forEach((r,i)=>box.rows[i].update(r));return tally()}
  box.sign=sign;box.rows=shown.map(r=>proposal(t,r));
  if(!rows.length)return box.replaceChildren(el("p",{className:"dim",textContent:NOTHING[t]}));
  const all=on=>()=>{for(const r of rows)ticks[t].set(r.key,on);box.rows.forEach(n=>n.tick(on));tally()};
  box.replaceChildren(...[el("p",{className:"dim",textContent:{sort:"Click a file to see what is in it. Change its group or name here. Files that the AI was unsure about are not ticked.",rename:"Click a file to see what is in it. Change its name here. Files that the AI was unsure about are not ticked.",
      clean:"Click a file to see it. The ticked files move to _To Verify in the library. From there you can put them back or move them to the Trash.",search:"Click a file to see or correct its description and tags."}[t]}),
    clashes?el("div",{className:"row clash"},el("span",{textContent:count(clashes,"file")+" with a naming conflict"}),el("button",{type:"button",id:"r-clashes",textContent:only?"Show all files":"Show only these",onclick:()=>{wish.clashes=!only;drawList();$("r-clashes")?.focus()}})):null,
    t==="search"?null:el("div",{className:"row"},el("button",{type:"button",textContent:"Tick all",onclick:all(true)}),el("button",{type:"button",textContent:"Tick none",onclick:all(false)})),
    el("div",{className:"renames"},...box.rows.map(n=>n.node)),
    rows.length>shown.length?el("button",{type:"button",textContent:`Show ${Math.min(ROWS,rows.length-shown.length)} more of ${rows.length}`,onclick:()=>{shownRows[t]+=ROWS;drawList()}}):null,
    action(t)].filter(Boolean));
  tally();
}
function action(t){
  if(t==="search")return el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:"Search them",hint:"Show all items and go to the search field",onclick:guard(async()=>{status="";$("q").value="";filters.clear();showPeople(false);await refresh(false);$("q").focus()})}));
  const run=(id,path,doing,done,payload)=>async()=>{await saving;await batch(id,path,doing,done,payload)()},folder=wish.job.folder;
  const make={sort:()=>run("w-sort","/api/proposals/sort","Filing",(r,b)=>`${r.applied} ${b.move?"moved":"copied"} into the library`,()=>({folder,ids:chosenRows("sort").map(r=>r.id),move:wish.move})),
    rename:()=>run("w-rename","/api/proposals/rename","Renaming",r=>`${r.renamed} renamed. Undo restores the old names`,()=>({folder,paths:chosenRows("rename").map(r=>r.key)})),
    clean:()=>run("w-clean","/api/proposals/clean","Setting aside",r=>`${r.moved} set aside for checking`,()=>({folder,paths:chosenRows("clean").map(r=>r.key)}))}[t]();
  const mode=el("select",{id:"w-mode",ariaLabel:"Originals",hint:"Copy leaves the originals where they are. Move takes them out of their current folder",onchange:()=>{wish.move=mode.value==="move";tally()}},
    el("option",{value:"copy",textContent:"Keep the originals",selected:!wish.move}),el("option",{value:"move",textContent:"Move the originals",selected:wish.move}));
  return el("div",{className:"row"},t==="sort"?mode:null,el("button",{type:"button",id:"w-"+t,className:"main",hint:"Only the ticked files. You can undo this",onclick:make}));
}
function tally(){
  const t=wish.view,b=$("w-"+t);if(!b)return;
  const n=chosenRows(t).length;b.disabled=!n;
  b.textContent={sort:`${wish.move?"Move":"Copy"} ${count(n,"file")} into the library`,rename:`Rename ${count(n,"file")}`,clean:`Set ${count(n,"file")} aside`}[t];
}
/** One row of a list: what the file is, and what would happen to it. */
function proposal(t,first){
  let r=first;
  const box=el("input",{type:"checkbox",checked:!!ticked(t,r),ariaLabel:`Include ${r.old}`,onchange:()=>{ticks[t].set(r.key,box.checked);tally()}});
  const open=el("button",{type:"button",className:"link",hint:"Show the file, the text found in it and its tags",onclick:guard(()=>openItem(r.id))}),info=el("div",{className:"dim path"}),clash=el("div",{className:"clash"});
  const edit=body=>later(async()=>{await request("/api/files/"+r.id,body);if(current?.id===r.id&&!edited())await show(r.id);await refresh();if(body.file_name)await loadRules()});
  const name=el("input",{ariaLabel:`New name of ${r.old}`,spellcheck:false,onchange:()=>edit({file_name:name.value})}),ext=el("span",{className:"dim"}),into=el("span",{className:"dim path"});
  name.onkeydown=e=>{if(e.key==="Enter")name.blur()};
  const reset=el("button",{type:"button",textContent:"Undo my name",ariaLabel:`Undo my name for ${r.old}`,hint:"Go back to the name from the pattern",onclick:()=>edit({file_name:""})});
  const group=el("select",{ariaLabel:`Group of ${r.old}`,onchange:()=>edit({category:group.value})});
  group.fill=()=>{if(group.options.length<2)group.replaceChildren(...(r.categories.includes(r.category)?[]:[r.category]).concat(r.categories).map(c=>el("option",{value:c,textContent:c,selected:c===r.category})))};
  group.onfocus=group.fill;offerNew(group,()=>sectionsOf(r.kind),category=>edit({category}));
  const update=next=>{
    r=next;open.textContent=r.old;
    info.textContent=t==="search"?[r.title,r.category,r.tags.join(", ")].filter(Boolean).join(" · "):[t==="rename"&&r.folder!=="."?`in ${r.folder}`:"",t==="clean"?[r.folder,r.note].filter(Boolean).join(": "):r.note,t!=="clean"&&r.confidence==="low"?"The AI was unsure":"",r.rule?`Your rule: ${r.rule}`:""].filter(Boolean).join(" · ");
    clash.textContent=r.clash?r.clash+(t==="clean"||r.name===undefined?"":". A code keeps the names apart"):"";clash.hidden=!r.clash;
    if(document.activeElement!==name)name.value=r.name??"";
    ext.textContent=r.ext||"";reset.hidden=!r.custom;into.textContent=t==="sort"?`Goes to ${r.folder}`:"";
    if(t==="sort"&&group.value!==r.category)group.replaceChildren(el("option",{value:r.category,textContent:r.category,selected:true}));
  };
  update(r);
  const change=t==="sort"?[el("div",{className:"to"},group,name,ext,reset),into]:t==="rename"?[el("div",{className:"to"},"→",name,ext,reset)]:[];
  const node=el("div",{className:"proposal"},t==="search"||r.fixed?null:box,preview({id:r.id,kind:r.kind,name:r.old}),el("div",{},open,info,clash,...change));
  return {node,update,tick:on=>{box.checked=on}};
}
/** Follow the reading of a folder until it ends, whatever part of the page is open. */
async function followReading(){
  if(following)return;
  following=true;
  try{
    for(let seen=false;;await new Promise(r=>setTimeout(r,700))){
      const s=await api("/api/start");
      if(s.job.running){seen=true;await drawWork(s.job);continue}
      if(!seen&&!$("w-stop"))return;
      say(s.job.error||(s.job.stopped?"Stopped. What was read is kept":Object.keys(s.job.found.unread).length?"Sorta has read the types you chose":"Sorta has read the folder"),!!s.job.error);
      if(pane==="start"){await Promise.all([drawWork(s.job),overview(),loadTypes()]);if(!filling())$("work").scrollIntoView({block:"start"})}else if(!edited())await refresh();
      return;
    }
  }finally{following=false}
}

// The list of a select. The browser's own list covers the box and cannot be styled, so this one opens below it.
// With more than 5 choices, typing in the field on top narrows them down.
const menu=$("menu"),menuList=$("menu-list"),menuQ=$("menu-q"),SEARCH_FROM=6;let menuOf=null,menuY=0,menuAt=0,spelled="",spelledAt=0;
const plain=t=>t.normalize("NFD").replace(/\p{M}/gu,"").toLowerCase().replaceAll("ł","l");
const options=()=>[...menuList.querySelectorAll("[role=option]")];
function closeMenu(refocus){
  if(!menuOf)return;
  const s=menuOf;menuOf=null;menu.hidePopover();delete s.dataset.open;
  if(refocus&&s.isConnected)s.focus({preventScroll:true});
}
function markOption(i){
  menuAt=Math.max(0,Math.min(i,options().length-1));
  options().forEach((n,k)=>n.classList.toggle("at",k===menuAt));
  const n=options()[menuAt];
  for(const box of [menuQ,menuList])n?box.setAttribute("aria-activedescendant",n.id):box.removeAttribute("aria-activedescendant");
  n?.scrollIntoView({block:"nearest"});
}
function pickOption(){
  const s=menuOf,n=options()[menuAt];if(!n)return;
  if(n.act){closeMenu(true);pressed=null;return n.act()}
  const i=n.place,changed=s.selectedIndex!==i;
  closeMenu(true);
  if(changed&&s.isConnected){s.selectedIndex=i;for(const type of ["input","change"])s.dispatchEvent(new Event(type,{bubbles:true}))}
}
function fillMenu(){
  const words=plain(menuQ.value).split(/\s+/).filter(Boolean),all=[...menuOf.options].map((o,i)=>[o,i]).filter(([o])=>!o.hidden),found=all.filter(([o])=>words.every(w=>plain(`${o.dataset.group||""} ${o.textContent}`).includes(w)));
  const groups=new Map();  // the choices by heading, or all under none
  found.forEach(([o,i],k)=>{const n=el("div",{id:"option-"+i,role:"option",place:i,onclick:()=>{menuAt=k;pickOption()},onpointermove:()=>{if(menuAt!==k)markOption(k)}},o.textContent,o.dataset.note?el("span",{className:"note",textContent:o.dataset.note}):null);
    n.ariaSelected=String(o.selected);const g=o.dataset.group||"";groups.has(g)?groups.get(g).push(n):groups.set(g,[n])});
  menuList.replaceChildren(...[...groups].flatMap(([g,rows])=>{if(!g)return rows;const b=el("div",{role:"group",ariaLabel:g},el("div",{className:"group-name",textContent:g}),...rows);b.firstChild.setAttribute("aria-hidden","true");return [b]}));
  if(menuOf.makeNew){const s=menuOf,typed=menuQ.value.trim(),k=found.length;
    menuList.append(el("div",{id:"option-new",role:"option",className:"new",ariaSelected:"false",textContent:typed?`New group “${typed}”…`:"New group…",act:()=>s.makeNew(typed),onclick:()=>{menuAt=k;pickOption()},onpointermove:()=>{if(menuAt!==k)markOption(k)}}))}
  $("menu-none").textContent=found.length?"":`No match for “${menuQ.value.trim()}”`;menuList.hidden=!options().length;
  markOption(words.length?0:Math.max(0,found.findIndex(([o])=>o.selected)));
  return all.length;
}
function placeMenu(){
  const r=menuOf.getBoundingClientRect(),gap=4,edge=8,below=innerHeight-r.bottom-gap-edge,above=r.top-gap-edge;
  menu.style.maxHeight="";menuY=r.top;
  const wanted=Math.min(menu.offsetHeight,360),up=menu.dataset.up?menu.dataset.up==="yes":wanted>below&&above>below,height=Math.min(wanted,up?above:below);
  menu.dataset.up=up?"yes":"no";  // it stays on its side while the search makes it shorter
  menu.style.maxHeight=height+"px";
  menu.style.top=(up?r.top-gap-height:r.bottom+gap)+"px";
  menu.style.left=Math.max(edge,Math.min(r.left,innerWidth-menu.offsetWidth-edge))+"px";
}
function openMenu(s){
  s.fill?.();hideTip();closeMenu(false);s.closest("dialog,#side,header,main,aside")?.append(menu);  // inside the same part of the page, for screen readers
  menuOf=s;s.dataset.open="";menuQ.value="";delete menu.dataset.up;
  const name=s.ariaLabel||s.labels[0]?.firstChild.textContent||"Choices";
  menuList.setAttribute("aria-label",name);menuQ.setAttribute("aria-label",`Search: ${name}`);
  Object.assign(menu.style,{left:"0",top:"0",maxHeight:"",minWidth:"",maxWidth:""});menuQ.hidden=true;menu.showPopover();
  const r=s.getBoundingClientRect();
  menuQ.hidden=fillMenu()<SEARCH_FROM;
  Object.assign(menu.style,{minWidth:r.width+"px",maxWidth:`min(${Math.max(r.width,360)}px,calc(100vw - 16px))`});
  menu.style.minWidth=menu.offsetWidth+"px";  // and as wide as before
  placeMenu();
  (menuQ.hidden?menuList:menuQ).focus({preventScroll:true});markOption(menuAt);
}
menuQ.oninput=()=>{fillMenu();placeMenu()};
menu.addEventListener("mousedown",e=>{if(e.target!==menuQ)e.preventDefault()});  // a click in the list leaves the focus where it is
document.addEventListener("mousedown",e=>{
  const s=e.target.closest?.("select");if(!s||s.disabled||e.button)return;
  e.preventDefault();menuOf===s?closeMenu(true):openMenu(s);
});
document.addEventListener("keydown",e=>{
  if(e.target.tagName!=="SELECT"||e.metaKey||e.ctrlKey||!["Enter"," ","ArrowDown","ArrowUp"].includes(e.key))return;
  e.preventDefault();openMenu(e.target);
});
menu.onkeydown=e=>{
  e.stopPropagation();  // letters choose an option here, and are no shortcuts
  if(e.metaKey||e.ctrlKey)return;
  const searching=!menuQ.hidden,last=options().length-1;
  const to={ArrowDown:menuAt+1,ArrowUp:menuAt-1,PageDown:menuAt+8,PageUp:menuAt-8,...(searching?{}:{Home:0,End:last})}[e.key];
  const typing=!searching&&e.key.length===1&&(e.key!==" "||spelled&&Date.now()-spelledAt<700);
  if(to!==undefined)markOption(to);
  else if(e.key==="Escape"||e.key==="Tab")closeMenu(true);
  else if(e.key==="Enter"||e.key===" "&&!typing&&!searching)pickOption();
  else if(typing){
    spelled=(Date.now()-spelledAt<700?spelled:"")+e.key.toLowerCase();spelledAt=Date.now();
    const i=options().findIndex(n=>n.textContent.toLowerCase().startsWith(spelled));if(i>=0)markOption(i);
  }else return;
  if(e.key!=="Tab")e.preventDefault();
};
menu.addEventListener("focusout",e=>{if(!menu.contains(e.relatedTarget))closeMenu(false)});
addEventListener("resize",()=>closeMenu(true));
document.addEventListener("scroll",e=>{if(menuOf&&!menu.contains(e.target)&&menuOf.getBoundingClientRect().top!==menuY)closeMenu(true)},true);  // only when its box moved away

// One shared hint for everything with data-hint: on mouse hover, and on keyboard focus.
const tip=$("tip");let tipTimer;
function hideTip(){clearTimeout(tipTimer);if(tip.matches(":popover-open"))tip.hidePopover()}
function showTip(n){
  hideTip();
  tipTimer=setTimeout(()=>{
    if(!n.isConnected)return;
    tip.textContent=n.dataset.hint;tip.style.left=tip.style.top="0";tip.showPopover();  // a popover, so that it also shows above an open dialog
    const r=n.getBoundingClientRect(),t=tip.getBoundingClientRect(),below=r.bottom+6;
    tip.style.left=Math.max(8,Math.min(r.left,innerWidth-t.width-8))+"px";
    tip.style.top=(below+t.height>innerHeight-8?Math.max(8,r.top-t.height-6):below)+"px";
  },400);
}
const hinted=e=>e.target.closest?.("[data-hint]");
document.addEventListener("pointerover",e=>{
  if(e.pointerType!=="mouse")return;
  if(e.target===tip){clearTimeout(tipTimer);return}
  const n=hinted(e);if(n){if(!n.contains(e.relatedTarget))showTip(n)}else{clearTimeout(tipTimer);tipTimer=setTimeout(hideTip,150)}
});
document.addEventListener("focusin",e=>{const n=hinted(e);if(n?.matches(":focus-visible"))showTip(n);else hideTip()});
for(const type of ["focusout","pointerdown","keydown"])document.addEventListener(type,hideTip,true);
document.addEventListener("scroll",hideTip,true);
document.querySelectorAll("[data-hint]").forEach(n=>describe(n,n.dataset.hint));

// Files may have been deleted or moved in the Finder meanwhile, so look again when the user returns to the page.
addEventListener("focus",guard(async()=>{
  if(writing||$("plan").open)return;
  await refresh();
  if(current&&!edited())await show(current.id);
}));

let typing;$("q").oninput=()=>{showPeople(false);clearTimeout(typing);typing=setTimeout(guard(()=>refresh(false)),200)};
$("order").onchange=guard(()=>load());$("more").onclick=guard(()=>load({append:true}));
$("nav-toggle").onclick=()=>setMenu(!$("nav").classList.contains("open"));
/** Show how far the filing is: until `work` ends, or without it until the server says that nothing runs. */
async function followFiling(work){
  let ended=false;work?.then(()=>ended=true,()=>ended=true);
  const wait=()=>new Promise(r=>setTimeout(r,300));
  if(work)await wait();
  for(let seen=false;!ended;await wait()){
    const p=await api("/api/progress").catch(()=>null);
    if(ended)return;
    if(p?.running){seen=true;say(`${p.work}: ${p.done} of ${p.total}`,BUSY)}
    else if(!work){if(seen){say("Done");await refresh()}return}
  }
}
/** Bring an open pane up to date, keeping text that was typed but not saved. */
async function refreshPane(){
  const open={people:openPeople,groups:openGroups,names:openNames,workflows:openWorkflows}[side];if(!open)return;
  const key=n=>n.id||n.ariaLabel,fields=()=>[...$("side-body").querySelectorAll("input,textarea,select")];
  const typed=side==="people"?[]:fields().map(n=>[key(n),n.value]),unfolded=[...$("side-body").querySelectorAll("details[open]>summary")].map(n=>n.textContent);
  await open();
  for(const n of fields()){const was=typed.find(([k])=>k===key(n));if(was)n.value=was[1]}
  for(const n of $("side-body").querySelectorAll("details>summary"))if(unfolded.includes(n.textContent))n.parentElement.open=true;
}
let working=0;  // actions after which Undo does not know yet what it would reverse
/** Work on many items. The button rests a moment afterwards, so that a double click never starts a second round. */
const batch=(id,path,doing,done,payload=()=>({}))=>guard(async()=>{
  if(writing)throw stillBusy();
  if(held.has(id)||!canLeave())return;
  const body=payload(),focused=document.activeElement===$(id),rest=new Promise(r=>setTimeout(r,800));
  held.add(id);working++;setButtons();
  try{
    say((typeof doing==="function"?doing():doing)+"…",BUSY);
    const work=api(path,body);
    if(["apply","p-copy","p-move","p-trash"].includes(id))followFiling(work);
    const r=await work,errors=r.errors||[];
    say(done(r,body)+(errors.length?`, ${errors.length} failed (${errors.map(([name,err])=>`${name}: ${err}`).join("; ")})`:""),errors.length>0);
    if(current&&!edited())await show(current.id);
  }finally{
    try{await refresh();await refreshPane()}finally{
      working--;setButtons();await rest;held.delete(id);setButtons();
      if(focused&&document.activeElement===document.body)($(id)||(picked.size?$("p-clear"):null))?.focus();
    }
  }
});
$("confident").onclick=guard(async()=>{
  if(!canLeave())return;
  const sure=await api("/api/confident?q="+encodeURIComponent(shown.q)),box=$("plan"),close=()=>box.close(),cancel=el("button",{type:"button",textContent:"Cancel",onclick:close});
  box.setAttribute("aria-labelledby","plan-title");
  box.replaceChildren(
    el("h3",{id:"plan-title",textContent:`Approve ${items(sure.length)}?`}),
    el("p",{textContent:"The AI is sure about these and found no problem with them. They move to the Approved list. No file is copied or moved yet."}),
    el("div",{className:"list"},...sure.slice(0,300).map(i=>el("p",{},el("b",{textContent:i.title}),el("br"),el("span",{className:"dim",textContent:"Will go to "+i.target})))),
    sure.length>300?el("p",{className:"dim",textContent:`and ${sure.length-300} more`}):"",
    el("div",{className:"row end"},cancel,el("button",{type:"button",className:"main",textContent:`Approve ${items(sure.length)}`,hint:"Mark them as ready for the library",onclick:guard(async()=>{close();await batch("confident","/api/approve-confident","Approving",r=>`${r.approved} approved`,()=>({ids:sure.map(i=>i.id)}))()})})));
  box.showModal();cancel.focus();
});
$("apply-mode").onchange=drawView;
$("next").lastElementChild.onclick=guard(async()=>{if(!canLeave())return;status="approved";await refresh(false)});
$("apply").onclick=batch("apply","/api/apply",()=>$("apply-mode").value==="move"?"Moving":"Copying",(r,b)=>`${r.applied} ${b.move?"moved":"copied"} into the library`,()=>({move:$("apply-mode").value==="move",q:shown.q}));
$("undo").onclick=batch("undo","/api/undo","Undoing",r=>r.message,()=>({batch:last.undo_batch}));
/** Show what the address says: when the page opens, and after Back or Forward in the browser. */
async function place(first){
  const start=new URLSearchParams(location.search),queue=start.get("queue"),order=start.get("order");
  const panes={start:openStart,quarantined:openQuarantined},sides={people:openPeople,groups:openGroups,names:openNames,workflows:openWorkflows},setup=start.get("setup")||queue;
  $("q").value=start.get("q")||"";filters.clear();view=start.get("view")==="list"?"list":"one";
  for(const f of start.getAll("filter"))if(Object.hasOwn(FACETS,f.split(":")[0]))filters.add(f);
  $("order").value=[...$("order").options].some(o=>o.value===order)?order:"relevance";
  const beside=async()=>{if(Object.hasOwn(sides,setup))await sides[setup]()};
  if(Object.hasOwn(panes,queue)){await panes[queue]();return beside()}
  status=queue==="all"?"":STATUSES.some(([key])=>key&&key===queue)?queue:"analyzed";
  if(pane)showPeople(false);
  if(first&&!queue&&!wantedText()){  // with nothing to decide on, the work begins with a folder
    const {counts}=await api("/api/overview");
    if(!counts.analyzed&&!counts.approved)return openStart();
  }
  await refresh(false);await beside();
}
addEventListener("popstate",guard(async()=>{
  const reading=document.body.classList.contains("reading"),stay=!canLeave();
  if(stay||reading){  // Back first closes the details that cover the list
    history.pushState(null,"",address);
    if(!stay)closeDetails();
    return;
  }
  returning=true;try{if($("plan").open)$("plan").close();closeSide(false)}finally{returning=false}
  listed=null;await place(false);
}));
guard(place)(true);
guard(followReading)();
guard(followFiling)();  // the page may have been reloaded while filing went on
