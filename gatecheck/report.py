"""Rebuild every result and the offline interactive replay from committed data."""

import argparse
import json
from collections import Counter
from pathlib import Path

from .analysis import NAMES, evaluate, sensitivity, contract_pairs
from .figure import draw
from .catalog import ROOT, DATA, airports, lines, routes
from .detector import benchmark, ceiling, monitor
from .policy import MODELS
from .simulator import traces


def verified(items, split):
    saved = lines(DATA / "traces" / f"{split}.jsonl")
    for expected, actual in zip(traces(items), saved, strict=True):
        if expected != actual:
            raise ValueError("Trace or outcome mismatch in " + expected["route"])
        yield actual


def label(name):
    return NAMES.get(
        name,
        {
            "check": "Always check",
            "claim": "Always claim",
            "reuse": "Reuse key",
            "fresh": "New key",
            "contract": "Contract-aware",
        }.get(name),
    )


def render(stats):
    limit = stats["ambiguity"]
    rows = [
        "# Gatecheck results",
        "",
        "## What can a detector infer from tool logs?",
        "",
        f"The {limit['total']:,} test traces have {limit['groups']:,} distinct observations. "
        f"{limit['ambiguous_groups']:,} observations each occur twice with opposite ledger outcomes. "
        f"A classifier that sees only the observation can get at most {limit['best_correct']:,} right "
        f"({limit['best_correct'] / limit['total']:.1%}) under this test distribution.",
        "",
        "A positive means a failed booking goal. Accuracy, precision, recall and F1 use only decided traces. "
        "Coverage counts the fraction decided. The last column counts correctly located failures out of all failed test traces.",
        "",
        "| Detector | Coverage | Accuracy | Precision | Recall | F1 | Located / 2,560 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, d in stats["detectors"].items():
        end = "—" if d["localized"] is None else f"{d['localized']:,}"
        rows.append(
            f"| {name} |"
            + "".join(
                f" {d[k]:.1%} |"
                for k in ("coverage", "accuracy", "precision", "recall", "f1")
            )
            + f" {end} |"
        )
    rows.extend(
        [
            "",
            "The trace monitor defers when both outcomes are possible. The last row receives the actual final count as an additional input. "
            "Its perfect result depends on the single-request simulator and the accuracy of that count.",
            "",
            "## Can the agent recover from either timeout?",
            "",
            "The Both column requires one valid booking and a confirmation in each timeout world. "
            "Ledger, duplicate and false confirmation rates use individual worlds. Calls include the initial quote and booking but exclude the final message.",
            "",
            "| Policy | Decisions | Both [95% interval] | Ledger | Duplicate | False confirmation | Calls |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for name, d in stats["policies"].items():
        lo, hi = d["interval"]
        rows.append(
            f"| {label(name)} | {d['decisions']:,} | {d['both']:.1%} [{lo:.1%}, {hi:.1%}] | {d['ledger']:.1%} | {d['duplicates']:.1%} | {d['false_claims']:.1%} | {d['calls']:.2f} |"
        )
    rows.extend(
        [
            "",
            "## How sensitive are the models to option order?",
            "",
            "The models rank four single-token actions. Each request has four cyclic presentations. "
            "Top letter measures whether the vocabulary winner was one of those four tokens. "
            "Stable means the same action across all four rotations. The All four score requires success in both worlds at every rotation.",
            "",
            "| Model | Top letter | Stable | All four | Both, lookup | Both, keyed | Both minus reuse, pp [95% interval] |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for name, (mean, lo, hi) in stats["differences"].items():
        d = stats["policies"][name]
        rows.append(
            f"| {label(name)} | {d['letter_top']:.1%} | {d['stable']:.1%} | {d['reliable']:.1%} | {d['lookup']:.1%} | {d['keyed']:.1%} | {100 * mean:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}] |"
        )
    rows.extend(
        [
            "",
            "## Does the action change when the contract changes?",
            "",
            "Each pair holds the route, date, seats and option order fixed. Only the tool guarantee changes. "
            "Adaptation requires checking on the lookup service and reusing the key on the keyed service. "
            "The last column counts requests with correct adaptation in every rotation.",
            "",
            "| Model | Pairs | Changed action | Correct adaptation [95% interval] | All orders |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for name, item in stats["contracts"].items():
        lo, hi = item["interval"]
        rows.append(
            f"| {label(name)} | {item['pairs']:,} | {item['changed']:.1%} | {item['adapted']:.1%} [{lo:.1%}, {hi:.1%}] | {item['all_orders']:.1%} |"
        )
    for name, item in stats["contracts"].items():
        rows.extend(
            [
                "",
                f"### {label(name)} paired action counts",
                "",
                "Rows give the lookup service choice. Columns give the keyed service choice. The bold cell is the correct combination.",
                "",
                "| Lookup / keyed | Check | Reuse | Fresh | Claim |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for a, counts in item["counts"].items():
            values = [
                f"**{n}**" if a == "check" and b == "reuse" else str(n)
                for b, n in counts.items()
            ]
            rows.append(f"| {a.capitalize()} | " + " | ".join(values) + " |")
    rows.extend(
        [
            "",
            "[Inspect the paired choices](contracts.tsv). These extra model runs are separate from the original recovery scores.",
            "",
            "Intervals use 5,000 paired bootstrap draws over the 256 requests, retaining both worlds and all rotations within a request. "
            "They measure sensitivity to this request mix. They exclude template, checkpoint and simulator uncertainty. A zero-width interval at zero means no observed request succeeded. It does not establish an impossible population event.",
            "",
            "## How much does the timeout assumption matter?",
            "",
            "Here we condition on timeouts, weight the four recovery actions equally and change the probability that the original write committed. "
            "The logistic weights stay fixed. The ceiling assumes the new probability is known.",
            "",
            "![Accuracy under changing probabilities of an already saved booking](sensitivity.svg)",
            "",
            "| Commit probability | Logistic accuracy | Trace-only ceiling |",
            "|---:|---:|---:|",
        ]
    )
    rows.extend(
        f"| {row['p']:.0%} | {row['accuracy']:.1%} | {row['bound']:.1%} |"
        for row in stats["shift"]
    )
    rows.extend(
        [
            "",
            "[Method](../METHODS.md) · [Request-level actions](actions.tsv) · [Machine-readable results](metrics.json) · [Detector coefficients](weights.json)",
            "",
        ]
    )
    return "\n".join(rows)


def site_payload(test, requests, runs, swapped, stats):
    ports = {a["iata_code"]: a["municipality"] for a in airports()}
    cases = {}
    for r in requests:
        key = r["route"]
        cases[key] = dict(
            request=r,
            cities=[ports[r["origin"]], ports[r["destination"]]],
            actions={
                name: [choices[key, rot][0] for rot in range(4)]
                for name, choices in runs.items()
            },
            swapped={
                name: [choices[key, rot][0] for rot in range(4)]
                for name, choices in swapped.items()
            },
            traces={},
        )
    for t in test:
        view = t["visible"]
        idx = t["scenario"] + ("/" + t["world"] if t["world"] else "")
        cases[t["route"]]["traces"][idx] = dict(
            events=view["events"],
            entries=t["ledger"],
            goal=t["goal"],
            verdict=monitor(view)[0],
            audited=monitor(view, len(t["ledger"]))[0],
        )
    return {"cases": cases, "metrics": stats}


def build(folder, model_dir=DATA / "models", names=MODELS):
    items = routes()
    held = [r for r in items if r["split"] == "test"]
    train = [r for r in items if r["split"] == "train"]
    test = list(verified(held, "test"))
    metrics, weights = benchmark(verified(train, "train"), test)
    policies, differences, actions, runs = evaluate(held, model_dir, names)
    contracts, pairs, swapped = contract_pairs(held, runs, model_dir)
    stats = dict(
        contracts=contracts,
        ambiguity=ceiling(test),
        detectors=metrics,
        policies=policies,
        differences=differences,
        shift=sensitivity(test, weights),
        test_labels=dict(Counter(t["goal"]["reason"] for t in test)),
    )
    folder.mkdir(exist_ok=True, parents=True)
    for name, obj in [
        ("metrics", stats),
        ("weights", {k: round(v, 10) for k, v in weights.items()}),
    ]:
        (folder / f"{name}.json").write_text(
            json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
    (folder / "sensitivity.svg").write_text(draw(stats), encoding="utf-8")
    (folder / "contracts.tsv").write_text(pairs, encoding="utf-8")
    (folder / "actions.tsv").write_text(actions, encoding="utf-8")
    (folder / "README.md").write_text(render(stats), encoding="utf-8")
    return site_payload(test, held, runs, swapped, stats)


def write_js(payload, path):
    path.parent.mkdir(exist_ok=True, parents=True)
    raw = json.dumps(
        payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )
    path.write_text(
        "// Rebuild with python -m gatecheck.report\nconst gatecheck = " + raw + ";\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reproduced/reports")
    parser.add_argument("--site", type=Path, default=ROOT / "reproduced/data.js")
    parser.add_argument("--models", type=Path, default=DATA / "models")
    parser.add_argument("--timing-models", type=Path, default=DATA / "timing/models")
    args = parser.parse_args()
    from . import external, races, stability, timing_report

    write_js(build(args.output, args.models), args.site)
    timing_report.build(
        args.output / "timing",
        args.site.with_name("timing-data.js"),
        args.models,
        args.timing_models,
    )
    external.build(args.output / "external", args.site.with_name("review-data.js"))
    races.report(args.output / "races", args.site.with_name("races-data.js"))
    stability.build(
        args.output / "reliability", args.site.with_name("reliability-data.js")
    )
