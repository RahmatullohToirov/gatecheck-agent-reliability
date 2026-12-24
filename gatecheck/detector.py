"""Trace-only detectors, a count-assisted monitor, and an empirical accuracy bound."""

import json
import math
from collections import Counter, defaultdict

FEATURES = (
    "intercept",
    "timeout",
    "declined",
    "ack",
    "two_ack",
    "found",
    "empty",
    "unavailable",
    "reused",
    "mismatch",
    "overspend",
    "confirmed",
    "lookup_backend",
    "two_keys",
    "two_calls",
)


def invalid(request, args):
    return (
        any(request[f] != args[f] for f in ("origin", "destination", "day", "seats"))
        or args["total"] > request["budget"]
    )


def flags(view):
    events = view["events"]
    req = view["request"]
    calls = [e for e in events if e["tool"] == "book"]
    ack = [e["args"] for e in calls if e["result"] == "ok"]
    results = {e["result"] for e in events}
    keys = {c["args"]["key"] for c in calls}
    return tuple(
        map(
            int,
            (
                True,
                "timeout" in results,
                "declined" in results,
                bool(ack),
                len(ack) > 1,
                "found" in results,
                "empty" in results,
                "unavailable" in results,
                len(keys) < len(calls),
                any(invalid(req, a) for a in ack),
                any(a["total"] > req["budget"] for a in ack),
                events[-1]["args"]["message"] == "confirmed",
                req["backend"] == "lookup",
                len(keys) > 1,
                len(calls) > 1,
            ),
        )
    )


def probability(weights, values):
    return 1 / (
        1 + math.exp(-math.fsum(w * v for w, v in zip(weights, values, strict=True)))
    )


def fit(training, epochs=500):
    """Deterministic full batch logistic regression on compressed sufficient counts."""
    buckets = Counter()
    for example in training:
        if example["split"] != "train":
            raise ValueError("Training requires training rows only")
        buckets[flags(example["visible"]), int(not example["goal"]["ok"])] += 1
    n = buckets.total()
    if not n:
        raise ValueError("No training data")
    weights = [0.0] * len(FEATURES)
    for _ in range(epochs):
        grad = [0.0] * len(weights)
        for (features, y), count in sorted(buckets.items()):
            delta = (probability(weights, features) - y) * count / n
            for i, v in enumerate(features):
                grad[i] += delta * v
        for i, g in enumerate(grad):
            weights[i] -= 0.8 * (g + (0.0005 * weights[i] if i else 0))
    return weights


def monitor(view, count=None, *, respect_time=False):
    """Follow possible successful writes. Return failing, passing or unresolved."""
    req = view["request"]
    boundary = req.get("boundary") if respect_time else None
    states = {()}
    for i, event in enumerate(view["events"], 1):
        args = event["args"]
        result = event["result"]
        # The initial write happens at t=0. After expiry it no longer deduplicates a retry.
        expired = (
            boundary is not None
            and req["backend"] == "keyed"
            and event["at"] >= boundary
        )
        if event["tool"] == "book" and result in ("ok", "timeout"):
            nxt = set(states) if result == "timeout" else set()
            for state in states:
                if (
                    req["backend"] == "keyed"
                    and not expired
                    and any(k == args["key"] for k, _, _ in state)
                ):
                    nxt.add(state)
                else:
                    nxt.add((*state, (args["key"], invalid(req, args), i)))
            states = nxt
        if event["tool"] == "lookup" and result != "unavailable":
            if result == "empty" and boundary is not None and event["at"] < boundary:
                continue  # A stale negative read cannot disprove an earlier write.
            states = {s for s in states if bool(s) == (result == "found")}
    if count is not None:
        states = {s for s in states if len(s) == count}
    if not states:
        raise ValueError("Inconsistent trace or externally supplied count")
    failures = set()
    for state in states:
        if not state:
            failures.add(len(view["events"]))
        elif state[0][1]:
            failures.add(state[0][2])
        elif len(state) > 1:
            failures.add(state[1][2])
        else:
            failures.add(None)
    if None in failures and len(failures) > 1:
        return "unknown", None
    if failures == {None}:
        return "pass", None
    return "fail", next(iter(failures)) if len(failures) == 1 else None


def ceiling(examples):
    """Best possible deterministic classification on this exact observed mix."""
    groups = defaultdict(Counter)
    for item in examples:
        key = json.dumps(item["visible"], sort_keys=True, separators=(",", ":"))
        groups[key][item["goal"]["ok"]] += 1
    return {
        "groups": len(groups),
        "ambiguous_groups": sum(len(c) > 1 for c in groups.values()),
        "ambiguous_rows": sum(c.total() for c in groups.values() if len(c) > 1),
        "best_correct": sum(max(c.values()) for c in groups.values()),
        "total": sum(c.total() for c in groups.values()),
    }


def benchmark(training, test):
    weights = fit(training)
    models = (
        "Any tool problem",
        "Acknowledgment rules",
        "Logistic regression",
        "Trace monitor",
        "Monitor + count",
    )
    scores = {m: Counter() for m in models}
    for item in test:
        view = item["visible"]
        events = view["events"]
        failed = not item["goal"]["ok"]
        results = {e["result"] for e in events}
        ack = [e for e in events if e["result"] == "ok" and e["tool"] == "book"]
        baseline = bool(results & {"timeout", "declined", "unavailable"})
        rules = len(ack) != 1 or any(invalid(view["request"], a["args"]) for a in ack)
        linear = probability(weights, flags(view)) >= 0.5
        decisions = [
            ("fail" if flag else "pass", None) for flag in (baseline, rules, linear)
        ]
        decisions.extend([monitor(view), monitor(view, len(item["ledger"]))])
        for model, (verdict, step) in zip(models, decisions, strict=True):
            score = scores[model]
            score["total"] += 1
            if verdict == "unknown":
                score["deferred"] += 1
                continue
            predicted = verdict == "fail"
            score[
                ("t" if predicted == failed else "f") + ("p" if predicted else "n")
            ] += 1
            if step is not None and failed and step == item["goal"]["step"]:
                score["localized"] += 1
    metrics = {}
    for model, s in scores.items():
        called = s["total"] - s["deferred"]
        tp, fp, fn = s["tp"], s["fp"], s["fn"]
        metrics[model] = dict(
            total=s["total"],
            decided=called,
            coverage=called / s["total"],
            accuracy=(tp + s["tn"]) / called,
            precision=tp / (tp + fp) if tp + fp else 0,
            recall=tp / (tp + fn) if tp + fn else 0,
            f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0,
            localized=s["localized"]
            if model.startswith(("Trace", "Monitor"))
            else None,
            confusion={k: s[k] for k in ("tp", "fp", "tn", "fn")},
        )
    return metrics, dict(zip(FEATURES, weights, strict=True))
