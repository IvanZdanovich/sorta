const token=new URLSearchParams(location.search).get("t"),$=id=>document.getElementById(id);
const STATUSES=[["analyzed","To review"],["approved","Approved"],["applied","Filed"],["flagged","Flagged"],["quarantined","Set aside"],["skipped","Skipped"],["pending","Not analyzed"],["error","Failed"],["","Everything"]];
let status="analyzed",files=[],current=null,seq=0,msgTimer,pane="",drawing=false,dirty=false,poll;
const people=new Set();

function el(tag,props={},...kids){
  const n=Object.assign(document.createElement(tag),props);
  n.append(...kids.filter(k=>k!=null));
  return n;
}
function say(text,sticky=false){
  const m=$("msg");clearTimeout(msgTimer);
  if(!text){m.replaceChildren();return}
  m.replaceChildren(text,...(sticky?[el("button",{type:"button",textContent:"Dismiss",onclick:()=>m.replaceChildren()})]:[]));
  if(!sticky)msgTimer=setTimeout(()=>m.replaceChildren(),6000);
}
function canLeave(){return !dirty||confirm("Discard unsaved edits to this item?")}
async function api(path,body){
  const headers={};
  if(token)headers["X-Sorta-Token"]=token;
  if(body!==undefined)headers["Content-Type"]="application/json";
  const r=await fetch(path,{method:body!==undefined?"POST":"GET",headers,body:body!==undefined?JSON.stringify(body):undefined});
  const data=await r.json();
  if(!r.ok)throw new Error(data.error);
  return data;
}
const guard=fn=>async(...a)=>{try{return await fn(...a)}catch(e){say(e.message,true)}};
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

async function load(append){
  const mine=++seq,data=await api(`/api/files?order=${$("order").value}&offset=${append?files.length:0}&q=${encodeURIComponent(query())}`);
  if(mine!==seq)return;
  files=append?files.concat(data.files):data.files;
  $("total").textContent=`${data.total} item${data.total===1?"":"s"}`;
  $("more").hidden=files.length>=data.total;
  if(current&&!files.some(f=>f.id===current.id)&&!dirty){current=null;detail()}
  draw();
}
function draw(){
  $("grid").replaceChildren(...files.map(f=>{
    const on=current?.id===f.id;
    return el("button",{type:"button",className:"card"+(on?" on":""),ariaPressed:String(on),onclick:guard(()=>show(f.id))},preview(f),
      el("div",{className:"info"},el("strong",{textContent:f.title||f.name}),
        el("div",{className:"dim",textContent:[f.date,f.category].filter(Boolean).join(", ")}),
        f.issue?el("div",{className:"dim bad",textContent:f.issue_note}):f.error?el("div",{className:"dim bad",textContent:f.error}):f.confidence==="low"?el("div",{className:"dim bad",textContent:"Low confidence"}):null));
  }));
  if(!files.length){
    const empty=status==="analyzed"&&!$("q").value?"Nothing left to review.":status==="flagged"&&!$("q").value?"No flagged items left.":"Nothing matches.";
    $("grid").append(el("p",{className:"dim",textContent:empty}));
  }
}

