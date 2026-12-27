const token=new URLSearchParams(location.search).get("t"),$=id=>document.getElementById(id);
const STATUSES=[["analyzed","To review","Analyzed items waiting for your decision"],["approved","Approved","Ready to file. Nothing moves until you choose File approved"],["applied","Filed","Items already in the library"],["flagged","Flagged","Damaged, poor or near-identical items that need a look"],["quarantined","Set aside","Files moved to _To Verify, with a way to put them back"],["skipped","Skipped","Items you chose not to file"],["pending","Not analyzed","Found but not analyzed yet. Choose their folder under Start"],["error","Failed","Items that could not be analyzed"],["","Everything","All items, whatever their status"]];
let status="analyzed",files=[],current=null,seq=0,msgTimer,pane="",drawing=false,dirty=false,poll,pressed=null,writing=0,last={},elsewhere=0,advancing=false,opener=null;
const PAGE=60,MAX_PAGE=300,narrow=matchMedia("(max-width:1000px)");
const people=new Set(),held=new Set();

const describe=(n,hint)=>{n.dataset.hint=hint;n.setAttribute("aria-description",hint);return n};
function el(tag,{hint,...props}={},...kids){
  const n=Object.assign(document.createElement(tag),props);
  if(hint)describe(n,hint);
  n.append(...kids.filter(k=>k!=null));
  return n;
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
  return data;
}
const guard=fn=>async(...a)=>{try{return await fn(...a)}catch(e){if(e.message||!(e instanceof Busy))say(e.message,!(e instanceof Busy))}};
const preview=f=>{
  const label=f.kind==="folder"?`FOLDER${f.file_count?` (${f.file_count})`:""}`:f.name.split(".").pop().toUpperCase();
  const none=()=>el("div",{className:"thumb",textContent:label});
  if(f.kind==="folder"||(f.kind==="document"&&!/\.pdf$/i.test(f.name)))return none();
  const q=token?`?t=${encodeURIComponent(token)}`:"";
  const i=el("img",{className:"thumb",alt:"",loading:"lazy",src:`/api/files/${f.id}/preview${q}`});
  i.onerror=()=>i.replaceWith(none());
  return i;
};
const query=()=>[$("q").value.trim(),status==="flagged"?"status:analyzed issue:any":status&&"status:"+status].filter(Boolean).join(" ");

/** Queue, search and order live in the address, so that a reload keeps them. Built from scratch: the token never gets in. */
function remember(){
  const p=new URLSearchParams(),queue=pane||status||"all",q=$("q").value.trim(),order=$("order").value;
  if(queue!=="analyzed")p.set("queue",queue);
  if(q)p.set("q",q);
  if(order!=="relevance")p.set("order",order);
  history.replaceState(null,"",String(p)?`/?${p}`:"/");
}
/** `append` shows one more page, `keep` reloads as many items as are shown now. */
async function load({append=false,keep=false}={}){
  remember();
  const mine=++seq,order=$("order").value,text=$("q").value.trim(),q=encodeURIComponent(query());
  const want=append?files.length+PAGE:keep?Math.max(PAGE,files.length):PAGE;
  let got=append?files:[],total,more=0;
  do{
    const page=await api(`/api/files?order=${order}&offset=${got.length}&limit=${Math.min(MAX_PAGE,want-got.length)}&q=${q}`);
    if(mine!==seq)return;
    total=page.total;got=got.concat(page.files);
    if(!page.files.length)break;
  }while(got.length<Math.min(want,total));
  if(!total&&text&&status){
    more=(await api(`/api/files?limit=1&q=${encodeURIComponent(text)}`)).total;
    if(mine!==seq)return;
  }
  files=got;elsewhere=more;
  $("total").textContent=`${total} item${total===1?"":"s"}`;
  $("more").hidden=!!pane||files.length>=total;
  if(current&&!files.some(f=>f.id===current.id)&&!edited()&&!advancing&&!pane){current=null;detail()}
  draw();
}
const cards=()=>[...document.querySelectorAll(".card")],cardOf=id=>cards().find(c=>c.dataset.id===String(id));
function markCurrent(){for(const c of cards()){const on=c.dataset.id===String(current?.id);c.classList.toggle("on",on);c.ariaPressed=String(on)}}
function draw(){
  const at=document.activeElement,had=$("grid").contains(at),place=cards().indexOf(at);
  $("grid").replaceChildren(...files.map(f=>{
    const card=el("button",{type:"button",className:"card",onclick:guard(()=>openItem(f.id))},preview(f),
      el("div",{className:"info"},el("strong",{textContent:f.title||f.name}),
        el("div",{className:"dim",textContent:[f.date,f.category].filter(Boolean).join(", ")}),
        f.issue?el("div",{className:"dim bad",textContent:f.issue_note}):f.error?el("div",{className:"dim bad",textContent:f.error}):f.confidence==="low"?el("div",{className:"dim bad",textContent:"Low confidence"}):null));
    card.dataset.id=f.id;return card;
  }));
  if(!files.length){
    const label=STATUSES.find(([key])=>key===status)[1];
    const empty=elsewhere?`Nothing in ${label}. ${elsewhere} match${elsewhere===1?"":"es"} in all items.`:$("q").value.trim()?"Nothing matches.":status==="analyzed"?"Nothing left to review.":status==="flagged"?"No flagged items left.":"Nothing here.";
    $("grid").append(el("p",{className:"dim",textContent:empty}));
    if(status==="analyzed"&&!elsewhere&&!$("q").value.trim())$("grid").append(el("button",{type:"button",className:"main",textContent:"Choose a folder",hint:"Point Sorta at a folder and choose what to do with it",onclick:guard(()=>openStart())}));
    if(elsewhere)$("grid").append(el("button",{type:"button",textContent:"Show all matches",hint:"Search all items, whatever their status",onclick:guard(async()=>{status="";await refresh(false)})}));
  }
  markCurrent();
  if(had)(cardOf(at.dataset.id)||cards()[Math.min(Math.max(place,0),files.length-1)])?.focus({preventScroll:true});
}

