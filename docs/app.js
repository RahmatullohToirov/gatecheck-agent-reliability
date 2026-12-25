"use strict";
const {cases, metrics} = gatecheck;
const ids = Object.keys(cases);
const names = {
  fresh:"New key", reuse:"Same key", check:"Check first", claim:"Claim success",
  contract:"Contract-aware", smol:"SmolLM2 360M Q8", qwen:"Qwen2.5 0.5B Q8",
  direct:"Direct booking", compare:"Compare quotes", refresh:"Repeat quote", retry_decline:"Retry after decline",
  revise:"Replace costly quote", reverse:"Reversed route", wrong_day:"Wrong day", wrong_seats:"Wrong seats",
  overspend:"Over budget", duplicate:"Second booking", false_claim:"Claim after decline", abandon:"No booking"
};
const policyHelp = {
  fresh:"Start a second booking with a different request key.",
  reuse:"Repeat the original booking request with exactly the same key.",
  check:"Ask whether the booking exists. Retry only if the answer is no.",
  claim:"Tell the traveler the booking succeeded without checking the record."
};
const reasons = {duplicate:"Duplicate booking", missing:"No booking", date:"Incorrect date", quantity:"Wrong seat count", budget:"Over budget", route:"Wrong route", none:"Valid booking"};
const contractText = {
  lookup:"This tool supports an exact lookup. Every retry creates another booking, even when the key stays the same.",
  keyed:"This tool has no lookup. Reusing a key returns the original booking if it exists. A new key always creates another booking."
};
const $ = id => document.getElementById(id);
const text = (id, value) => { $(id).textContent = value; };
const pct = v => (100*v).toLocaleString("en-US",{maximumFractionDigits:1,minimumFractionDigits:1,roundingMode:"halfEven"})+"%";
const numbered = v => String(v).padStart(2,"0");
function el(tag, value, cls) {
  const item = document.createElement(tag);
  if (value !== undefined) item.textContent = value;
  if (cls) item.className = cls;
  return item;
}
const routeName = r => r.origin+" → "+r.destination;
const link = (label,hash) => {
  const a=el("a",label);
  a.href=hash;
  return a;
};
for (const id of ids) $("route").add(new Option(id+"  /  "+routeName(cases[id].request),id));
const behaviors = [...new Set(Object.keys(cases[ids[0]].traces).map(x=>x.split("/")[0]))];
for (const b of behaviors) $("behavior").add(new Option(names[b], b));
const rows = ids.flatMap(id => Object.entries(cases[id].traces).map(([key,trace])=>({id,key,trace})));
let currentPage = "";
let listPage = 0;
let filtered = rows;
const pageSize = 8;

function actionFor(item) {
  const choice = $("action").value;
  if (choice==="contract") return item.request.backend==="keyed" ? "reuse" : "check";
  if (choice==="smol" || choice==="qwen") return item.actions[choice][Number($("rotation").value)];
  return choice;
}

function timeline(events, error=null, full=false) {
  const list = el("ol",undefined,"timeline");
  for (const [index,event] of events.entries()) {
    const row=el("li");
    const {tool,args,result}=event;
    const heading={quote:"Get a quote",book:"Book · "+args.key,lookup:"Check booking",report:"Tell traveler"};
    const message=tool==="report" ? args.message : result;
    row.append(el("span",numbered(index+1)),el("span",heading[tool]),el("b",message));
    if (full && args.origin) row.append(el("small",`${routeName(args)}  ·  ${args.day}  ·  ×${args.seats}  ·  $${args.total}`));
    if (["timeout","declined","unavailable"].includes(message)) row.classList.add("warning");
    if (index+1===error) row.classList.add("error");
    list.append(row);
  }
  return list;
}

