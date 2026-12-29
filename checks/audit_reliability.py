"""Recompute the reliability exports without invoking Gatecheck's report code."""

import csv
import json
from itertools import combinations, product
from math import comb
from pathlib import Path

from evalintegrity import audit, audit_reduction

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/reliability"
AGENTS = ("GPT-4.1", "o4-mini")
POLICIES = ("standard", "workflow")
PANELS = tuple(product(AGENTS, ("shared", "solo"), ("none", "oracle")))
CONDITIONS = {(*panel, policy) for panel in PANELS for policy in POLICIES}


def condition(row):
    return tuple(row[k] for k in ("agent", "control", "plan", "policy"))


def records(path):
    with path.open(encoding="utf-8") as stream:
        yield from map(json.loads, stream)


def reference():
    """Read both committed projections directly, before any TSV conversion."""
    raw = {c: {} for c in CONDITIONS}
    for source in ("tau", "coordination"):
        for row in records(ROOT / f"data/{source}/runs.jsonl"):
            if source == "tau":
                if row["domain"] != "telecom" or row["agent"] not in AGENTS:
                    continue
                row.update(control="shared", plan="none", policy="standard")
            c = condition(row)
            key = row["task"], row["trial"]
            if (
                row["domain"] != "telecom"
                or c not in raw
                or key in raw[c]
                or type(row["failed"]) is not bool
                or type(row["trial"]) is not int
            ):
                raise ValueError("Invalid source condition, reward or duplicate trial")
            raw[c][key] = int(not row["failed"])
    tasks = sorted({task for task, _ in next(iter(raw.values()))})
    expected = set(product(tasks, range(4)))
    if len(tasks) != 114 or any(values.keys() != expected for values in raw.values()):
        raise ValueError("Incomplete or misaligned source trials")
    return raw, tasks


def exported(path, *, grouped):
    """Keep one result per policy and reject duplicates before joining."""
    rows = {c: {} for c in CONDITIONS}
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            c = condition(row)
            if c not in rows:
                raise ValueError("Unknown report condition")
            if grouped:
                bits = [row[f"trial_{i}"] for i in range(4)]
                if row["passed"] != str(bits.count("1")):
                    raise ValueError("Inconsistent task total")
                trials = enumerate(bits)
            else:
                trials = [(int(row["trial"]), row["passed"])]
            for trial, value in trials:
                key = row["task"], trial
                if key in rows[c] or value not in ("0", "1"):
                    raise ValueError("Duplicate trial or invalid binary reward")
                rows[c][key] = int(value)
    return rows


def paired(rows, panel):
    a, b = (rows[panel + (policy,)] for policy in POLICIES)
    if a.keys() != b.keys():
        raise ValueError("Unpaired trials")
    for task, i in a:
        yield dict(id=f"{task}/{i}", standard=a[task, i], workflow=b[task, i])


def check_export(raw, path, *, grouped):
    observed = exported(path, grouped=grouped)
    for panel in PANELS:
        result = audit(paired(raw, panel), paired(observed, panel), scores=POLICIES)
        if not result.ok:
            raise ValueError(f"{path.name} {panel}: {result.as_dict()}")


def draws(values, tasks, k):
    """Count all successful subsets directly, without a pass@k formula."""
    for task in tasks:
        bits = [values[task, i] for i in range(4)]
        outcomes = list(combinations(bits, k))
        yield dict(
            id=task,
            count=len(outcomes),
            every=sum(map(all, outcomes)),
            any=sum(map(any, outcomes)),
        )


def check_curves(raw, tasks, metrics):
    if (metrics["tasks"], metrics["runs"]) != (len(tasks), len(raw) * len(tasks) * 4):
        raise ValueError("Incorrect panel totals")
    cells = metrics["cells"]
    if len(cells) != len(raw) or {condition(r) for r in cells} != CONDITIONS:
        raise ValueError("Missing or duplicate curve condition")
    for cell in cells:
        c = condition(cell)
        ks = [p["k"] for p in cell["curve"]]
        if any(type(k) is not int for k in ks) or sorted(ks) != [1, 2, 3, 4]:
            raise ValueError("Incomplete curve")
        for point in cell["curve"]:
            k = point["k"]
            check = audit_reduction(
                draws(raw[c], tasks, k),
                sums=True,
                scores=("every", "any"),
                reported=(point["every"], point["any"]),
                expected_count=len(tasks) * comb(4, k),
                atol="0.000000005",  # reports round to eight decimal places
            )
            if not check.ok:
                raise ValueError(f"Curve mismatch for {c} at k={k}: {check.as_dict()}")


def main():
    raw, tasks = reference()
    check_export(raw, REPORT / "trials.tsv", grouped=False)
    check_export(raw, REPORT / "tasks.tsv", grouped=True)
    check_curves(
        raw, tasks, json.loads((REPORT / "metrics.json").read_text(encoding="utf-8"))
    )
    print("Verified 7,296 rewards in both exports and 128 reliability estimates.")


if __name__ == "__main__":
    main()