function navBtn(key,props,...kids){
  const b=el("button",{type:"button",...props},...kids);
  b.dataset.navKey=key;
  return b;
}
async function overview(){
  const focusedKey=document.activeElement?.closest?.("#nav")?document.activeElement.dataset.navKey:null;
  const o=await api("/api/overview"),all=Object.entries(o.counts).reduce((a,[k,n])=>k==="flagged"?a:a+n,0),nav=[
    navBtn("pane:start",{hint:"Choose a folder and what to do with it",className:pane==="start"?"on":"",ariaCurrent:pane==="start"?"page":"",onclick:guard(()=>openStart())},el("span",{textContent:"Start"}),el("span")),
    el("h2",{textContent:"Status"})];
  for(const [key,label,hint] of STATUSES){
    const isQ=key==="quarantined";
    const n=isQ?(o.set_aside||0):(key?o.counts[key]||0:all);
    if(!n&&["pending","error","skipped","flagged","quarantined"].includes(key))continue;
    const on=isQ?pane==="quarantined":(key===status&&!pane);
    nav.push(navBtn("status:"+key,{hint,className:on?"on":"",ariaCurrent:on?"page":"",onclick:guard(async()=>{
      if(!canLeave())return;
      if(isQ){await openQuarantined()}else{status=key;showPeople(false);await refresh(false)}
    })},el("span",{textContent:label}),el("span",{textContent:n})));
  }
  nav.push(
    navBtn("pane:people",{hint:"Name the faces in your photos",className:pane==="people"?"on":"",ariaCurrent:pane==="people"?"page":"",onclick:guard(()=>openPeople())},el("span",{textContent:"People (faces)"}),el("span")),
    navBtn("pane:groups",{hint:"Add or describe the groups that items are sorted into",className:pane==="groups"?"on":"",ariaCurrent:pane==="groups"?"page":"",onclick:guard(()=>openGroups())},el("span",{textContent:"Groups"}),el("span",{textContent:o.moves?`${o.moves} to move`:""})),
    navBtn("pane:names",{hint:"Choose how filed files and folders are named",className:pane==="names"?"on":"",ariaCurrent:pane==="names"?"page":"",onclick:guard(()=>openNames())},el("span",{textContent:"File names"}),el("span"))
  );
  for(const [facet,items] of Object.entries(o.facets)){
    if(!items.length)continue;
    nav.push(el("h2",{textContent:{type:"Type",event:"Event",topic:"Topic",org:"Organization",person:"Person",place:"Place",year:"Year"}[facet]}));
    for(const [name,n] of items.slice(0,12)){
      const term=`${facet}:${name}`,on=$("q").value.split(/\s+/).includes(term);
      nav.push(navBtn("facet:"+term,{className:on?"on":"",ariaPressed:String(on),hint:on?`Stop filtering by ${name}`:`Show only items tagged ${name}`,onclick:guard(async()=>{
        const w=$("q").value.split(/\s+/).filter(Boolean);
        $("q").value=(on?w.filter(x=>x!==term):[...w,term]).join(" ");
        showPeople(false);
        await refresh(false);
      })},el("span",{textContent:name}),el("span",{textContent:n})));
    }
  }
  people.clear();for(const [n] of o.facets.person)people.add(n);
  $("queues").replaceChildren(...nav);
  if(focusedKey){
    const target=[...$("nav").querySelectorAll("button")].find(b=>b.dataset.navKey===focusedKey);
    if(target)target.focus();
  }
  last=o;setButtons();
}
function setButtons(){
  const off={apply:!last.counts?.approved,undo:!last.undoable,confident:!last.counts?.analyzed};
  for(const id in off)$(id).disabled=off[id]||held.has(id);
}
/** After a change the list keeps its length and place; a new search or queue starts at the top. */
const refresh=(keep=true)=>Promise.all([pane==="quarantined"?loadQuarantined():pane==="start"?api("/api/start").then(s=>drawWork(s.job)):load({keep}),overview()]);

