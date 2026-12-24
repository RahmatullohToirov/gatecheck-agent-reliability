"use strict";

const $ = id => document.getElementById(id);
const controls = ["agent", "control", "plan"].map($);
const [header, ...lines] = reliability.observations.trimEnd().split("\n");
const rows = lines.map(line => {
  const [agent, control, plan, policy, task, ...scores] = line.split("\t");
  return { agent, control, plan, policy, task, bits: scores.slice(0, 4).map(Number), line };
});
const pct = x => (100 * x).toFixed(1) + "%";
const pp = x => (x < 0 ? "−" : x > 0 ? "+" : "") + (100 * Math.abs(x)).toFixed(1);
const categories = ["Gained", "Lost", "Both", "Neither"];
const symbols = ["+", "−", "●", "·"];
let selected, cells, pairs, current;

function updateScores(gaps) {
  const data = [
    ["Per attempt", "one", c => c.curve[0].every],
    ["At least once", "any_four", c => c.curve[3].any],
    ["Every time", "all_four", c => c.curve[3].every]
  ];
  $("scoreboard").innerHTML = data.map(([label, key, read]) => {
    const { delta, interval } = gaps[key];
    const values = cells.map(c => `<strong>${pct(read(c))}</strong>`).join("");
    return `<div class="measure"><b>${label}</b>${values}
      <span class="${delta < 0 ? "down" : "up"}">${pp(delta)}
      <small>[${interval.map(pp).join(", ")}]</small></span></div>`;
  }).join("");
}

function updateSubsets() {
  const k = Number($("k").value);
  const body = cells.map(c => {
    const point = c.curve[k - 1];
    return `<tr><th scope="row">${c.policy}</th><td>${pct(point.any)}</td><td>${pct(point.every)}</td></tr>`;
  }).join("");
  $("subsets").innerHTML = `<table><thead><tr><th>Policy</th><th>≥ 1 of ${k}</th><th>${k} of ${k}</th></tr></thead><tbody>${body}</tbody></table>`;
}

function inspect(position, focus = false) {
  current = (position + pairs.length) % pairs.length;
  const { task, before, after } = pairs[current];
  const active = $("grid").children[current];
  const prior = $("grid").querySelector('[aria-pressed="true"]');
  if (prior) {
    prior.setAttribute("aria-pressed", "false");
    prior.tabIndex = -1;
  }
  active.tabIndex = 0;
  active.setAttribute("aria-pressed", "true");
  if (focus) active.focus();
  $("task-id").textContent = task;
  $("cursor").textContent = `${current + 1} / ${pairs.length}`;
  const count = bits => bits.reduce((a,b) => a+b, 0);
  const [a, b] = [count(before), count(after)];
  $("task-summary").textContent = a === b
    ? `${a} of 4 under both policies` : `From ${a} of 4 to ${b} of 4`;
  const line = (label, bits) => `<tr><th scope="row">${label}</th>${bits.map(v =>
    `<td><span class="bit${v}">${v ? "Pass" : "Fail"}</span></td>`).join("")}</tr>`;
  $("sheet").innerHTML = `<table aria-label="Individual attempts"><thead><tr>
    <th>Attempt</th><th>1</th><th>2</th><th>3</th><th>4</th></tr></thead>
    <tbody>${line("Standard", before)}${line("Workflow", after)}</tbody></table>`;
  history.replaceState(null, "", "#" + [...controls.map(x => x.value), task].join("/"));
}

function draw(task) {
  const [agent, control, plan] = controls.map(x => x.value);
  const matches = r => r.agent === agent && r.control === control && r.plan === plan;
  cells = ["standard", "workflow"].map(policy => reliability.cells.find(c => matches(c) && c.policy === policy));
  const gaps = reliability.contrasts.find(r => r.agent === agent && r.control === control && r.contrast === plan);
  updateScores(gaps);
  updateSubsets();
  $("setting-note").textContent = [
    control === "shared" ? "A simulated user controls some tools." : "The agent gets a ticket and controls all tools.",
    plan === "oracle" ? "It receives the intended tool sequence." : "It must work out the tool sequence."
  ].join(" ");
  selected = rows.filter(matches);
  const workflow = new Map(selected.filter(r => r.policy === "workflow").map(r => [r.task, r.bits]));
  pairs = selected.filter(r => r.policy === "standard").map(r => {
    const before = r.bits, after = workflow.get(r.task);
    const category = before.every(Boolean) ? (after.every(Boolean) ? 2 : 1) : (after.every(Boolean) ? 0 : 3);
    return { task:r.task, before, after, category };
  }).sort((a,b) => a.category - b.category);
  $("grid").innerHTML = pairs.map(({category, task}, i) =>
    `<button class="group${category}" tabindex="-1" aria-pressed="false"
       aria-label="Task ${i+1}, ${task}, ${categories[category]} for four of four">${symbols[category]}</button>`
  ).join("");
  $("legend").innerHTML = categories.map((label,i) =>
    `<span><i class="group${i}">${symbols[i]}</i>${label} <b>${pairs.filter(p => p.category === i).length}</b></span>`
  ).join("");
  const index = pairs.findIndex(p => p.task === task);
  inspect(index >= 0 ? index : Math.max(0, pairs.findIndex(p => p.category === 1)));
}

function restore() {
  const parts = location.hash.slice(1).split("/");
  controls.forEach((input,i) => {
    input.selectedIndex = 0;
    if ([...input.options].some(o => o.value === parts[i])) input.value = parts[i];
  });
  draw(parts[3]);
}

function save(name, text) {
  const a = document.createElement("a");
  a.download = "gatecheck-" + name + ".tsv";
  a.href = URL.createObjectURL(new Blob([text], { type:"text/tab-separated-values;charset=utf-8" }));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

$("grid").onclick = e => {
  if (e.target.tagName === "BUTTON") inspect([...$("grid").children].indexOf(e.target));
};
$("grid").onkeydown = e => {
  const columns = getComputedStyle($("grid")).gridTemplateColumns.split(" ").length;
  const move = { ArrowRight:1, ArrowLeft:-1, ArrowDown:columns, ArrowUp:-columns }[e.key];
  if (move) {
    e.preventDefault();
    inspect(current + move, true);
  }
};
$("prev").onclick = () => inspect(current - 1);
$("next-task").onclick = () => inspect(current + 1);
$("k").onchange = updateSubsets;
$("complete").onclick = () => save("all-tasks", reliability.observations);
$("subset").onclick = () => save(controls.map(c => c.value).join("-"),
  [header,...selected.map(r => r.line)].join("\n") + "\n");
controls.forEach(input => input.onchange = () => draw(pairs[current].task));
window.addEventListener("hashchange", restore);
restore();