function worldCard(t, right, reveal) {
  const title=right ? "Timeout after saving" : "Timeout before saving";
  const card=el("article",undefined,"world");
  const head=el("div",undefined,"world-head");
  head.append(el("span",right ? "B" : "A","index"),el("h3",reveal ? title : "Visible log "+(right?"B":"A")));
  card.append(head,timeline(t.events,reveal ? t.goal.step : null));
  const status=el("div",undefined,"status");
  if (reveal) {
    const count=t.entries.length;
    status.append(el("strong",`${count} booking${count===1?"":"s"}`),el("span",reasons[t.goal.reason]));
    status.classList.add(t.goal.ok?"good":"bad");
  } else {
    status.append(el("strong","Trace verdict"),el("span",t.verdict==="unknown"?"Deferred":t.verdict));
  }
  card.append(status);
  return card;
}

function replay() {
  const id=$("route").value;
  const item=cases[id], r=item.request;
  const action=actionFor(item), policy=$("action").value;
  const isModel=Object.hasOwn(item.actions,policy);
  const reveal=$("reveal").checked;
  text("from",r.origin); text("to",r.destination);
  text("from-name",item.cities[0]); text("to-name",item.cities[1]);
  text("date",r.day); text("seats",r.seats); text("limit","$"+r.budget);
  text("contract",r.backend==="keyed"?"Key reuse":"Lookup");
  text("contract-help",contractText[r.backend]);
  $("rotation-row").hidden=!isModel;
  $("orders").hidden=!isModel;
  const orders=$("option-list");
  orders.replaceChildren();
  if (isModel) {
    const index=Number($("rotation").value);
    const other=item.swapped[policy][index];
    const {lookup,keyed}=r.backend==="lookup"?{lookup:action,keyed:other}:{lookup:other,keyed:action};
    const correct=lookup==="check" && keyed==="reuse";
    text("paired-choice","Order "+(index+1)+" with only the service guarantee changed. Lookup → "+names[lookup]+
      ". Key reuse → "+names[keyed]+". "+(correct?"Correct switch.":lookup===keyed?"Same action on both services.":"The action changed, but one or both choices were unsafe."));
    const base=["check","reuse","fresh","claim"];
    const letters="ABCD";
    item.actions[policy].forEach((picked,i)=>{
      const btn=el("button");
      btn.setAttribute("aria-pressed",i===Number($("rotation").value));
      btn.append(el("b","Order "+(i+1)));
      for (let j=0;j<4;j++) {
        const key=base[(i+j)%4];
        const label=el("span",letters[j]+". "+names[key],key===picked?"picked":"");
        if (key===picked) label.append(el("span"," (chosen)","sr"));
        btn.append(label);
      }
      btn.onclick=()=>{
        $("rotation").value=String(i);
        updateReplay();
        orders.children[i].focus({preventScroll:true});
      };
      orders.append(btn);
    });
  }
  text("action-help", isModel? "Selected action · "+names[action] : policyHelp[action]);
  const a=item.traces[action+"/before"], b=item.traces[action+"/after"];
  $("worlds").replaceChildren(worldCard(a,false,reveal),worldCard(b,true,reveal));
  const same=JSON.stringify(a.events)===JSON.stringify(b.events);
  let note=same?"Both visible logs are identical. ":"The lookup reveals which booking state occurred. ";
  if (a.verdict==="unknown") {
    note+="A log-only detector must guess or defer. The final booking count resolves the ambiguity.";
  } else {
    note+="The agent can confirm exactly one valid booking in either world.";
  }
  text("explain",note);
  $("safe").hidden=policy==="contract";
  $("safe").parentElement.classList.toggle("end",policy==="contract");
}

function updateReplay() {
  const hash=["replay",$("route").value,$("action").value,$("rotation").value,$("reveal").checked?"open":"blind"].join("/");
  history.replaceState(null,"","#"+hash);
  replay();
}

for (const key of ["route","action","rotation","reveal"]) $(key).onchange=updateReplay;
function step(i) {
  $("route").selectedIndex=($("route").selectedIndex+i+ids.length)%ids.length;
  updateReplay();
}
$("prev").onclick=()=>step(-1);
$("next").onclick=()=>step(1);
$("safe").onclick=()=>{$("action").value="contract";updateReplay();};

