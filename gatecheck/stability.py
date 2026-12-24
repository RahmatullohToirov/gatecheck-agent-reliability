"""Paired, task-level repeatability and cross-domain monitoring in telecom."""

import json
import random
from collections import Counter, defaultdict
from itertools import product
from math import comb

from . import coordination as panel, tau, triage
from .delay_analysis import table

SEED = 2406
DRAWS = 5000
SCORES = ("one", "all_four", "any_four")


def curve(counts):
    """Exact finite-sample pass^k and pass@k over four recorded trials."""
    if not counts or any(type(s) is not int or not 0 <= s <= 4 for s in counts):
        raise ValueError("Expected one success count in 0..4 per task")
    freq = Counter(counts)
    points = []
    for k in range(1, 5):
        total = len(counts) * comb(4, k)
        every = sum(n * comb(s, k) for s, n in freq.items())
        missed = sum(n * comb(4 - s, k) for s, n in freq.items())
        points.append(
            dict(
                k=k,
                every=round(every / total, 8),
                any=round((total - missed) / total, 8),
            )
        )
    return points


def paired(values, scale, indices):
    """Task deltas are integers in units of 1/scale until final reporting."""
    means = sorted(sum(map(values.__getitem__, draw)) for draw in indices)
    unit = len(values) * scale
    return dict(
        delta=round(sum(values) / unit, 8),
        interval=[
            round(means[i] / unit, 8)
            for i in (len(means) // 40, len(means) - 1 - len(means) // 40)
        ],
        higher=sum(v > 0 for v in values),
        lower=sum(v < 0 for v in values),
        tied=values.count(0),
    )


def differences(left, right):
    return [b - a for a, b in zip(left, right, strict=True)]


def contrasts(counts, draws=DRAWS):
    """Workflow minus standard. Compare the two policy gaps within each task."""
    rng = random.Random(SEED)
    n = len(next(iter(counts.values())))
    indices = [rng.choices(range(n), k=n) for _ in range(draws)]
    results = []
    for agent, control in product(panel.AGENTS, panel.CONTROLS):
        gaps = {}
        for plan in panel.PLANS:
            a, b = (counts[agent, control, plan, policy] for policy in panel.POLICIES)
            gaps[plan] = dict(
                one=differences(a, b),
                all_four=differences([v == 4 for v in a], [v == 4 for v in b]),
                any_four=differences([v > 0 for v in a], [v > 0 for v in b]),
            )
        gaps["interaction"] = {
            k: differences(gaps["none"][k], gaps["oracle"][k]) for k in SCORES
        }
        for contrast, metrics in gaps.items():
            results.append(
                dict(
                    agent=agent,
                    control=control,
                    contrast=contrast,
                    **{
                        k: paired(d, 4 if k == "one" else 1, indices)
                        for k, d in metrics.items()
                    },
                )
            )
    return results


def train(baseline):
    examples = [
        (triage.features(r["turns"][:6]), r["failed"])
        for r in baseline
        if r["domain"] in ("airline", "retail") and len(r["turns"]) >= 6
    ]
    return triage.fit(examples), len(examples)


def risk(turns, weights):
    if len(turns) < 6:
        return None
    return round(triage.probability(weights, triage.features(turns[:6])), 8)


def monitor(rows):
    eligible = [r for r in rows if r["risk6"] is not None]
    blocks = triage.histogram(
        (r["risk6"] for r in eligible), (not r["passed"] for r in eligible)
    )
    auc = triage.auc(blocks)
    return dict(
        eligible=len(eligible),
        failures=sum(1 - r["passed"] for r in eligible),
        auc=round(auc, 8) if auc is not None else None,
    )


def analyze(baseline, rows):
    weights, size = train(baseline)
    tasks = sorted({r["task"] for r in rows})
    by_cell = defaultdict(list)
    for r in rows:
        by_cell[panel.condition(r)].append(r)
    counts, cells, trials, by_task = {}, [], [], []
    for cell in panel.CONDITIONS:
        info = dict(zip(panel.AXES, cell, strict=True))
        ordered = sorted(by_cell[cell], key=lambda r: (r["task"], r["trial"]))
        observations = [
            dict(
                **info,
                task=r["task"],
                trial=r["trial"],
                passed=int(not r["failed"]),
                risk6=risk(r["turns"], weights),
                turns=len(r["turns"]),
            )
            for r in ordered
        ]
        trials.extend(observations)
        outcomes = {(r["task"], r["trial"]): r["passed"] for r in observations}
        attempts = [[outcomes[t, i] for i in panel.TRIALS] for t in tasks]
        totals = counts[cell] = list(map(sum, attempts))
        for t, bits in zip(tasks, attempts, strict=True):
            by_task.append(
                dict(
                    **info,
                    task=t,
                    **{f"trial_{j}": v for j, v in enumerate(bits)},
                    passed=sum(bits),
                )
            )
        cells.append(
            dict(
                **info,
                curve=curve(totals),
                histogram=[totals.count(i) for i in range(5)],
                monitor=monitor(observations),
            )
        )
    stats = dict(
        tasks=len(tasks),
        runs=len(rows),
        bootstrap=dict(seed=SEED, draws=DRAWS),
        training=dict(n=size, weights=[triage.export_weight(v) for v in weights]),
        cells=cells,
        contrasts=contrasts(counts),
    )
    return stats, trials, by_task


def estimate(metric):
    low, high = metric["interval"]
    return f"{100 * metric['delta']:+.1f} [{100 * low:+.1f}, {100 * high:+.1f}]"


def render(stats):
    out = [
        "# Does a workflow help on every attempt?",
        "",
        "[Interactive comparison](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/reliability.html) · [Protocol](../../RELIABILITY.md) · [Task outcomes](tasks.tsv) · [Trial scores](trials.tsv) · [All estimates](metrics.json)",
        "",
        "These 7,296 simulated runs come from [Sierra Research’s τ²-bench](https://arxiv.org/abs/2506.07982). Each row uses the same 114 tasks, four attempts each. The last three columns partition the tasks by the number of successful attempts.",
        "",
        "| Agent | Control | Plan | Policy | Success per attempt | None | 1–3 | All 4 |",
        "|---|---|---|---|---:|---:|---:|---:|",
    ]
    for c in stats["cells"]:
        h = c["histogram"]
        out.append(
            f"| {c['agent']} | {c['control']} | {c['plan']} | {c['policy']} | {c['curve'][0]['every']:.1%} | {h[0]} | {sum(h[1:4])} | {h[4]} |"
        )
    out += [
        "",
        "## Workflow minus standard policy",
        "",
        "Each estimate is a paired difference in percentage points with a 95% task bootstrap interval. Higher and lower count tasks that gained or lost a perfect four-attempt record. Interaction measures how much the workflow difference changes with an oracle plan, relative to no plan.",
        "",
        "| Agent | Control | Plan or contrast | One attempt | All four | At least one | Higher / lower (all four) |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for row in stats["contrasts"]:
        a = row["all_four"]
        movement = (
            f"{a['higher']} / {a['lower']}" if row["contrast"] != "interaction" else "—"
        )
        out.append(
            f"| {row['agent']} | {row['control']} | {row['contrast']} | {estimate(row['one'])} | {estimate(a)} | {estimate(row['any_four'])} | {movement} |"
        )
    out += [
        "",
        "## Does the same monitor rank failures across conditions?",
        "",
        f"One logistic model trained on {stats['training']['n']:,} airline and retail runs scores the first six assistant turns. AUROC measures ranking within each condition among runs reaching that point. 0.5 is chance. Very few failures or many short runs can make these estimates misleading. The denominator before filtering is 456 per row.",
        "",
        "| Agent | Control | Plan | Policy | Eligible | Failed among eligible | AUROC |",
        "|---|---|---|---|---:|---:|---:|",
    ]
    for c in stats["cells"]:
        m = c["monitor"]
        score = "—" if m["auc"] is None else f"{m['auc']:.3f}"
        out.append(
            f"| {c['agent']} | {c['control']} | {c['plan']} | {c['policy']} | {m['eligible']} | {m['failures']} | {score} |"
        )
    return "\n".join(out) + "\n"


def build(folder, site):
    baseline = tau.load()
    stats, trials, tasks = analyze(baseline, panel.load(baseline))
    folder.mkdir(parents=True, exist_ok=True)
    site.parent.mkdir(parents=True, exist_ok=True)
    for name, text in {
        "README.md": render(stats),
        "metrics.json": json.dumps(stats, indent=2, allow_nan=False) + "\n",
        "trials.tsv": table(trials),
        "tasks.tsv": table(tasks),
    }.items():
        (folder / name).write_text(text, encoding="utf-8")
    payload = json.dumps(
        dict(**stats, observations=table(tasks)), allow_nan=False, separators=(",", ":")
    )
    site.write_text(
        "// Rebuild with python -m gatecheck.report\nconst reliability = "
        + payload
        + ";\n",
        encoding="utf-8",
    )
