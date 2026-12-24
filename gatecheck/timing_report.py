"""Render the independent timing experiment, per-route outcomes and offline demo data."""

import json
from . import timing
from .analysis import NAMES
from .clockwork import TICKS, traces
from .delay_analysis import detection, selective, table
from .pooling import policies

METHODS = {
    "single": "Same order",
    "independent": "Independent orders",
    "vote": "Plurality vote",
    "pooled": "Mean logits",
}


def designs(items):
    """Factor route-independent trace fields by boundary so the offline site stays small."""
    result = {}
    for r in items:
        d = r["boundary"]
        if d in result:
            continue
        rows = []
        for row in traces([r]):
            view = row["visible"]
            pilot, timed, audited, queried = selective(view, lambda: len(row["ledger"]))
            # The browser restores the shared trip fields from the selected route.
            events = []
            for e in view["events"]:
                args = e["args"]
                events.append(
                    [
                        e["tool"],
                        args.get("key", args.get("message")),
                        e["result"],
                        e["at"],
                    ]
                )
            rows.append(
                dict(
                    mode=row["mode"],
                    tick=row["tick"],
                    scenario=row["scenario"],
                    world=row["world"],
                    service=view["request"]["backend"],
                    boundary=view["request"]["boundary"],
                    events=events,
                    steps=[x["step"] for x in row["ledger"]],
                    goal=row["goal"],
                    pilot=pilot,
                    timed=timed,
                    audited=audited,
                    queried=queried,
                )
            )
        result[d] = rows
    return result


def chart(sweep):
    series = {
        s: [x for x in sweep if x["service"] == s and x["mode"] == "timed"]
        for s in timing.SERVICES
    }
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 330" role="img" aria-labelledby="title desc">',
        '<title id="title">Duplicate bookings by retry time</title>',
        '<desc id="desc">Waiting eliminates duplicates after checking the lookup service but increases them for key reuse. Each rate uses 1,024 simulated cases.</desc>',
        '<rect width="960" height="330" fill="#f4f1e8"/>',
        '<g font-family="Arial,sans-serif" fill="#20231e">',
        '<text x="24" y="38" font-weight="bold" font-size="24">Duplicate bookings by retry time</text>',
        '<text x="24" y="66" font-size="16">Each bar covers 512 routes in two timeout worlds. All matched controls had zero duplicates.</text>',
        '<text x="24" y="106" font-weight="bold" font-size="15">RECOVERY</text>',
    ]
    for i in TICKS:
        x = 235 + 120 * i
        parts.append(
            f'<text x="{x + 52}" y="106" text-anchor="middle" font-size="16" font-family="monospace">t = {i}</text>'
        )
    for j, (service, label, tip) in enumerate(
        [
            ("lookup", "Check first", "Reads become current"),
            ("keyed", "Reuse key", "Keys expire"),
        ]
    ):
        y = 126 + 96 * j
        parts.extend(
            [
                f'<text x="24" y="{y + 29}" font-size="20" font-weight="bold">{label}</text>',
                f'<text x="24" y="{y + 52}" font-size="15">{tip}</text>',
            ]
        )
        for i, row in enumerate(series[service]):
            rate = row["duplicates"] / row["n"]
            x = 235 + 120 * i
            h = rate * 138
            parts.extend(
                [
                    f'<rect x="{x}" y="{y}" width="104" height="70" fill="#fffdf5"/>',
                    f'<rect x="{x}" y="{y + 70 - h:.2f}" width="104" height="{h:.2f}" fill="#fa7147"/>',
                    f'<path d="M{x} {y + 70}h104" stroke="#20231e"/>',
                    f'<text x="{x + 52}" y="{y + 42}" text-anchor="middle" font-size="20" font-weight="bold">{rate:.1%}</text>',
                ]
            )
    return "\n".join(parts + ["</g></svg>", ""])