async function show(id){
  if(current?.id!==id){if(!canLeave())return;drawing=false}
  const other=current?.id!==id;
  dirty=false;current=await api("/api/files/"+id);detail();markCurrent();
  if(other)$("detail").scrollTop=0;
}
/** Show an item because the user asked for it. In a narrow window its details then cover the list. */
async function openItem(id){
  const from=pressed;
  if(current?.id!==id||!edited())await show(id);
  if(current?.id!==id)return;
  opener=from;
  if(narrow.matches){cover(true);$("back").focus()}
}
function cover(on){
  document.body.classList.toggle("reading",on);
  for(const n of document.querySelectorAll("header,nav,main"))n.inert=on&&narrow.matches;
}
narrow.onchange=()=>cover(document.body.classList.contains("reading")&&narrow.matches);
function closeDetails(){
  if(!document.body.classList.contains("reading")){if(document.activeElement===document.body)document.querySelector("#nav [aria-current=page]")?.focus();return}
  cover(false);
  const card=pane?null:cardOf(current?.id),to=card||(opener?.isConnected?opener:pane?$("people").querySelector("button"):cards()[0]);
  to?.focus({preventScroll:true});card?.scrollIntoView({block:"nearest"});
}
function detail(){
  const f=current,box=$("detail"),at=box.contains(document.activeElement)?document.activeElement:null;
  if(!f){box.replaceChildren(el("p",{className:"dim",textContent:"Select an item to review it."}));if(at||document.body.classList.contains("reading"))closeDetails();return}
  const filed=f.status==="applied",markDirty=()=>{dirty=true};
  const field=(name,node)=>{node.id="f-"+name;node.addEventListener("input",markDirty);node.addEventListener("change",markDirty);return node};
  const tags=el("div",{id:"tags"},...f.tags.map(t=>el("button",{type:"button",textContent:t+" ×",hint:"Remove this tag",onclick:guard(()=>save({tags:f.tags.filter(x=>x!==t)}))})));
  const add=el("input",{id:"f-newtag",placeholder:"Add tag, e.g. topic:garden or org:acme",ariaLabel:"Add tag",hint:"Press Enter to add the tag. Approve and Save add it too"});
  add.onkeydown=guard(async e=>{if(e.key==="Enter"&&add.value.trim()){await save({});$("f-newtag").focus()}});
  const cat=field("category",el("select",{disabled:!f.category||f.status==="quarantined"},...(f.category&&!f.categories.includes(f.category)?[f.category]:[]).concat(f.categories).map(c=>el("option",{textContent:c,value:c,selected:c===f.category}))));
  const source={content:"from the text",metadata:f.kind==="video"?"from the video":"from the photo",filename:"from the file name",modified:"from the file's change date",user:"set by you"}[f.date_source]||"not known yet";
  const facts=Object.entries(f.meta).map(([k,v])=>`${k}: ${v}`).join(", ");
  const ready=["analyzed","approved","skipped"].includes(f.status);
  box.replaceChildren(...[el("button",{type:"button",id:"back",textContent:"Back",hint:"Return to the list",onclick:()=>{if(canLeave())closeDetails()}}),markable(f),
    el("label",{textContent:"Title"},field("title",el("input",{value:f.title}))),
    el("label",{textContent:"Group"},cat),
    el("label",{textContent:`Date (${source})`},field("date",el("input",{type:"date",value:f.date,disabled:filed}))),
    f.file_name?el("label",{textContent:"New file name"},field("file",el("input",{value:f.file_name,spellcheck:false}))):null,
    el("label",{textContent:"Summary"},field("summary",el("textarea",{value:f.summary,rows:3}))),
    el("h2",{textContent:"Tags"}),tags,add,
    f.issue?el("p",{className:"bad",textContent:f.issue_note}):null,
    f.error&&f.error!==f.issue_note?el("p",{className:"bad",textContent:f.error}):null,
    f.issue&&f.status==="analyzed"?el("button",{type:"button",textContent:"This one is fine",hint:"Clear the flag and do not flag it again",onclick:guard(()=>save({keep:true}))}):null,
    f.status==="quarantined"?el("button",{type:"button",textContent:"Put back",hint:"Return it to its original folder and do not flag it again",onclick:guard(async()=>{if(!canLeave())return;const r=await api(`/api/files/${f.id}/put-back`,{});say(r.errors.length?r.errors[0][1]:"Back in its original place",r.errors.length>0);await show(f.id);await refresh()})}):null,
    f.proposed?el("p",{textContent:`Suggested group: ${f.proposed}. ${f.proposed_note} Decide under Groups.`}):null,
    el("div",{className:"row"},ready?el("button",{type:"button",id:"approve",className:"main",textContent:f.status==="approved"?"Approved":"Approve",hint:"Save your edits and mark it ready to file. Shortcut: A",onclick:()=>decide("approved")}):null,
      ready?el("button",{type:"button",textContent:"Skip",hint:"Save your edits and leave the file where it is. Shortcut: S",onclick:()=>decide("skipped")}):null,
      el("button",{type:"button",textContent:"Save",hint:filed?"Save your edits. A new group moves the file to that folder":"Save your edits without approving",onclick:guard(async()=>{await save({});say("Saved")})}),
      f.kind==="folder"&&!filed?el("button",{type:"button",textContent:"Split into files",hint:"List each file in this folder as its own item. The files stay where they are",onclick:guard(async()=>{if(!canLeave())return;const r=await api(`/api/files/${f.id}/split`,{});current=null;detail();await refresh();say(`Split folder into ${r.new+r.duplicate+r.unchanged} files`)})}):null,
      el("button",{type:"button",textContent:f.finder?"Show in Finder":"Show in folder",hint:"Open the folder that holds this file",onclick:guard(()=>api(`/api/files/${f.id}/reveal`,{}))})),
    f.kind==="folder"&&f.entries?.length?el("details",{},el("summary",{textContent:`Files inside (${f.entries.length})`}),el("pre",{textContent:f.entries.map(e=>e.path).join("\n")})):null,
    ...faceBox(f),
    el("h2",{textContent:filed?"Filed at":f.status==="quarantined"?"Set aside at":"Will be filed at"}),el("div",{className:"path",textContent:f.target||"Not analyzed yet"}),
    f.paths.length?el("h2",{textContent:f.paths.length>1?`Original (${f.paths.length} identical copies)`:"Original"}):null,...f.paths.map(p=>el("div",{className:"path",textContent:p})),
    facts?el("h2",{textContent:"Details"}):null,facts?el("div",{className:"path",textContent:facts}):null,
    f.excerpt?el("h2",{textContent:"Text found"}):null,f.excerpt?el("pre",{textContent:f.excerpt}):null].filter(Boolean));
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
  advancing=true;try{await save({status:s})}finally{advancing=false}
  if(current?.id!==id||edited())return;  // the user went on, or typed, in the meantime
  const stays=files.some(f=>f.id===id),next=files[stays?i+1:Math.min(i,files.length-1)];
  if(next){await show(next.id);if(!document.body.classList.contains("reading"))cardOf(next.id)?.scrollIntoView({block:"nearest"})}
  else if(!stays){current=null;detail()}
});
const step=guard(async d=>{const i=files.findIndex(f=>f.id===current?.id),n=files[i<0?0:i+d];if(!n)return;
  await show(n.id);
  const card=cardOf(current?.id);if(cards().includes(document.activeElement))card?.focus({preventScroll:true});
  card?.scrollIntoView({block:"nearest"});
});
document.onkeydown=e=>{
  if(pane||$("plan").open||e.metaKey||e.ctrlKey||e.altKey||/INPUT|TEXTAREA|SELECT/.test(e.target.tagName))return;
  if(e.repeat&&!/^[jk]$/i.test(e.key))return;  // a held key steps through the list, but decides only once
  const act={a:()=>decide("approved"),s:()=>decide("skipped"),j:()=>step(1),k:()=>step(-1),"/":()=>$("q").focus()}[e.key.toLowerCase()];
  if(act){e.preventDefault();act()}
};

