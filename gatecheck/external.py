"""Produce review metrics and a fully offline explorer of external benchmark runs."""

from collections import Counter, defaultdict
from itertools import product
import json

from . import tau
from .delay_analysis import table
from .triage import (
    HORIZONS,
    BUDGETS,
    METHODS,
    auc,
    folds,
    histogram,
    paired_interval,
    predict,
    review,
)

METHOD_TITLES = {
    "error": "Any tool error",
    "calls": "Call volume",
    "repeat": "Repeated calls",
    "transfer": "Cross-domain",
    "within": "Within-domain",
}


def identifier(row):
    return f"{row['domain']}/{row['task']}/{row['agent']}/{row['trial']}"


def describe(rows):
    stats = Counter()
    for row in rows:
        calls = [c for turn in row["turns"] for c in turn]
        flagged = any(c["status"] == "error" for c in calls)
        stats["failures"] += row["failed"]
        stats["missed"] += row["failed"] and not flagged
        stats["false_alarms"] += flagged and not row["failed"]
        stats["detected"] += flagged and row["failed"]
        stats["calls"] += len(calls)
        stats["turns"] += len(row["turns"])
        stats["unreturned"] += sum(c["status"] == "unreturned" for c in calls)
        stats["error_calls"] += sum(c["status"] == "error" for c in calls)
    return dict(
        stats, runs=len(rows), tasks=len({(r["domain"], r["task"]) for r in rows})
    )


def pairs(rows, horizon):
    """Match within domain, task and agent, with identical projected assistant history."""
    groups = defaultdict(lambda: [[], []])
    for i, row in enumerate(rows):
        if len(row["turns"]) < 6:
            continue
        events = json.dumps(
            row["turns"][:horizon], sort_keys=True, separators=(",", ":")
        )
        key = row["domain"], row["task"], row["agent"], events
        groups[key][int(row["failed"])].append(i)
    return [
        (a, b) for passed, failed in groups.values() for a, b in product(passed, failed)
    ]


def comparable_trials(samples):
    """All opposite outcomes on the same task with the same agent."""
    units = defaultdict(lambda: [[], []])
    for i, row in enumerate(samples):
        units[row["domain"], row["task"], row["agent"]][int(row["failed"])].append(i)
    return [(a, b) for good, bad in units.values() for a, b in product(good, bad)]


def evaluate(rows, groups, horizon):
    predicted, weights = predict(rows, groups, horizon)
    results = {}
    for domain in tau.DOMAINS:
        ids = [i for i, r in enumerate(rows) if r["domain"] == domain]
        samples = [rows[i] for i in ids]
        labels = [r["failed"] for r in samples]
        matched = comparable_trials(samples)
        methods = {}
        for name in METHODS:
            scores = [predicted[i][name] for i in ids]
            blocks = histogram(scores, labels)
            methods[name] = dict(
                auroc=auc(blocks),
                paired=sum(
                    (scores[b] > scores[a]) + 0.5 * (scores[b] == scores[a])
                    for a, b in matched
                )
                / len(matched),
                budgets={str(b): review(blocks, b) for b in BUDGETS},
            )
        part = dict(
            runs=len(ids),
            failures=sum(labels),
            methods=methods,
            comparisons=len(matched),
        )
        if horizon == 6:
            part["transfer_minus_error"] = paired_interval(
                samples,
                [[predicted[i][name] for i in ids] for name in ("transfer", "error")],
            )
        results[domain] = part
    return predicted, results, weights


def clean(value):
    """Limit serialization precision. All ranking uses frozen eight-place scores."""
    if type(value) is float:
        return round(value, 8)
    if type(value) is dict:
        return {k: clean(v) for k, v in value.items()}
    if type(value) is list:
        return [clean(v) for v in value]
    return value


def study(rows):
    groups = folds(rows)
    chosen = [r for r in rows if len(r["turns"]) >= 6]
    counts = {d: describe([r for r in rows if r["domain"] == d]) for d in tau.DOMAINS}
    stats = dict(
        all=describe(rows), domains=counts, cohort=len(chosen), ranking={}, matches={}
    )
    fits = {}
    predictions = []
    matched = {}
    for key, h in HORIZONS.items():
        pred, results, fits[key] = evaluate(chosen, groups, h)
        stats["ranking"][key] = results
        matched[key] = pairs(rows, h)
        stats["matches"][key] = dict(
            pairs=len(matched[key]),
            runs=len({i for pair in matched[key] for i in pair}),
        )
        for r, p in zip(chosen, pred, strict=True):
            predictions.append(
                dict(
                    run=identifier(r),
                    fold=groups[r["domain"], r["task"]],
                    horizon=key,
                    failed=int(r["failed"]),
                    **p,
                )
            )
    return clean(stats), fits, predictions, matched


