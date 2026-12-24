"""Measure transfer under bounded staleness and key expiry, with matched controls."""

from collections import Counter, defaultdict
import csv
import io

from .catalog import DATA, lines
from .challenge import fingerprint
from .clockwork import MODES, traces
from .detector import fit, flags, probability, monitor


def selective(view, read_count):
    """Only consult the instrumented service on a newly ambiguous pilot pass."""
    pilot = monitor(view)[0]
    timed = monitor(view, respect_time=True)[0]
    query = pilot == "pass" and timed == "unknown"
    audited = monitor(view, read_count(), respect_time=True)[0] if query else timed
    return pilot, timed, audited, query


def classify(row, weights):
    view = row["visible"]
    pilot, timed, audited, query = selective(view, lambda: len(row["ledger"]))
    return {
        "Frozen logistic": "fail"
        if probability(weights, flags(view)) >= 0.5
        else "pass",
        "Pilot monitor": pilot,
        "Timed monitor": timed,
        "Selective count": audited,
        "Full count": monitor(view, len(row["ledger"]), respect_time=True)[0],
    }, query


def detection(items):
    weights = fit(lines(DATA / "traces/train.jsonl"))
    summary = {mode: defaultdict(Counter) for mode in MODES}
    grouped = {mode: defaultdict(Counter) for mode in MODES}
    curves = defaultdict(Counter)
    for row in traces(items):
        view = row["visible"]
        service = view["request"]["backend"]
        mode = row["mode"]
        goal = row["goal"]["ok"]
        grouped[mode][fingerprint(view)][goal] += 1
        decisions, query = classify(row, weights)
        for name, prediction in decisions.items():
            s = summary[mode][name]
            s["total"] += 1
            s["queries"] += int(
                name == "Full count" or (name == "Selective count" and query)
            )
            s["failures"] += int(not goal)
            if prediction == "unknown":
                continue
            s["decided"] += 1
            s["correct"] += int((prediction == "pass") == goal)
            s["false_passes"] += int(prediction == "pass" and not goal)
            s["detected"] += int(prediction == "fail" and not goal)
        if row["scenario"] == {"lookup": "check", "keyed": "reuse"}[service]:
            c = curves[service, mode, row["tick"]]
            c["n"] += 1
            c["duplicates"] += int(row["goal"]["reason"] == "duplicate")
            c["missed"] += int(not goal and decisions["Pilot monitor"] == "pass")
    stats = {}
    for mode, systems in summary.items():
        groups = grouped[mode]
        result = {}
        for name, s in systems.items():
            result[name] = dict(
                s,
                coverage=s["decided"] / s["total"],
                accuracy=s["correct"] / s["decided"] if s["decided"] else None,
                failure_recall=s["detected"] / s["failures"] if s["failures"] else None,
                false_passes=s["false_passes"],
                detected=s["detected"],
            )
        stats[mode] = dict(
            groups=len(groups),
            ambiguous=sum(len(g) > 1 for g in groups.values()),
            ceiling=sum(max(g.values()) for g in groups.values())
            / sum(g.total() for g in groups.values()),
            detectors=result,
        )
    sweep = [dict(service=k, mode=m, tick=t, **v) for (k, m, t), v in curves.items()]
    return stats, sweep


def table(rows):
    out = io.StringIO()
    writer = csv.DictWriter(
        out, fieldnames=rows[0].keys(), delimiter="\t", lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()