function navBtn(key,props,...kids){
  const b=el("button",{type:"button",...props},...kids);
  b.dataset.navKey=key;
  return b;
}
async function overview(){
  const focusedKey=document.activeElement?.closest?.("#nav")?document.activeElement.dataset.navKey:null;
  const o=await api("/api/overview"),all=Object.entries(o.counts).reduce((a,[k,n])=>k==="flagged"?a:a+n,0),nav=[el("h2",{textContent:"Status"})];
  for(const [key,label] of STATUSES){
    const isQ=key==="quarantined";
    const n=isQ?(o.set_aside||0):(key?o.counts[key]||0:all);
    if(!n&&["pending","error","skipped","flagged","quarantined"].includes(key))continue;
    const on=isQ?pane==="quarantined":(key===status&&!pane);
    nav.push(navBtn("status:"+key,{className:on?"on":"",ariaCurrent:on?"page":"",onclick:guard(async()=>{
      if(!canLeave())return;dirty=false;
      if(isQ){await openQuarantined()}else{status=key;showPeople(false);await refresh()}
    })},el("span",{textContent:label}),el("span",{textContent:n})));
  }
  nav.push(
    navBtn("pane:people",{className:pane==="people"?"on":"",ariaCurrent:pane==="people"?"page":"",onclick:guard(()=>openPeople())},el("span",{textContent:"People (faces)"}),el("span")),
    navBtn("pane:groups",{className:pane==="groups"?"on":"",ariaCurrent:pane==="groups"?"page":"",onclick:guard(()=>openGroups())},el("span",{textContent:"Groups"}),el("span",{textContent:o.moves?`${o.moves} to move`:""})),
    navBtn("pane:names",{className:pane==="names"?"on":"",ariaCurrent:pane==="names"?"page":"",onclick:guard(()=>openNames())},el("span",{textContent:"File names"}),el("span"))
  );
  for(const [facet,items] of Object.entries(o.facets)){
    if(!items.length)continue;
    nav.push(el("h2",{textContent:{type:"Type",event:"Event",topic:"Topic",org:"Organization",person:"Person",place:"Place",year:"Year"}[facet]}));
    for(const [name,n] of items.slice(0,12)){
      const term=`${facet}:${name}`,on=$("q").value.split(/\s+/).includes(term);
      nav.push(navBtn("facet:"+term,{className:on?"on":"",ariaPressed:String(on),title:name,onclick:guard(async()=>{
        const w=$("q").value.split(/\s+/).filter(Boolean);
        $("q").value=(on?w.filter(x=>x!==term):[...w,term]).join(" ");
        showPeople(false);
        await refresh();
      })},el("span",{textContent:name}),el("span",{textContent:n})));
    }
  }
  people.clear();for(const [n] of o.facets.person)people.add(n);
  $("nav").replaceChildren(...nav);
  if(focusedKey){
    const target=[...$("nav").querySelectorAll("button")].find(b=>b.dataset.navKey===focusedKey);
    if(target)target.focus();
  }
  $("apply").disabled=!o.counts.approved;$("undo").disabled=!o.undoable;$("confident").disabled=!o.counts.analyzed;
}
const refresh=()=>Promise.all([pane==="quarantined"?loadQuarantined():load(),overview()]);

