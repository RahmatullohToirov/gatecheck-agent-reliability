"""Enumerate concurrent retries after a timeout and audit the first successful reply."""

import argparse
import json
from collections import Counter, defaultdict
from itertools import product
from math import factorial, prod
from pathlib import Path

from .catalog import ROOT, dump
from .delay_analysis import table

SERVICES = ("lookup", "cache", "atomic")
STOPS = ("after_read", "after_write", "finished")
WORKERS = ("AB", "ABC")


def schedules(workers, stop):
    """All shuffles that preserve each worker's local program order."""
    if workers not in WORKERS or stop not in STOPS:
        raise ValueError("Invalid concurrency or stop point")
    lengths = [STOPS.index(stop) + 1] + [3] * (len(workers) - 1)

    def visit(prefix):
        if not any(lengths):
            yield prefix
            return
        for i, worker in enumerate(workers):
            if lengths[i]:
                lengths[i] -= 1
                yield from visit(prefix + worker)
                lengths[i] += 1

    yield from visit("")


def simulate(service, order):
    if service not in SERVICES or type(order) is not str:
        raise ValueError("Invalid service or schedule")
    counts = Counter(order)
    if (
        set(counts) not in (set("AB"), set("ABC"))
        or counts["A"] not in (1, 2, 3)
        or any(counts[w] != 3 for w in counts if w != "A")
    ):
        raise ValueError("Invalid worker schedule")
    steps = Counter()
    seen = {}
    ledger = []
    cached = False
    replies = []
    events = []
    audit = None
    for worker in order:
        steps[worker] += 1
        step = steps[worker]
        if step == 1:
            seen[worker] = cached if service == "cache" else bool(ledger)
            action = "hit" if seen[worker] else "miss"
        elif step == 2:
            if seen[worker]:
                action = "reuse"
            elif service == "atomic" and ledger:
                action = "conflict"
            else:
                ledger.append(worker)
                action = "create"
        else:
            if service == "cache":
                cached = True
            action = "publish" if worker == "A" else "ok"
            if worker != "A":
                replies.append(worker)
                if audit is None:
                    audit = len(ledger)
        events.append([worker, action, len(ledger)])
    return dict(
        order=order,
        stop=STOPS[counts["A"] - 1],
        service=service,
        visible=dict(original="timeout", ok=replies),
        events=events,
        first_count=audit,
        writers=ledger,
        failed=len(ledger) != 1,
    )


def traces():
    for workers, stop in product(WORKERS, STOPS):
        for order in schedules(workers, stop):
            for service in SERVICES:
                yield simulate(service, order)


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[len(set(r["order"])), r["stop"], r["service"]].append(r)
    output = []
    for (n, stop, service), group in sorted(groups.items()):
        sizes = [STOPS.index(stop) + 1] + [3] * (n - 1)
        total = factorial(sum(sizes)) // prod(map(factorial, sizes))
        if len(group) != total or len({r["order"] for r in group}) != total:
            raise ValueError("Incomplete schedule set")
        failed = sum(r["failed"] for r in group)
        early = sum(r["first_count"] > 1 for r in group)
        output.append(
            dict(
                workers=n,
                stop=stop,
                service=service,
                schedules=total,
                duplicates=failed,
                caught=early,
                late=failed - early,
                triple=sum(len(r["writers"]) == 3 for r in group),
            )
        )
    if len(output) != len(WORKERS) * len(STOPS) * len(SERVICES):
        raise ValueError("Missing schedule stratum")
    return output


def render(stats):
    out = [
        "# Can a second booking appear after a successful reply?",
        "",
        "[Replay the schedules](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/races.html) · [Protocol](../../RACES.md) · [Trace JSONL](../../data/races/traces.jsonl) · [Counts](counts.tsv)",
        "",
        "A is the original timed-out worker. B and optional C are retries. Every row enumerates all legal event orders for that worker count and stopping point. The last three columns count schedules. A triple also counts as a duplicate.",
        "",
        "| Workers | A stops | Service | Orders | Final duplicates | Visible at first OK with count audit | Missed at first OK | Triples |",
        "|---:|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in stats:
        out.append("| " + " | ".join(map(str, row.values())) + " |")
    out.extend(
        [
            "",
            "The schedule counts describe this finite simulator. No probability model for real request timing is assumed.",
        ]
    )
    return "\n".join(out) + "\n"


def report(folder, site):
    rows = list(traces())
    stats = summarize(rows)
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "counts.tsv").write_text(table(stats), encoding="utf-8")
    (folder / "README.md").write_text(render(stats), encoding="utf-8")
    # The browser can reconstruct every event and the exact JSONL from this projection.
    compact = [[r["order"], r["service"], [x[1] for x in r["events"]]] for r in rows]
    site.parent.mkdir(exist_ok=True, parents=True)
    raw = json.dumps(compact, separators=(",", ":"))
    site.write_text("const raceData = " + raw + ";\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reproduced")
    output = parser.parse_args().output
    dump(traces(), output / "data/races/traces.jsonl")
    report(output / "reports/races", output / "races-data.js")