$("triage").onclick=guard(async()=>{
  const plan=await api("/api/triage"),box=$("plan"),close=()=>box.close(),closeBtn=el("button",{type:"button",textContent:"Close",onclick:close});
  box.setAttribute("aria-labelledby","plan-title");
  box.replaceChildren(
    el("h3",{id:"plan-title",textContent:plan.length?`Move ${plan.length} file${plan.length===1?"":"s"} to a folder for checking?`:"Nothing to set aside"}),
    el("p",{textContent:plan.length?"They leave their current place and wait in “_To Verify” inside the library. Sorta never deletes them; that is up to you. You can undo this.":"No duplicates, damaged or poor files were found."}),
    el("div",{className:"list"},...plan.slice(0,300).map(i=>el("p",{},el("b",{textContent:i.folder+": "}),i.src,el("br"),el("span",{className:"dim",textContent:i.note})))),
    plan.length>300?el("p",{className:"dim",textContent:`and ${plan.length-300} more`}):"",
    el("div",{className:"row"},...(plan.length?[el("button",{type:"button",className:"main",textContent:"Move them",hint:"Move the listed files to _To Verify. You can undo this",onclick:guard(async()=>{close();await batch("triage","/api/triage","Setting aside",r=>`${r.moved} set aside for checking`)()})})]:[]),closeBtn)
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
    el("p",{className:"dim",textContent:items.length?"Every file currently in “_To Verify”, including duplicates and flagged files. Put back any file to restore it to its original location.":"Everything set aside has been put back."}),
    ...items.map(i=>el("div",{className:"group"},
      el("b",{textContent:i.title}),
      el("span",{className:"dim",textContent:`  (${i.action==="duplicate"?"Duplicate":"Flagged"})`}),
      el("div",{className:"dim",textContent:i.reason}),
      el("div",{className:"path",textContent:"Was: "+i.src}),
      el("div",{className:"path",textContent:"Now: "+i.dst}),
      el("div",{className:"row"},
        el("button",{type:"button",className:"main",textContent:"Put back",hint:"Return this file to its original folder",onclick:()=>restore(i.op_id)}),
        el("button",{type:"button",textContent:"Show details",hint:"Open the details of this item",onclick:guard(()=>openItem(i.file_id))})
      )
    ))
  );
}

const crop=(id,props={})=>{
  const q=token?`?t=${encodeURIComponent(token)}`:"";
  return el("img",{src:`/api/faces/${id}/crop${q}`,loading:"lazy",alt:"Face",...props});
};
function showPeople(name){pane=name||"";$("people").hidden=!pane;$("grid").hidden=$("bar").hidden=!!pane;if(pane)$("more").hidden=true;remember()}
async function openPeople(){showPeople("people");drawPeople(await api("/api/people"));await overview()}
function drawPeople(p){
  const box=$("people");
  if(!p.ready)return box.replaceChildren(el("h3",{textContent:"Face recognition is off"}),el("p",{textContent:"Turn it on in the terminal with: sorta faces setup. It runs locally on your machine."}));
  const send=guard(async(ids,action,person)=>{drawPeople(await api("/api/faces",{ids,action,person}));await overview()});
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
    el("h3",{textContent:"People"}),...(p.people.length?p.people.map(x=>el("div",{className:"group"},el("b",{textContent:x.name}),`: ${x.examples} examples, ${x.counter} counter-examples, found on ${x.faces} faces`+(x.examples<5?". Five or more examples work better.":""),
      x.ids.length?el("details",{},el("summary",{textContent:"Examples picked from your photos"}),el("p",{className:"dim",textContent:"Click a picture that is wrong or poor to take it out of the examples."}),el("div",{className:"faces"},...x.ids.map(id=>el("button",{type:"button",className:"face",hint:"Take out of the examples",onclick:()=>send([id],"release")},crop(id))))):"")):[el("p",{className:"dim",textContent:"Nobody named yet."})]));
}
function faceBox(f){
  if(!f.faces)return[];
  const send=guard(async(id,action,person)=>{if(!canLeave())return;await api("/api/faces",{ids:[id],action,person});await show(f.id);await overview()});
  const row=x=>{const i=el("input",{placeholder:"Name",value:x.person||x.guess||"",ariaLabel:"Name of this face"});i.setAttribute("list","known");const go=()=>i.value.trim()?send(x.id,"name",i.value):i.focus();
    i.onkeydown=e=>{if(e.key==="Enter")go()};
    const state=x.label==="user"?`Example of ${x.person}`:x.person?`Recognized as ${x.person}`:x.label==="ignored"?"Marked as a stranger":x.guess?`Maybe ${x.guess}?`:"Not recognized";
    return el("div",{className:"facerow"},crop(x.id),el("div",{},el("div",{className:"dim",textContent:state}),el("div",{className:"row"},i,el("button",{type:"button",textContent:x.label==="user"?"Rename":"Add to examples",hint:"Use the typed name for this face and learn from it",onclick:go}),
      x.label==="user"?el("button",{type:"button",textContent:"Take out",hint:"Stop using this face as an example",onclick:()=>send(x.id,"release")}):x.person||x.guess?el("button",{type:"button",textContent:"No",hint:"Remember that this is someone else",ariaLabel:"No, not "+(x.person||x.guess),onclick:()=>send(x.id,"reject")}):x.label!=="ignored"?el("button",{type:"button",textContent:"Stranger",hint:"Mark as someone you do not know",onclick:()=>send(x.id,"ignore")}):null)))};
  return [el("h2",{textContent:"Faces"}),el("datalist",{id:"known"},...[...people].map(n=>el("option",{value:n}))),...f.faces.map(row),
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
async function openNames(){showPeople("names");drawNames(await api("/api/names"));await overview()}
function drawNames(p){
  const rename=guard(async ids=>{const r=await api("/api/rename",{ids});say(r.errors.length?r.errors[0][1]:`${r.renamed} renamed. Undo last restores the old names`,r.errors.length>0);await openNames()});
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
  $("people").replaceChildren(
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
async function openGroups(){showPeople("groups");const g=await api("/api/groups");drawGroups(g);await overview()}
const filling=()=>/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)||document.activeElement===menu;  // a redraw would interrupt the user
function drawGroups(g){
  const box=$("people"),save=guard(async b=>{drawGroups(await api("/api/groups",b));say("Saved")}),j=g.job;
  const check=guard(async group=>{drawGroups(await api("/api/resort",{group}))});
  const decideMoves=guard(async(ids,accept)=>{const r=await api("/api/moves",{ids,accept});say(r.errors.length?r.errors[0][1]:accept?`${r.moved} moved. Undo last reverses it`:"Kept where it is",r.errors.length>0);await openGroups()});
  clearTimeout(poll);if(j.running)poll=setTimeout(guard(async()=>{if(pane==="groups"&&!filling())await openGroups();else if(pane==="groups")drawGroupsLater()}),1000);
  const name=el("input",{id:"g-name",placeholder:"Name, e.g. Rental Flat"}),about=el("textarea",{id:"g-about",rows:2,placeholder:"What belongs here? e.g. Lease, rent, repairs and bills for the flat at 5 Hill Road"}),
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
      const added=r.groups.find(x=>!before.has(x.name));if(!added){drawGroups(r);return say("That group exists; its description was updated")}await check(added.name)})}),
      el("button",{type:"button",textContent:"Check everything against all groups",hint:"The AI compares every sorted item with all groups. This can take a while",disabled:j.running,onclick:()=>check(null)})),
    list("Your groups",g.groups.filter(x=>x.custom)),list("Built-in document groups",g.groups.filter(x=>!x.custom&&x.section==="document")),list("Built-in photo and video groups",g.groups.filter(x=>!x.custom&&x.section==="media")));
}
function drawGroupsLater(){poll=setTimeout(guard(async()=>{if(pane!=="groups")return;filling()?drawGroupsLater():await openGroups()}),1000)}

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
const wish={folder:"",tasks:new Set(["sort"]),config:null,job:null,view:"",clashes:false,move:false,open:new Set()};
const lists={},ticks={},shownRows={},ROWS=100;  // proposals by task, the user's own ticks, and how many rows are drawn
let following=false,saving=Promise.resolve();
const count=(n,one,many=one+"s")=>`${n} ${n===1?one:many}`;
/** Save small edits one after the other. A click that follows waits for them, instead of being lost. */
const later=fn=>saving=saving.then(guard(fn));
async function openStart(){
  showPeople("start");
  const s=await api("/api/start");
  if(pane!=="start")return;
  if(!wish.folder&&s.job.folder){wish.folder=s.job.folder;wish.tasks=new Set(s.job.tasks)}
  wish.config=s.config;drawStart(s);await Promise.all([drawWork(s.job),overview()]);
}
const typedPatterns=()=>Object.fromEntries([...document.querySelectorAll("#people input[data-pattern]")].map(n=>[n.dataset.pattern,n.value]));
const begin=again=>guard(async()=>{
  await saving;
  const patterns=typedPatterns();if(Object.keys(patterns).length)await api("/api/config",{patterns});
  const r=await api("/api/start",{folder:wish.folder,tasks:[...wish.tasks],again});
  wish.folder=$("s-folder").value=r.job.folder;wish.config=r.config;
  for(const o of [lists,ticks,shownRows])for(const k in o)delete o[k];
  await drawWork(r.job);$("work").scrollIntoView({block:"start"});followReading();
})();
function drawStart(s){
  const path=el("input",{id:"s-folder",value:wish.folder,placeholder:"~/Downloads",spellcheck:false,ariaLabel:"Folder",oninput:()=>{wish.folder=path.value}});
  const use=folder=>{path.value=wish.folder=folder};
  path.onkeydown=e=>{if(e.key==="Enter")begin(false)};
  $("people").replaceChildren(el("div",{className:"start"},
    el("h3",{textContent:"1. Choose a folder with photos and documents"}),
    el("div",{className:"row"},path,s.chooser?el("button",{type:"button",id:"s-choose",textContent:"Choose…",hint:"Opens the folder window of your computer",onclick:guard(async()=>{const r=await api("/api/choose-folder",{});if(r.folder)use(r.folder)})}):null),
    s.places.length?el("div",{className:"row"},...s.places.map(p=>el("button",{type:"button",textContent:p.name,hint:p.path,onclick:()=>use(p.path)}))):null,
    el("fieldset",{},el("legend",{textContent:"2. Choose what to do, one or more"}),el("div",{className:"tasks"},...TASKS.map(taskCard))),
    el("details",{id:"ai",className:"task",open:wish.open.has("ai"),ontoggle:e=>{e.target.open?wish.open.add("ai"):wish.open.delete("ai")}},el("summary",{id:"ai-now",textContent:"AI model"}),el("div",{id:"ai-form"})),
    el("div",{className:"row"},el("button",{type:"button",id:"s-begin",className:"main",textContent:"Start",hint:"Read the folder. No file is moved or renamed until you confirm",onclick:()=>begin(false)})),
    el("p",{className:"dim",textContent:"Sorta only reads the folder at first, with AI on your own computer. Nothing is moved or renamed until you confirm."}),
    el("div",{id:"work"})));
  guard(async()=>drawAI(await request("/api/ai")))();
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
  const c=wish.config,make={sort:sortSettings,rename:()=>patternFields("rename"),clean:cleanSettings}[key];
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
    ...patternFields("sort")];
}
function cleanSettings(c){
  const boxes=Object.entries(CLEAN).map(([value])=>el("input",{type:"checkbox",value,checked:c.clean.includes(value),onchange:()=>configure({clean:boxes.filter(b=>b.checked).map(b=>b.value)})}));
  return boxes.map(b=>el("label",{className:"tick"},b,el("span",{textContent:CLEAN[b.value]})));
}
/** How far the reading is, or what came out of it. */
async function drawWork(j){
  wish.job=j;
  if(pane!=="start"||!$("work"))return;
  $("s-begin").disabled=j.running;
  if(j.running){
    if(!$("w-stop"))$("work").replaceChildren(el("h3",{id:"w-title"}),el("progress",{id:"w-bar",ariaLabel:"Progress"}),el("p",{id:"w-now",className:"dim path"}),
      el("div",{className:"row"},el("button",{type:"button",id:"w-stop",textContent:"Stop",hint:"Stop after the current file. What was read is kept",onclick:guard(async()=>{await api("/api/start/stop",{});say("Stopping after the current file")})})));
    const scanning=j.phase==="scan",bar=$("w-bar");
    $("w-title").textContent=scanning?`Looking through the folder: ${count(j.done,"file")}`:j.total?`Reading files: ${j.done} of ${j.total}`:"Reading files";
    if(scanning||!j.total)bar.removeAttribute("value");else{bar.max=j.total;bar.value=j.done}
    $("w-now").textContent=j.name||j.folder;
    return;
  }
  if(!j.folder)return;
  const found=await Promise.all(j.tasks.map(t=>request(`/api/proposals?task=${t}&folder=${encodeURIComponent(j.folder)}`).catch(()=>[])));
  if(wish.job!==j||pane!=="start"||!$("work"))return;
  j.tasks.forEach((t,i)=>{lists[t]=found[i];ticks[t]??=new Map();shownRows[t]??=ROWS});
  if(!j.tasks.includes(wish.view))wish.view=j.tasks[0];
  if(!$("r-notes"))$("work").replaceChildren(el("h3",{textContent:"3. Check the proposals"}),el("div",{id:"r-notes"}),el("div",{id:"r-tabs",className:"row",role:"group",ariaLabel:"Proposals by task"}),el("div",{id:"r-list"}));
  drawNotes(j);drawTabs(j);drawList();
}
function drawNotes(j){
  const f=j.found,note=(text,label,again)=>el("p",{className:"dim"},text+" ",label?el("button",{type:"button",textContent:label,hint:"Read the files of this folder again. What you corrected is kept",onclick:()=>begin(again)}):null);
  $("r-notes").replaceChildren(...[el("p",{className:"path",textContent:j.folder}),
    j.error?el("p",{className:"bad",textContent:j.error}):null,
    j.stopped?note("You stopped the reading.","Continue",false):null,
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
      clean:"Click a file to see it. The ticked files move to _To Verify in the library; Sorta never deletes them.",search:"Click a file to see or correct its description and tags."}[t]}),
    clashes?el("div",{className:"row clash"},el("span",{textContent:count(clashes,"file")+" with a naming conflict"}),el("button",{type:"button",id:"r-clashes",textContent:only?"Show all files":"Show only these",onclick:()=>{wish.clashes=!only;drawList();$("r-clashes")?.focus()}})):null,
    t==="search"?null:el("div",{className:"row"},el("button",{type:"button",textContent:"Tick all",onclick:all(true)}),el("button",{type:"button",textContent:"Tick none",onclick:all(false)})),
    el("div",{className:"renames"},...box.rows.map(n=>n.node)),
    rows.length>shown.length?el("button",{type:"button",textContent:`Show ${Math.min(ROWS,rows.length-shown.length)} more of ${rows.length}`,onclick:()=>{shownRows[t]+=ROWS;drawList()}}):null,
    action(t)].filter(Boolean));
  tally();
}
function action(t){
  if(t==="search")return el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:"Search them",hint:"Show all items and go to the search field",onclick:guard(async()=>{status="";$("q").value="";showPeople(false);await refresh(false);$("q").focus()})}));
  const run=(id,path,doing,done,payload)=>async()=>{await saving;await batch(id,path,doing,done,payload)()},folder=wish.job.folder;
  const make={sort:()=>run("w-sort","/api/proposals/sort","Filing",(r,b)=>`${r.applied} ${b.move?"moved":"copied"} into the library`,()=>({folder,ids:chosenRows("sort").map(r=>r.id),move:wish.move})),
    rename:()=>run("w-rename","/api/proposals/rename","Renaming",r=>`${r.renamed} renamed. Undo last restores the old names`,()=>({folder,paths:chosenRows("rename").map(r=>r.key)})),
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
  const edit=body=>later(async()=>{await request("/api/files/"+r.id,body);if(current?.id===r.id&&!edited())await show(r.id);await refresh()});
  const name=el("input",{ariaLabel:`New name of ${r.old}`,spellcheck:false,onchange:()=>edit({file_name:name.value})}),ext=el("span",{className:"dim"}),into=el("span",{className:"dim path"});
  name.onkeydown=e=>{if(e.key==="Enter")name.blur()};
  const reset=el("button",{type:"button",textContent:"Undo my name",ariaLabel:`Undo my name for ${r.old}`,hint:"Go back to the name from the pattern",onclick:()=>edit({file_name:""})});
  const group=el("select",{ariaLabel:`Group of ${r.old}`,onchange:()=>edit({category:group.value})});
  group.fill=()=>{if(group.options.length<2)group.replaceChildren(...(r.categories.includes(r.category)?[]:[r.category]).concat(r.categories).map(c=>el("option",{value:c,textContent:c,selected:c===r.category})))};
  group.onfocus=group.fill;
  const update=next=>{
    r=next;open.textContent=r.old;
    info.textContent=t==="search"?[r.title,r.category,r.tags.join(", ")].filter(Boolean).join(" · "):[t==="rename"&&r.folder!=="."?`in ${r.folder}`:"",t==="clean"?[r.folder,r.note].filter(Boolean).join(": "):r.note,t!=="clean"&&r.confidence==="low"?"The AI was unsure":""].filter(Boolean).join(" · ");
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
      say(s.job.error||(s.job.stopped?"Stopped. What was read is kept":"Sorta has read the folder"),!!s.job.error);
      if(pane==="start"){await Promise.all([drawWork(s.job),overview()]);if(!filling())$("work").scrollIntoView({block:"start"})}else if(!edited())await refresh();
      return;
    }
  }finally{following=false}
}