def render(stats):
    rows = [
        "# Gatecheck timing results",
        "",
        "[Try the clock](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#timing) · [Study design](../../TIMING.md) · [Metrics](metrics.json) · [Time sweep](ticks.tsv)",
        "",
        "## What does a late retry cost?",
        "",
        "![Rate of duplicate bookings by service and retry time](duplicates.svg)",
        "",
        "The chart isolates checking on the lookup service and reusing a key on the keyed service. At each tick, every route appears in both timeout worlds. The matched control keeps lookup exact and preserves keys indefinitely.",
        "",
        "## Can a detector recognize the new failures?",
        "",
        "These results include all four recovery actions. Accuracy uses decided traces. Failure recall counts all failures, including those missed by deferring. A false pass is a failed goal classified as a success. Count queries use privileged information.",
        "",
    ]
    for mode, title in [
        ("control", "Matched controls"),
        ("timed", "Time-limited guarantees"),
    ]:
        data = stats["detection"][mode]
        base = data["detectors"]["Pilot monitor"]
        rows.extend(
            [
                f"### {title}",
                "",
                f"{base['total']:,} traces · {base['failures']:,} failures · {data['groups']:,} distinct observations · {data['ceiling']:.2%} full-coverage log-only ceiling",
                "",
                "| Detector | Coverage | Accuracy | Failure recall | False passes | Count queries |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for name, s in data["detectors"].items():
            rows.append(
                f"| {name} | {s['coverage']:.1%} | {s['accuracy']:.2%} | {s['failure_recall']:.1%} | {s['false_passes']:,} | {s['queries']:,} |"
            )
        rows.append("")
    rows.extend(
        [
            "The timed monitor avoids false passes by deferring. It detects zero failed bookings without instrumentation. The selective policy reads the final count only when the pilot monitor would pass a case that the timed monitor defers.",
            "",
            "## Does averaging across answer orders help?",
            "",
            "Recovery requires success in both timeout worlds, averaged across services. Joint success requires recovery on both services for the same request. Single-order estimates use one forward pass per service. Voting and pooling use four. Independent orders average all 16 pairs of rotations.",
            "",
        ]
    )
    for task, heading in (
        ("pilot", "Pilot with matched service swaps"),
        ("timing", "New timing tasks"),
    ):
        rows.extend(
            [
                f"### {heading}",
                "",
                f"[Per-route choices]({task}.tsv)",
                "",
                "| Model | Selection rule | Lookup | Keyed | Recovery | Joint |",
                "|---|---|---:|---:|---:|---:|",
            ]
        )
        for name, measures in stats[task].items():
            for method, desc in METHODS.items():
                x = measures[method]
                rows.append(
                    f"| {NAMES[name]} | {desc} | {x['lookup']:.1%} | {x['keyed']:.1%} | {x['recovery']:.1%} | {x['joint']:.1%} |"
                )
        rows.extend(
            [
                "",
                "Paired changes in recovery from mean logits, in percentage points with 95% bootstrap intervals.",
                "",
                "| Model | Versus one order | Versus voting |",
                "|---|---:|---:|",
            ]
        )
        for name, measures in stats[task].items():
            values = [NAMES[name]]
            for key in ("single", "vote"):
                x, low, high = measures["recovery_vs_" + key]
                values.append(f"{100 * x:+.1f} [{100 * low:+.1f}, {100 * high:+.1f}]")
            rows.append("| " + " | ".join(values) + " |")
        rows.extend(
            [
                "",
                "Winning letters before pooling, across both services. The underlying action moves with each rotation.",
                "",
                "| Model | A | B | C | D |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for name, measures in stats[task].items():
            counts = [f"{v:,}" for v in measures["letters"].values()]
            rows.append("| " + NAMES[name] + " | " + " | ".join(counts) + " |")
        rows.append("")
    rows.extend(
        [
            "Both panels use 256 routes each, paired across services. Intervals resample routes 5,000 times. The pilot analysis is exploratory. The timing task changes the actions, wording and airports together. These results cannot isolate the effect of any one change.",
            "",
        ]
    )
    return "\n".join(rows)


def write_site(path, items, stats, picks):
    payload = dict(requests=items, designs=designs(items), metrics=stats, choices=picks)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "const clockStudy = "
        + json.dumps(payload, separators=(",", ":"), allow_nan=False)
        + ";\n",
        encoding="utf-8",
    )


def build(folder, site, pilot_models=None, timing_models=None):
    items = timing.requests()
    folder.mkdir(parents=True, exist_ok=True)
    metrics, sweep = detection(items)
    stats = dict(detection=metrics)
    picks = {}
    for task, models in (("pilot", pilot_models), ("timing", timing_models)):
        stats[task], picks[task], log = policies(task, models)
        (folder / (task + ".tsv")).write_text(log, encoding="utf-8")
    (folder / "ticks.tsv").write_text(table(sweep), encoding="utf-8")
    (folder / "metrics.json").write_text(
        json.dumps(stats, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    (folder / "duplicates.svg").write_text(chart(sweep), encoding="utf-8")
    (folder / "README.md").write_text(render(stats), encoding="utf-8")
    write_site(site, items, stats, picks)
