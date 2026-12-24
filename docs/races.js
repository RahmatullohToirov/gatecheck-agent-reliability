"use strict";
const $ = id => document.getElementById(id);
const stops = ["after_read", "after_write", "finished"];
const contracts = {
  lookup: ["Read ledger", "Check for an existing booking, then write on a miss."],
  cache: ["Result cache", "Check for a published result. A write can precede publication."],
  atomic: ["Atomic key", "At the write step, create only if the booking key is still unused."]
};
const actions = {
  hit:"Found a record", miss:"Found nothing", create:"Created a booking", reuse:"Reused a record",
  conflict:"Prevented a second write", publish:"Published the result", ok:"Returned OK"
};

function expand([order, service, labels]) {
  const visible = {original:"timeout", ok:[]};
  const writers = [];
  let first_count = null;
  const events = labels.map((label,i) => {
    const worker = order[i];
    if (label === "create") writers.push(worker);
    if (label === "ok") {
      visible.ok.push(worker);
      if (first_count === null) first_count = writers.length;
    }
    return [worker, label, writers.length];
  });
  const stop = stops[order.split("A").length - 2];
  return {order,stop,service,visible,events,first_count,writers,failed:writers.length !== 1};
}

const traces = raceData.map(expand);
const panel = new Map();
for (const row of traces) {
  if (!panel.has(row.order)) panel.set(row.order, []);
  panel.get(row.order).push(row);
}
let orders, index, step;
const current = () => panel.get(orders[index]);

function render() {
  const rows = current();
  const {order,events} = rows[0];
  $("order").textContent = order;
  $("position").textContent = "Order " + (index+1) + " / " + orders.length;
  $("progress").textContent = "Step " + step + " / " + order.length;
  $("steps").replaceChildren();
  const counts = {A:0,B:0,C:0};
  events.forEach(([worker],i) => {
    const button = document.createElement("button");
    const action = ["Read","Write","End"][counts[worker]++];
    const narrow = matchMedia("(max-width: 680px)").matches;
    button.textContent = worker;
    const note = document.createElement("small");
    note.textContent = narrow ? i+1 : action;
    button.append(note);
    button.setAttribute("aria-pressed", step === i+1);
    button.setAttribute("aria-label", "Step "+(i+1)+", "+worker+" "+action);
    button.className = i < step ? "done" : "";
    button.onclick = () => {
      step = i+1;
      render();
      $("steps").children[i].focus();
    };
    $("steps").append(button);
  });
  $("cards").replaceChildren();
  for (const row of rows) {
    const [title,rule] = contracts[row.service];
    const card = document.createElement("article");
    const [worker,action,n] = row.events[step-1];
    card.className = n > 1 ? "design bad" : "design";
    for (const [tag,label] of [["small",title],["h2",n + (n === 1 ? " booking" : " bookings")],
      ["p",rule],["strong",worker+" · "+actions[action]]]) {
      const node = document.createElement(tag);
      node.textContent = label;
      card.append(node);
    }
    $("cards").append(card);
  }
  const acks = events.slice(0,step).filter(e => e[1] === "ok").map(e => e[0]+" OK");
  $("hint").textContent = "Client log across all three designs — A timeout" +
    (acks.length ? ", "+acks.join(", ") : "") + ". " +
    (step === order.length ? "All workers have stopped." : "More work is pending.");
  $("advance").disabled = step === order.length;
  $("back").disabled = step === 1;
  history.replaceState(null, "", "#"+order+"/"+step);
}

function select(order, at) {
  const workers = $("workers").value;
  const stop = $("stop").value;
  orders = [...panel.keys()].filter(key => (key.includes("C") ? "3" : "2") === workers && panel.get(key)[0].stop === stop);
  index = Math.max(0,orders.indexOf(order));
  const data = orders.flatMap(key => panel.get(key));
  $("denominator").textContent = "For the selected setup, each design has " + orders.length + " possible orders.";
  $("totals").replaceChildren();
  for (const [service,[name]] of Object.entries(contracts)) {
    const failures = data.filter(r => r.service === service && r.failed);
    const row = $("totals").insertRow();
    for (const val of [name, failures.length, failures.filter(r => r.first_count === 1).length]) {
      row.insertCell().textContent = val;
    }
  }
  step = Number.isInteger(at) && at>0 && at<=orders[index].length ? at : firstOK();
  render();
}

function firstOK() {
  return 1 + current()[0].events.findIndex(e => e[1] === "ok");
}

function restore() {
  const [key,at] = location.hash.slice(1).split("/");
  const order = panel.has(key) ? key : "ABBBAA";
  $("workers").value = order.includes("C") ? "3" : "2";
  $("stop").value = panel.get(order)[0].stop;
  select(order, panel.has(key) ? Number(at) : null);
}

function move(d) {
  index = (index+d+orders.length)%orders.length;
  step = firstOK();
  render();
}

function download(rows,name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([rows.map(r => JSON.stringify(r)).join("\n")+"\n"],
    {type:"application/x-ndjson"}));
  a.download = name + ".jsonl";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href),1000);
}

$("workers").onchange = $("stop").onchange = () => select();
$("prior").onclick = () => move(-1);
$("later").onclick = () => move(1);
$("first").onclick = () => {step = firstOK();render();};
$("back").onclick = () => {step--;render();};
$("advance").onclick = () => {step++;render();};
$("single").onclick = () => download(current(),orders[index]);
$("all").onclick = () => download(traces,"retries");
window.addEventListener("hashchange",restore);
matchMedia("(max-width: 680px)").addEventListener("change",render);
restore();