def render(stats):
    a = stats["all"]
    out = [
        "# Failure detection on external runs",
        "",
        "[Interactive review](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/review.html) · [Protocol](../../EXTERNAL.md) · [Per-run scores](predictions.tsv) · [Metrics](metrics.json) · [Coefficients](models.json) · [Pairs](pairs.tsv)",
        "",
        "The June 2025 [τ²-bench release](https://github.com/sierra-research/tau2-bench/tree/37199f36924c8896f5e048360691f8476cd89ba1/data/tau2/results/final) supplied all runs and outcomes. Failure means zero upstream reward. The simulations include model-generated customers.",
        "",
        "## Does an error flag identify a failed task?",
        "",
        f"Of {a['failures']:,} unsuccessful runs, **{a['missed']:,} ({a['missed'] / a['failures']:.1%})** had no assistant tool error flag. Another {a['false_alarms']:,} successful runs had at least one. This comparison uses complete runs.",
        "",
        "| Domain | Runs | Failed | Detected | Missed | False alarms | Recall | Precision |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, s in [*stats["domains"].items(), ("all", a)]:
        out.append(
            f"| {name.title()} | {s['runs']:,} | {s['failures']:,} | {s['detected']:,} | {s['missed']:,} | {s['false_alarms']:,} | {s['detected'] / s['failures']:.1%} | {s['detected'] / (s['detected'] + s['false_alarms']):.1%} |"
        )
    out.extend(
        [
            "",
            "## When do opposite outcomes look the same?",
            "",
            "We match trials within a task and model using only the ordered assistant calls, return flags, argument-repeat indicators and empty turns. Each pair joins a success and a failure. A run can be in several pairs. Different text, arguments or customer actions can explain different rewards.",
            "",
            "| Observation window | Pairs | Distinct runs in pairs |",
            "|---|---:|---:|",
        ]
    )
    for k, label in [("three", "3 turns"), ("six", "6 turns"), ("end", "Full run")]:
        x = stats["matches"][k]
        out.append(f"| {label} | {x['pairs']:,} | {x['runs']:,} |")
    out.extend(
        [
            "",
            "## Review at a fixed budget",
            "",
            f"The following panels use the same {stats['cohort']:,} runs reaching six assistant messages. Recall is the expected share of failures found when reviewing the top 20% within each domain. Ties are resolved uniformly in expectation. Random review recovers approximately 20%. Higher AUROC means better ranking. A score of 0.5 indicates chance ranking.",
            "",
        ]
    )
    for k, label in [
        ("six", "Six assistant turns"),
        ("three", "Three assistant turns"),
        ("end", "Completed runs, retrospective only"),
    ]:
        out.extend(
            [
                f"### {label}",
                "",
                "| Domain | Runs | Failures | Ranking | AUROC | Recall at 20% | Precision at 20% |",
                "|---|---:|---:|---|---:|---:|---:|",
            ]
        )
        for d, r in stats["ranking"][k].items():
            for method, s in r["methods"].items():
                b = s["budgets"]["20"]
                out.append(
                    f"| {d.title()} | {r['runs']:,} | {r['failures']:,} | {METHOD_TITLES[method]} | {s['auroc']:.3f} | {b['recall']:.1%} | {b['precision']:.1%} |"
                )
        out.append("")
        if k == "six":
            out.extend(
                [
                    "**Holding the task and model fixed.** Among all opposite-outcome trial pairs for each task and agent, how often did the failed attempt receive a higher risk score? Each tied score contributes half a win. This comparison allows different tool histories.",
                    "",
                    "| Domain | Pairs | Error flag | Volume | Repeat | Cross-domain | Within-domain |",
                    "|---|---:|---:|---:|---:|---:|---:|",
                ]
            )
            for name, s in stats["ranking"][k].items():
                rates = [f"{s['methods'][m]['paired']:.3f}" for m in METHODS]
                out.append(
                    f"| {name.title()} | {s['comparisons']:,} | "
                    + " | ".join(rates)
                    + " |"
                )
            out.append("")
            out.extend(
                [
                    "Difference in AUROC between the cross-domain detector and the error flag. The 95% intervals use 2,000 paired resamples of target tasks, holding fitted models fixed.",
                    "",
                    "| Domain | Difference | 95% interval |",
                    "|---|---:|---:|",
                ]
            )
            for d, r in stats["ranking"][k].items():
                ci = r["transfer_minus_error"]
                gap = r["methods"]["transfer"]["auroc"] - r["methods"]["error"]["auroc"]
                out.append(
                    f"| {d.title()} | {gap:+.3f} | [{ci['low']:+.3f}, {ci['high']:+.3f}] |"
                )
            out.append("")
    out.extend(
        [
            "The cross-domain detector trains only on the other two domains. Within-domain predictions use five held-out task folds. These are separate post hoc risk models fitted to the published benchmark. They use no agent identity, conversation content, clock, cost or evaluator fields.",
            "",
        ]
    )
    return "\n".join(out)


def build(folder, site):
    rows = tau.load()
    stats, fits, predictions, matched = study(rows)
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in (("metrics", stats), ("models", fits)):
        (folder / f"{name}.json").write_text(
            json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
    (folder / "predictions.tsv").write_text(table(predictions), encoding="utf-8")
    logs = [
        dict(window=k, success=identifier(rows[a]), failure=identifier(rows[b]))
        for k, links in matched.items()
        for a, b in links
    ]
    (folder / "pairs.tsv").write_text(table(logs), encoding="utf-8")
    (folder / "README.md").write_text(render(stats), encoding="utf-8")
    site.parent.mkdir(parents=True, exist_ok=True)
    data = dict(rows=rows, pairs=matched, stats=stats, methods=METHOD_TITLES)
    site.write_text(
        "// Derived from Sierra Research's τ²-bench. See tau-license.txt.\nconst reviewData="
        + json.dumps(data, separators=(",", ":"), allow_nan=False)
        + ";\n",
        encoding="utf-8",
    )