// The list of a select. The browser's own list covers the box and cannot be styled, so this one opens below it.
const menu=$("menu");let menuOf=null,menuAt=0,spelled="",spelledAt=0;
function closeMenu(refocus){
  if(!menuOf)return;
  const s=menuOf;menuOf=null;menu.hidePopover();delete s.dataset.open;
  if(refocus&&s.isConnected)s.focus({preventScroll:true});
}
function markOption(i){
  menuAt=Math.max(0,Math.min(i,menu.children.length-1));
  [...menu.children].forEach((n,k)=>n.classList.toggle("at",k===menuAt));
  const n=menu.children[menuAt];if(!n)return;
  menu.setAttribute("aria-activedescendant",n.id);n.scrollIntoView({block:"nearest"});
}
function pickOption(){
  const s=menuOf,i=menuAt,changed=s.selectedIndex!==i;
  closeMenu(true);
  if(changed&&s.isConnected){s.selectedIndex=i;for(const type of ["input","change"])s.dispatchEvent(new Event(type,{bubbles:true}))}
}
function openMenu(s){
  s.fill?.();hideTip();closeMenu(false);s.closest("header,main,aside")?.append(menu);  // inside the same part of the page, for screen readers
  menuOf=s;s.dataset.open="";
  menu.setAttribute("aria-label",s.ariaLabel||s.labels[0]?.firstChild.textContent||"Choices");
  menu.replaceChildren(...[...s.options].map((o,i)=>{const n=el("div",{id:"option-"+i,role:"option",textContent:o.textContent,onclick:()=>{menuAt=i;pickOption()},onpointermove:()=>{if(menuAt!==i)markOption(i)}});n.ariaSelected=String(o.selected);return n}));
  Object.assign(menu.style,{left:"0",top:"0",maxHeight:"",minWidth:"",maxWidth:""});menu.showPopover();
  const r=s.getBoundingClientRect(),gap=4,edge=8,below=innerHeight-r.bottom-gap-edge,above=r.top-gap-edge;
  Object.assign(menu.style,{minWidth:r.width+"px",maxWidth:`min(${Math.max(r.width,360)}px,calc(100vw - 16px))`});
  const wanted=Math.min(menu.offsetHeight,320),up=wanted>below&&above>below,height=Math.min(wanted,up?above:below);
  menu.style.maxHeight=height+"px";
  menu.style.top=(up?r.top-gap-height:r.bottom+gap)+"px";
  menu.style.left=Math.max(edge,Math.min(r.left,innerWidth-menu.offsetWidth-edge))+"px";
  menu.focus({preventScroll:true});markOption(s.selectedIndex);
}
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
  const to={ArrowDown:menuAt+1,ArrowUp:menuAt-1,Home:0,End:menu.children.length-1,PageDown:menuAt+8,PageUp:menuAt-8}[e.key];
  const typing=e.key.length===1&&(e.key!==" "||spelled&&Date.now()-spelledAt<700);
  if(to!==undefined)markOption(to);
  else if(e.key==="Escape"||e.key==="Tab")closeMenu(true);
  else if(e.key==="Enter"||e.key===" "&&!typing)pickOption();
  else if(typing){
    spelled=(Date.now()-spelledAt<700?spelled:"")+e.key.toLowerCase();spelledAt=Date.now();
    const i=[...menu.children].findIndex(n=>n.textContent.toLowerCase().startsWith(spelled));if(i>=0)markOption(i);
  }else return;
  if(e.key!=="Tab")e.preventDefault();
};
menu.addEventListener("focusout",()=>closeMenu(false));
addEventListener("resize",()=>closeMenu(true));
document.addEventListener("scroll",e=>{if(e.target!==menu)closeMenu(true)},true);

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

