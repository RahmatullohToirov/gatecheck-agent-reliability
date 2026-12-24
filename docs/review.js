"use strict";
const $=id=>document.getElementById(id);
const make=(tag,content="",cls="")=>{
  const node=document.createElement(tag);
  node.textContent=content;
  if (cls) node.className=cls;
  return node;
};
const {rows,pairs,stats,methods}=reviewData;
const fmt=n=>n.toLocaleString("en-US");
const pct=n=>(100*n).toFixed(1)+"%";
const title=s=>s.charAt(0).toUpperCase()+s.slice(1);
function download(data,name) {
  const file=new Blob([data.map(x=>JSON.stringify(x)).join("\n")+"\n"],{type:"application/x-ndjson"});
  const a=make("a");
  a.href=URL.createObjectURL(file);
  a.download="gatecheck-"+name+".jsonl";
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1500);
}

let index=0;
function trial(row,limit) {
  const article=make("article");
  article.tabIndex=0;
  const head=make("div","","result");
  head.append(make("strong","Trial "+(row.trial+1)),make("b",row.failed?"Reward 0 · Failed":"Reward 1 · Passed",row.failed?"lost":"won"));
  const list=make("ol");
  for (const [i,turn] of row.turns.entries()) {
    const li=make("li","","step"+(i>=limit?" later":""));
    li.append(make("b",String(i+1).padStart(2,"0")));
    const detail=make("div");
    if (!turn.length) detail.append(make("span","No tool call","empty"));
    for (const c of turn) {
      const line=make("div","","event");
      line.append(make("span",c.tool.replaceAll("_"," ")+(c.repeat?" · repeat":"")),
                  make("b",c.status.toUpperCase(),c.status==="error"?"lost":""));
      detail.append(line);
    }
    li.append(detail);
    list.append(li);
  }
  article.append(head,list);
  return article;
}
function showPair(reset=false) {
  const h=$("window").value,d=$("pair-domain").value;
  const options=pairs[h].filter(([a])=>d==="all"||rows[a].domain===d);
  const n=options.length;
  if (reset) index=0;
  index=n?(index+n)%n:0;
  $("position").textContent=n?fmt(index+1)+" / "+fmt(n):"No pairs";
  $("back").disabled=$("forward").disabled=n<2;
  $("pair-content").hidden=!n;
  if (!n) return;
  const both=options[index].map(i=>rows[i]).sort((a,b)=>a.trial-b.trial);
  const r=both[0];
  const limit=h==="end"?r.turns.length:h==="six"?6:3;
  $("subject").textContent=title(r.domain)+"   /   "+r.agent;
  $("task").textContent="TASK "+r.task.slice(0,8).toUpperCase();
  $("attempts").replaceChildren(...both.map(row=>trial(row,limit)));
  $("attempts").scrollTop=0;
  $("pair-note").textContent=h==="end"?"All "+limit+" assistant turns match. A repeat uses the same tool and arguments as an earlier call.":"The first "+limit+" turns match. Shaded turns come after the comparison window.";
  $("save-pair").onclick=()=>download(both,"pair");
}
$("back").onclick=()=>{index--;showPair();};
$("forward").onclick=()=>{index++;showPair();};
$("window").onchange=$("pair-domain").onchange=()=>showPair(true);

function compare() {
  const panel=stats.ranking[$("horizon").value][$("domain").value];
  const budget=parseInt($("capacity").value,10);
  const k=panel.methods.error.budgets[budget].k;
  $("budget-count").textContent="Review "+fmt(k)+" of "+fmt(panel.runs)+" runs   /   "+fmt(panel.failures)+" failures";
  const head=make("div","","ranking-row column-head");
  for (const label of ["Method","Failures found","Recall","Precision","AUROC"]) head.append(make("span",label));
  const lines=[head];
  for (const [id,s] of Object.entries(panel.methods)) {
    const b=s.budgets[budget];
    const line=make("div","","ranking-row");
    const track=make("div","","track-bg");
    const fill=make("div","","amount");
    fill.style.width=pct(b.recall);
    const mark=make("i");
    mark.style.left=pct(k/panel.runs);
    track.append(fill,mark);
    line.append(make("b",methods[id]),track,make("strong",pct(b.recall)),make("span",pct(b.precision)),make("span",s.auroc.toFixed(3)));
    lines.push(line);
  }
  $("ranking").replaceChildren(...lines);
  $("reference").textContent="The vertical line marks the expected recall from random review ("+pct(k/panel.runs)+"). All windows use runs reaching six assistant turns.";
}
for (const id of ["capacity","horizon","domain"]) $(id).onchange=compare;

function filter() {
  const d=$("export-domain").value,m=$("export-agent").value;
  const selected=rows.filter(r=>(d==="all"||d===r.domain)&&(m==="all"||m===r.agent));
  const failed=selected.filter(x=>x.failed);
  const missed=failed.filter(r=>!r.turns.some(t=>t.some(c=>c.status==="error")));
  $("summary").textContent=fmt(selected.length)+" runs   /   "+fmt(failed.length)+" failed   /   "+fmt(missed.length)+" failed without a flagged tool error";
  $("download").onclick=()=>download(selected,"external");
}
for (const name of new Set(rows.map(r=>r.agent))) $("export-agent").add(new Option(name,name));
$("export-agent").onchange=$("export-domain").onchange=filter;
for (let i=0;i<100;i++) document.querySelector(".bar-grid").append(make("i","",i<79?"miss":"hit"));
showPair();compare();filter();