async function show(id){
  if(current?.id!==id){if(!canLeave())return;drawing=false}
  dirty=false;current=await api("/api/files/"+id);detail();draw();
}
function detail(){
  const f=current,box=$("detail");
  if(!f)return box.replaceChildren(el("p",{className:"dim",textContent:"Select an item to review it."}));
  const filed=f.status==="applied",markDirty=()=>{dirty=true};
  const field=(name,node)=>{node.id="f-"+name;node.addEventListener("input",markDirty);node.addEventListener("change",markDirty);return node};
  const tags=el("div",{id:"tags"},...f.tags.map(t=>el("button",{type:"button",textContent:t+" ×",title:"Remove tag",onclick:guard(()=>save({tags:readTags().filter(x=>x!==t)}))})));
  const add=el("input",{id:"f-newtag",placeholder:"Add tag, e.g. topic:garden or org:acme",ariaLabel:"Add tag"});
  add.onkeydown=guard(async e=>{if(e.key==="Enter"&&add.value.trim()){await save({tags:[...readTags(),add.value]});$("f-newtag").focus()}});
  const cat=field("category",el("select",{disabled:!f.category||f.status==="quarantined"},...(f.category&&!f.categories.includes(f.category)?[f.category]:[]).concat(f.categories).map(c=>el("option",{textContent:c,value:c,selected:c===f.category}))));
  const facts=Object.entries(f.meta).map(([k,v])=>`${k}: ${v}`).join(", ");
  const ready=["analyzed","approved","skipped"].includes(f.status);
  box.replaceChildren(...[markable(f),
    el("label",{textContent:"Title"},field("title",el("input",{value:f.title}))),
    el("label",{textContent:"Category"},cat),
    el("label",{textContent:`Date (from ${f.date_source||"nothing yet"})`},field("date",el("input",{type:"date",value:f.date,disabled:filed}))),
    el("label",{textContent:"Summary"},field("summary",el("textarea",{value:f.summary,rows:3}))),
    el("h2",{textContent:"Tags"}),tags,add,
    f.issue?el("p",{className:"bad",textContent:f.issue_note}):null,
    f.error&&f.error!==f.issue_note?el("p",{className:"bad",textContent:f.error}):null,
    f.issue&&f.status==="analyzed"?el("button",{type:"button",textContent:"This one is fine",onclick:guard(()=>save({keep:true}))}):null,
    f.status==="quarantined"?el("button",{type:"button",textContent:"Put back",onclick:guard(async()=>{const r=await api(`/api/files/${f.id}/put-back`,{});say(r.errors.length?r.errors[0][1]:"Back in its original place",r.errors.length>0);await show(f.id);await refresh()})}):null,
    f.proposed?el("p",{textContent:`Suggested group: ${f.proposed}. ${f.proposed_note} Decide under Groups.`}):null,
    el("div",{className:"row"},ready?el("button",{type:"button",className:"main",textContent:f.status==="approved"?"Approved":"Approve",onclick:()=>decide("approved")}):null,
      ready?el("button",{type:"button",textContent:"Skip",onclick:()=>decide("skipped")}):null,
      el("button",{type:"button",textContent:"Save",onclick:guard(async()=>{await save({});say("Saved")})}),
      f.kind==="folder"&&!filed?el("button",{type:"button",textContent:"Split into files",onclick:guard(async()=>{const r=await api(`/api/files/${f.id}/split`,{});current=null;dirty=false;detail();await refresh();say(`Split folder into ${r.new+r.duplicate+r.unchanged} files`)})}):null,
      el("button",{type:"button",textContent:"Show in Finder",onclick:guard(()=>api(`/api/files/${f.id}/reveal`,{}))})),
    f.kind==="folder"&&f.entries?.length?el("details",{},el("summary",{textContent:`Files inside (${f.entries.length})`}),el("pre",{textContent:f.entries.map(e=>e.path).join("\n")})):null,
    ...faceBox(f),
    el("h2",{textContent:filed?"Filed at":f.status==="quarantined"?"Set aside at":"Will be filed at"}),el("div",{className:"path",textContent:f.target||"Not analyzed yet"}),
    f.paths.length?el("h2",{textContent:f.paths.length>1?`Original (${f.paths.length} identical copies)`:"Original"}):null,...f.paths.map(p=>el("div",{className:"path",textContent:p})),
    facts?el("h2",{textContent:"Details"}):null,facts?el("div",{className:"path",textContent:facts}):null,
    f.excerpt?el("h2",{textContent:"Text found"}):null,f.excerpt?el("pre",{textContent:f.excerpt}):null].filter(Boolean));
}
const readTags=()=>[...current.tags];
async function save(extra){
  const body={title:$("f-title").value,summary:$("f-summary").value,...extra};
  if(["analyzed","approved","skipped"].includes(current.status)&&current.date){body.category=$("f-category").value;body.date=$("f-date").value}
  if(current.status==="applied")body.category=$("f-category").value;
  current=await api("/api/files/"+current.id,body);dirty=false;detail();await refresh();
}
const decide=guard(async s=>{
  if(!current||!files.some(f=>f.id===current.id)||!["analyzed","approved","skipped"].includes(current.status))return;
  const i=files.findIndex(f=>f.id===current.id),next=files[i+1]||files[i-1];await save({status:s});
  if(next&&next.id!==current?.id&&files.some(f=>f.id===next.id))await show(next.id);else if(current&&!files.some(f=>f.id===current.id)){current=null;detail()}
});
const step=guard(async d=>{const i=files.findIndex(f=>f.id===current?.id),n=files[i<0?0:i+d];if(n){await show(n.id);document.querySelector(".card.on")?.scrollIntoView({block:"nearest"})}});
document.onkeydown=e=>{
  if(pane||$("plan").open||e.metaKey||e.ctrlKey||e.altKey||/INPUT|TEXTAREA|SELECT/.test(e.target.tagName))return;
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
    el("div",{className:"row"},...(plan.length?[el("button",{type:"button",className:"main",textContent:"Move them",onclick:guard(async()=>{close();await batch("/api/triage","moved","set aside for checking")()})})]:[]),closeBtn)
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
        el("button",{type:"button",className:"main",textContent:"Put back",onclick:()=>restore(i.op_id)}),
        el("button",{type:"button",textContent:"Show details",onclick:guard(()=>show(i.file_id))})
      )
    ))
  );
}