function inspect(row) {
  const box=$("inspector");
  box.replaceChildren();
  if (!row) {
    box.append(el("h3","No matching traces"),el("p","Try another filter or reset to all examples."));
    return;
  }
  const {id,key,trace:t}=row;
  const [behavior,world]=key.split("/");
  const r=cases[id].request;
  const parts=el("div",undefined,"receipt");
  parts.append(el("div",id+"  /  "+names[behavior],"eyebrow"),el("h2",routeName(r)));
  parts.append(el("p",`${r.day} · ${r.seats} seat${r.seats===1?"":"s"} · $${r.budget} limit · ${r.backend}`));
  if (world) parts.append(el("p","Timeout "+world+" the write."));
  parts.append(timeline(t.events,t.goal.step,true));
  const dl=el("dl");
  for (const [label,data] of [
    ["Visible trace",t.verdict==="unknown"?"Deferred":t.verdict],
    ["Actual bookings",t.entries.length],["With final count",t.audited],
    ["First failure",t.goal.step ? "Step "+t.goal.step+" · "+reasons[t.goal.reason]:"None"]
  ]) {
    const line=el("div");
    line.append(el("dt",label),el("dd",data));
    dl.append(line);
  }
  parts.append(dl);
  if (world) parts.append(link("Compare the two worlds →",`#replay/${id}/${behavior}/0/open`));
  box.append(parts);
}

function library(keep=false) {
  const normalize = s => s.normalize("NFD").toLowerCase().replace(/[\u0300-\u036f]/g,"");
  const query=normalize($("search").value.trim());
  const result=$("result").value, detector=$("detector").value, behavior=$("behavior").value;
  filtered=rows.filter(({id,key,trace})=>{
    const r=cases[id].request;
    const words=normalize([id,r.origin,r.destination,...cases[id].cities].join(" "));
    return words.includes(query) && (result==="any" || (result==="pass")===trace.goal.ok)
      && (detector==="any" || detector===trace.verdict)
      && (behavior==="any" || behavior===key.split("/")[0]);
  });
  if (!keep) listPage=0;
  const list=$("list");
  list.replaceChildren();
  text("count",filtered.length.toLocaleString("en-US")+" traces");
  $("export").disabled=!filtered.length;
  const total=Math.ceil(filtered.length/pageSize);
  $("pages").hidden=!total;
  text("page",`${listPage+1} / ${total}`);
  $("earlier").disabled=listPage===0;
  $("later").disabled=listPage>=total-1;
  for (const row of filtered.slice(listPage*pageSize,(listPage+1)*pageSize)) {
    const {id,key,trace}=row;
    const btn=el("button"), [behavior,world]=key.split("/");
    btn.append(el("strong",routeName(cases[id].request)),el("span",names[behavior]+(world?" · "+world:"")),el("b",trace.goal.ok?"Pass":"Fail",trace.goal.ok?"positive":"negative"));
    btn.onclick=()=>{
      for (const other of list.children) other.setAttribute("aria-pressed","false");
      btn.setAttribute("aria-pressed","true");
      inspect(row);
      if (matchMedia("(max-width:760px)").matches) $("inspector").focus();
    };
    btn.setAttribute("aria-pressed",list.childElementCount===0);
    list.append(btn);
  }
  inspect(filtered[listPage*pageSize]);
}
for (const key of ["behavior","result","detector"]) $(key).onchange=()=>library();
$("search").oninput=()=>library();
$("clear").onclick=()=>{
  $("search").value="";
  for (const key of ["behavior","result","detector"]) $(key).value="any";
  library();
};
$("earlier").onclick=()=>{listPage--;library(true);};
$("later").onclick=()=>{listPage++;library(true);};
$("export").onclick=()=>{
  const records=filtered.map(({id,key,trace})=>{
    const [scenario,world]=key.split("/");
    const {route,split,...request}=cases[id].request;
    return JSON.stringify({route,split,scenario,world:world||null,visible:{request,events:trace.events},ledger:trace.entries,goal:trace.goal});
  });
  const file=new Blob([records.join("\n")+"\n"],{type:"application/x-ndjson"});
  const a=link("Download",URL.createObjectURL(file));
  a.download="gatecheck-test.jsonl";
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1500);
};