let typing;$("q").oninput=()=>{showPeople(false);clearTimeout(typing);typing=setTimeout(guard(()=>refresh(false)),200)};
$("order").onchange=guard(()=>load());$("more").onclick=guard(()=>load({append:true}));
$("nav-toggle").onclick=()=>{const open=$("nav").classList.toggle("open");$("nav-toggle").setAttribute("aria-expanded",String(open))};
/** Show how far the filing is: until `work` ends, or without it until the server says that nothing runs. */
async function followFiling(work){
  let ended=false;work?.then(()=>ended=true,()=>ended=true);
  const wait=()=>new Promise(r=>setTimeout(r,300));
  if(work)await wait();
  for(let seen=false;!ended;await wait()){
    const p=await api("/api/progress").catch(()=>null);
    if(ended)return;
    if(p?.running){seen=true;say(`Filing ${p.done} of ${p.total}`,BUSY)}
    else if(!work){if(seen){say("Filing has ended");await refresh()}return}
  }
}
/** Bring an open pane up to date, keeping text that was typed but not saved. */
async function refreshPane(){
  const open={people:openPeople,groups:openGroups,names:openNames}[pane];if(!open)return;
  const key=n=>n.id||n.ariaLabel,fields=()=>[...$("people").querySelectorAll("input,textarea,select")];
  const typed=pane==="people"?[]:fields().map(n=>[key(n),n.value]),unfolded=[...$("people").querySelectorAll("details[open]>summary")].map(n=>n.textContent);
  await open();
  for(const n of fields()){const was=typed.find(([k])=>k===key(n));if(was)n.value=was[1]}
  for(const n of $("people").querySelectorAll("details>summary"))if(unfolded.includes(n.textContent))n.parentElement.open=true;
}
/** Work on many items. The button rests a moment afterwards, so that a double click never starts a second round. */
const batch=(id,path,doing,done,payload=()=>({}))=>guard(async()=>{
  if(writing)throw stillBusy();
  if(held.has(id)||!canLeave())return;
  const body=payload(),focused=document.activeElement===$(id),rest=new Promise(r=>setTimeout(r,800));
  held.add(id);setButtons();
  try{
    say(doing+"…",BUSY);
    const work=api(path,body);
    if(id==="apply")followFiling(work);
    const r=await work,errors=r.errors||[];
    say(done(r,body)+(errors.length?`, ${errors.length} failed (${errors.map(([name,err])=>`${name}: ${err}`).join("; ")})`:""),errors.length>0);
    if(current&&!edited())await show(current.id);
  }finally{
    try{await refresh();await refreshPane()}finally{
      await rest;held.delete(id);setButtons();
      if(focused&&document.activeElement===document.body)$(id)?.focus();
    }
  }
});
$("confident").onclick=batch("confident","/api/approve-confident","Approving",r=>`${r.approved} approved`);
$("apply").onclick=batch("apply","/api/apply","Filing",(r,b)=>`${r.applied} ${b.move?"moved":"copied"} into the library`,()=>({move:$("apply-mode").value==="move"}));
$("undo").onclick=batch("undo","/api/undo","Undoing",r=>r.message,()=>({batch:last.undo_batch}));
guard(async()=>{
  const start=new URLSearchParams(location.search),queue=start.get("queue"),order=start.get("order");
  const panes={start:openStart,quarantined:openQuarantined,people:openPeople,groups:openGroups,names:openNames};
  $("q").value=start.get("q")||"";
  if([...$("order").options].some(o=>o.value===order))$("order").value=order;
  if(Object.hasOwn(panes,queue))return panes[queue]();
  if(queue==="all")status="";else if(STATUSES.some(([key])=>key&&key===queue))status=queue;
  if(!queue&&!$("q").value){  // with nothing to decide on, the work begins with a folder
    const {counts}=await api("/api/overview");
    if(!counts.analyzed&&!counts.approved)return openStart();
  }
  await refresh(false);
})();
guard(followReading)();
guard(followFiling)();  // the page may have been reloaded while filing went on