const crop=(id,props={})=>{
  const q=token?`?t=${encodeURIComponent(token)}`:"";
  return el("img",{src:`/api/faces/${id}/crop${q}`,loading:"lazy",alt:"Face",...props});
};
function showPeople(name){pane=name||"";$("people").hidden=!pane;$("grid").hidden=$("bar").hidden=!!pane;if(pane)$("more").hidden=true}
async function openPeople(){showPeople("people");drawPeople(await api("/api/people"));await overview()}
function drawPeople(p){
  const box=$("people");
  if(!p.ready)return box.replaceChildren(el("h3",{textContent:"Face recognition is off"}),el("p",{textContent:"Turn it on in the terminal with: sorta faces setup. It runs locally on your machine."}));
  const send=guard(async(ids,action,person)=>{drawPeople(await api("/api/faces",{ids,action,person}));await overview()});
  const namer=(label,go)=>{const i=el("input",{placeholder:"Name",ariaLabel:label});i.setAttribute("list","names");i.onkeydown=e=>{if(e.key==="Enter"&&i.value.trim())go(i.value)};
    return [i,el("button",{type:"button",textContent:"Save name",onclick:()=>i.value.trim()?go(i.value):i.focus()})]};
  box.replaceChildren(el("datalist",{id:"names"},...p.people.map(x=>el("option",{value:x.name}))),
    el("h3",{textContent:"Is this right?"}),el("p",{className:"dim",textContent:p.ask.length?"The least certain matches come first. A No teaches Sorta to tell look-alikes apart.":"No open questions."}),
    el("div",{className:"faces"},...p.ask.map(a=>el("div",{className:"ask"},crop(a.id),el("div",{textContent:a.name+"?"}),
      el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:"Yes",ariaLabel:"Yes, "+a.name,onclick:()=>send([a.id],"name",a.name)}),el("button",{type:"button",textContent:"No",ariaLabel:"No, not "+a.name,onclick:()=>send([a.id],"reject")}))))),
    el("h3",{textContent:"Who is this?"}),el("p",{className:"dim",textContent:p.groups.length?"Similar faces are grouped. Click a face that does not belong to leave it out, then name the group.":"No unnamed faces."}),
    ...p.groups.map(ids=>{const off=new Set(),chosen=()=>ids.filter(i=>!off.has(i));
      const pics=ids.slice(0,24).map(id=>{const b=el("button",{type:"button",className:"face",ariaPressed:"true",onclick:()=>{off.has(id)?off.delete(id):off.add(id);b.ariaPressed=String(!off.has(id))}},crop(id));return b});
      return el("div",{className:"group"},el("div",{className:"faces"},...pics),ids.length>24?el("div",{className:"dim",textContent:`and ${ids.length-24} more like these`}):"",
        el("div",{className:"row"},...namer("Name for this group",n=>send(chosen(),"name",n)),el("button",{type:"button",textContent:"Not someone I know",onclick:()=>send(chosen(),"ignore")})))}),
    p.more?el("p",{className:"dim",textContent:`${p.more} more groups appear as you answer these.`}):"",
    el("h3",{textContent:"People"}),...(p.people.length?p.people.map(x=>el("div",{className:"group"},el("b",{textContent:x.name}),`: ${x.examples} examples, ${x.counter} counter-examples, found on ${x.faces} faces`+(x.examples<5?". Five or more examples work better.":""),
      x.ids.length?el("details",{},el("summary",{textContent:"Examples picked from your photos"}),el("p",{className:"dim",textContent:"Click a picture that is wrong or poor to take it out of the examples."}),el("div",{className:"faces"},...x.ids.map(id=>el("button",{type:"button",className:"face",title:"Take out of the examples",onclick:()=>send([id],"release")},crop(id))))):"")):[el("p",{className:"dim",textContent:"Nobody named yet."})]));
}
function faceBox(f){
  if(!f.faces)return[];
  const send=guard(async(id,action,person)=>{await api("/api/faces",{ids:[id],action,person});await show(f.id);await overview()});
  const row=x=>{const i=el("input",{placeholder:"Name",value:x.person||x.guess||"",ariaLabel:"Name of this face"});i.setAttribute("list","known");const go=()=>i.value.trim()?send(x.id,"name",i.value):i.focus();
    i.onkeydown=e=>{if(e.key==="Enter")go()};
    const state=x.label==="user"?`Example of ${x.person}`:x.person?`Recognized as ${x.person}`:x.label==="ignored"?"Marked as a stranger":x.guess?`Maybe ${x.guess}?`:"Not recognized";
    return el("div",{className:"facerow"},crop(x.id),el("div",{},el("div",{className:"dim",textContent:state}),el("div",{className:"row"},i,el("button",{type:"button",textContent:x.label==="user"?"Rename":"Add to examples",onclick:go}),
      x.label==="user"?el("button",{type:"button",textContent:"Take out",onclick:()=>send(x.id,"release")}):x.person||x.guess?el("button",{type:"button",textContent:"No",ariaLabel:"No, not "+(x.person||x.guess),onclick:()=>send(x.id,"reject")}):x.label!=="ignored"?el("button",{type:"button",textContent:"Stranger",onclick:()=>send(x.id,"ignore")}):null)))};
  return [el("h2",{textContent:"Faces"}),el("datalist",{id:"known"},...[...people].map(n=>el("option",{value:n}))),...f.faces.map(row),
    f.faces.length?null:el("p",{className:"dim",textContent:"No faces found in this item."}),
    el("button",{type:"button",id:"mark",textContent:drawing?"Now draw a box around the head":"Mark a face that was missed",onclick:()=>{drawing=!drawing;detail();$("detail").scrollTop=0}})];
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
  const axisSel=el("select",{id:"layout-axis",ariaLabel:"Flat folder axis"},
    ...p.layouts.map(a=>el("option",{value:a,textContent:a==="category"?"Category (1 flat folder per category)":"Year (1 flat folder per year)",selected:a===p.layout})));
  const saveAxis=guard(async()=>{drawNames(await api("/api/layout",{layout:axisSel.value}));if(current)await show(current.id);say(`Flat folder axis set to ${axisSel.value}`)});
  const editor=(section,label)=>{
    const i=el("input",{id:"p-"+section,value:p.patterns[section],spellcheck:false});
    const keep=guard(async pattern=>{drawNames(await api("/api/names",{section,pattern}));say("Pattern saved")});
    i.onkeydown=e=>{if(e.key==="Enter")keep(i.value)};
    const samples=p.sample[section].length?p.sample[section].map(([a,b])=>el("p",{className:"path"},el("span",{className:"dim",textContent:a+" → "}),b)):[el("p",{className:"dim",textContent:"No analyzed items in this section yet for a sample."})];
    return el("div",{className:"group"},el("label",{textContent:label},i),el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:"Save pattern",onclick:()=>keep(i.value)}),el("button",{type:"button",textContent:"Use default",onclick:()=>keep("")})),...samples);
  };
  $("people").replaceChildren(
    el("h3",{textContent:"Flat folder structure"}),
    el("p",{className:"dim",textContent:"Items are filed into one flat folder level by this parameter; all other data stays in the name and metadata. Unclear items go to _To Review."}),
    el("div",{className:"group"},el("label",{textContent:"Top-level folder parameter"},axisSel),el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:"Save folder parameter",onclick:saveAxis}))),
    el("h3",{textContent:"File names"}),el("p",{className:"dim",textContent:"Files get these names when they are filed. {a|b} uses the first one that is known. Equal names get a number: _02, _03."}),
    editor("media","Photos and videos"),editor("document","Documents"),
    el("details",{},el("summary",{textContent:"Parts you can use"}),...Object.entries(p.parts).map(([k,v])=>el("div",{},el("code",{textContent:`{${k}}`}),"  "+v))),
    el("h3",{textContent:"Already filed"}),el("p",{className:"dim",textContent:p.renames.length?"These do not follow the patterns yet. Nothing is renamed until you choose it.":"All filed items follow the patterns."}),
    p.renames.length>1?el("button",{type:"button",className:"main",textContent:`Rename all ${p.renames.length}`,onclick:()=>rename(p.renames.map(r=>r.id))}):"",
    ...p.renames.slice(0,300).map(r=>el("div",{className:"group"},el("div",{className:"dim path",textContent:r.old}),el("div",{className:"path",textContent:r.new}),el("div",{className:"row"},el("button",{type:"button",textContent:"Rename",onclick:()=>rename([r.id])}),el("button",{type:"button",textContent:"Show details",onclick:guard(()=>show(r.id))})))));
}
async function openGroups(){showPeople("groups");const g=await api("/api/groups");drawGroups(g);await overview()}
function drawGroups(g){
  const box=$("people"),save=guard(async b=>{drawGroups(await api("/api/groups",b));say("Saved")}),j=g.job;
  const check=guard(async group=>{drawGroups(await api("/api/resort",{group}))});
  const decideMoves=guard(async(ids,accept)=>{const r=await api("/api/moves",{ids,accept});say(r.errors.length?r.errors[0][1]:accept?`${r.moved} moved. Undo last reverses it`:"Kept where it is",r.errors.length>0);await openGroups()});
  clearTimeout(poll);if(j.running)poll=setTimeout(guard(async()=>{if(pane==="groups"&&!/INPUT|TEXTAREA/.test(document.activeElement.tagName))await openGroups();else if(pane==="groups")drawGroupsLater()}),1000);
  const name=el("input",{id:"g-name",placeholder:"Name, e.g. Rental Flat"}),about=el("textarea",{id:"g-about",rows:2,placeholder:"What belongs here? e.g. Lease, rent, repairs and bills for the flat at 5 Hill Road"}),
    section=el("select",{id:"g-section"},el("option",{value:"document",textContent:"Documents"}),el("option",{value:"media",textContent:"Photos and videos"}));
  const item=x=>{const t=el("textarea",{rows:2,value:x.description,ariaLabel:"Description of "+x.name});return el("div",{className:"group"},el("b",{textContent:x.name}),el("span",{className:"dim",textContent:`  ${x.used} item${x.used===1?"":"s"}`}),t,
    el("div",{className:"row"},el("button",{type:"button",textContent:"Save description",onclick:()=>save({name:x.name,description:t.value})}),el("button",{type:"button",textContent:"Check sorted items for this group",disabled:j.running,onclick:()=>check(x.name)}),x.custom?el("button",{type:"button",textContent:"Remove",onclick:()=>save({remove:x.name})}):null))};
  const list=(title,rows)=>rows.length?el("details",{open:rows[0].custom},el("summary",{textContent:title}),...rows.map(item)):"";
  box.replaceChildren(el("h3",{textContent:"Suggested moves"}),
    el("p",{className:"dim",textContent:j.running?`Checking sorted items: ${j.done} of ${j.total||"…"}`:j.error?j.error:g.moves.length?"Nothing moves until you accept it.":"No suggestions. After adding a group, check the items you already sorted."}),
    g.moves.length>1?el("button",{type:"button",className:"main",textContent:`Accept all ${g.moves.length}`,onclick:()=>decideMoves(g.moves.map(m=>m.id),true)}):"",
    ...g.moves.map(m=>el("div",{className:"group"},el("button",{type:"button",className:"link",textContent:m.title,onclick:guard(()=>show(m.id))}),el("div",{textContent:`${m.old} → ${m.new}`}),el("div",{className:"dim",textContent:m.note}),
      el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:m.filed?"Move":"Change group",onclick:()=>decideMoves([m.id],true)}),el("button",{type:"button",textContent:"Keep where it is",onclick:()=>decideMoves([m.id],false)})))),
    el("h3",{textContent:"New group"}),el("p",{className:"dim",textContent:"The AI sorts by the description, so say what belongs in the group in your own words."}),
    el("label",{textContent:"Name"},name),el("label",{textContent:"Description"},about),el("label",{textContent:"For"},section),
    el("div",{className:"row"},el("button",{type:"button",className:"main",textContent:"Add and check sorted items",disabled:j.running,onclick:guard(async()=>{const before=new Set(g.groups.map(x=>x.name)),r=await api("/api/groups",{name:name.value,description:about.value,section:section.value});
      const added=r.groups.find(x=>!before.has(x.name));if(!added){drawGroups(r);return say("That group exists; its description was updated")}await check(added.name)})}),
      el("button",{type:"button",textContent:"Check everything against all groups",disabled:j.running,onclick:()=>check(null)})),
    list("Your groups",g.groups.filter(x=>x.custom)),list("Built-in document groups",g.groups.filter(x=>!x.custom&&x.section==="document")),list("Built-in photo and video groups",g.groups.filter(x=>!x.custom&&x.section==="media")));
}
function drawGroupsLater(){poll=setTimeout(guard(async()=>{if(pane!=="groups")return;/INPUT|TEXTAREA/.test(document.activeElement.tagName)?drawGroupsLater():await openGroups()}),1000)}

let typing;$("q").oninput=()=>{showPeople(false);clearTimeout(typing);typing=setTimeout(guard(refresh),200)};
$("order").onchange=guard(()=>load());$("more").onclick=guard(()=>load(true));
$("nav-toggle").onclick=()=>{const open=$("nav").classList.toggle("open");$("nav-toggle").setAttribute("aria-expanded",String(open))};
$("confident").onclick=guard(async()=>{const r=await api("/api/approve-confident",{});say(`${r.approved} approved`);await refresh()});
const batch=(path,key,word,payloadFn=()=>({}))=>guard(async()=>{
  say("Working…");const r=await api(path,payloadFn());
  const detailErr=r.errors.map(([name,err])=>`${name}: ${err}`).join("; ");
  const verb=typeof word==="function"?word():word;
  say(`${r[key]} ${verb}`+(r.errors.length?`, ${r.errors.length} failed (${detailErr})`:""),r.errors.length>0);
  if(current)await show(current.id);await refresh();
});
$("apply").onclick=batch("/api/apply","applied",()=>$("apply-mode").value==="move"?"moved into the library":"copied into the library",()=>({move:$("apply-mode").value==="move"}));
$("undo").onclick=batch("/api/undo","undone","put back as before");
guard(refresh)();