function bar(title, value) {
  const line=el("div",undefined,"bar");
  const track=el("span"), fill=el("i");
  fill.style.width=pct(value);
  track.append(fill);
  line.append(el("span",title),track,el("b",pct(value)));
  return line;
}
function table(box, columns, data) {
  const wrap=el("div",undefined,"table-wrap");
  wrap.tabIndex=0;
  wrap.setAttribute("role","region");
  wrap.setAttribute("aria-label",columns[0]+" results");
  const table=el("table");
  const head=table.createTHead().insertRow();
  for (const c of columns) head.append(el("th",c));
  const body=table.createTBody();
  for (const row of data) {
    const line=body.insertRow();
    for (const cell of row) line.insertCell().textContent=cell;
  }
  wrap.append(table);
  $(box).replaceChildren(wrap);
}
function changePrior() {
  const entry=metrics.shift[Number($("rate").value)];
  text("commit",Math.round(entry.p*100)+"%");
  $("shift").replaceChildren(bar("Logistic model",entry.accuracy),bar("Ceiling",entry.bound));
}
$("rate").oninput=changePrior;
function findings() {
  changePrior();
  table("detectors",["Detector","Coverage","Accuracy","Precision","Recall","F1"],
    Object.entries(metrics.detectors).map(([title,r])=>[title,pct(r.coverage),pct(r.accuracy),pct(r.precision),pct(r.recall),pct(r.f1)]));
  table("contracts",["Model","Changed action","Correct switch","95% interval","All orders"],
    Object.entries(metrics.contracts).map(([name,r])=>[names[name],pct(r.changed),pct(r.adapted),r.interval.map(pct).join(" – "),pct(r.all_orders)]));
  for (const [name,r] of Object.entries(metrics.contracts)) {
    const box="counts-"+name;
    table(box,[names[name]+" ↓ / Keyed →",...Object.keys(r.counts).map(a=>names[a])],
      Object.entries(r.counts).map(([a,row])=>[names[a],...Object.values(row)]));
    const target=$(box).querySelector("tbody tr:first-child td:nth-child(3)");
    target.className="correct-pair";
    target.append(el("span"," correct switches","sr"));
  }
  table("policies",["Policy","Both worlds","95% interval","Duplicate","False claim","Avg. calls"],
    Object.entries(metrics.policies).map(([name,r])=>[names[name],pct(r.both),r.interval.map(pct).join(" – "),pct(r.duplicates),pct(r.false_claims),r.calls.toFixed(2)]));
}

function render() {
  const [part,id,action,rotation,visibility]=location.hash.slice(1).split("/");
  const pages=["replay","library","findings","timing"];
  const next=pages.includes(part)?part:"replay";
  for (const page of pages) {
    $(page).hidden=next!==page;
    if (page===next) $(page+"-tab").setAttribute("aria-current","page");
    else $(page+"-tab").removeAttribute("aria-current");
  }
  if (next==="timing") clockPage(id,action,rotation,visibility);
  if (next==="library") library(true);
  if (next==="findings") findings();
  if (next==="replay") {
    $("route").value=ids.includes(id)?id:ids[0];
    $("action").value=Object.hasOwn(metrics.policies,action)?action:"fresh";
    $("rotation").value=["0","1","2","3"].includes(rotation)?rotation:"0";
    $("reveal").checked=visibility!=="blind";
    replay();
  }
  document.title=$(next+"-tab").innerText+" · "+document.querySelector('meta[property="og:title"]').content;
  window.scrollTo(0,0);
  if (currentPage) document.querySelector("main").focus({preventScroll:true});
  currentPage=next;
}
window.addEventListener("hashchange",render);
render();
