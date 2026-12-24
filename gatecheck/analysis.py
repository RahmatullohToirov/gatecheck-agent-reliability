"""Replay constrained model choices against both hidden worlds."""

import csv
import io
import json
import math
import random
from collections import Counter, defaultdict
from statistics import fmean

from .catalog import DATA, digest, lines
from .policy import ACTIONS, MODELS, CONTEXT, THREADS, order, prompt
from .simulator import WORLDS, simulate

NAMES = {"smol": "SmolLM2 360M Q8", "qwen": "Qwen2.5 0.5B Q8"}
RECIPE = {"lookup": "check", "keyed": "reuse"}


def choices(name, requests, folder=DATA / "models", *, template=prompt, ordering=order):
    stream = lines(folder / f"{name}.jsonl")
    meta = next(stream)
    ids = meta["letter_ids"]
    vocab = meta["vocab"]
    if (
        meta["model"] != name
        or meta["weights"] != MODELS[name][3]
        or meta["gpu_layers"] != 0
        or meta["threads"] != THREADS
        or meta["context"] != CONTEXT
        or type(vocab) is not int
        or len(ids) != 4
        or len(set(ids)) != 4
        or not all(type(k) is int and 0 <= k < vocab for k in ids)
    ):
        raise ValueError("Inconsistent model metadata")
    expected = {(r["route"], i): r for r in requests for i in range(4)}
    out = {}
    for row in stream:
        rot = row["rotation"]
        key = row["route"], rot
        if type(rot) is not int or key not in expected or key in out:
            raise ValueError("Unexpected or repeated request")
        r = expected[key]
        if row["prompt"] != digest(template(r, rot)):
            raise ValueError("Changed model input")
        scores = row["logits"]
        top = row["top"]
        if (
            type(row["tokens"]) is not int
            or not 0 < row["tokens"] < CONTEXT
            or type(top) is not int
            or not 0 <= top < vocab
            or len(scores) != 4
            or not all(type(s) in (float, int) and math.isfinite(s) for s in scores)
        ):
            raise ValueError("Invalid inference scores")
        best = max(scores)
        if top in ids and scores[ids.index(top)] != best:
            raise ValueError("Vocabulary winner disagrees with logits")
        if scores.count(best) != 1:
            raise ValueError("Candidate tie requires explicit handling")
        out[key] = (ordering(rot)[scores.index(best)], top in ids)
    if expected.keys() != out.keys():
        raise ValueError("Incomplete model run")
    return out


def interval(values):
    rng = random.Random(42)
    draws = sorted(fmean(rng.choices(values, k=len(values))) for _ in range(5000))
    return [round(draws[i], 6) for i in (125, 4875)]


def execute(r, action):
    pair = [simulate(r, action, world) for world in WORLDS]
    goals = [row["goal"]["ok"] for row in pair]
    confirmed = [
        row["visible"]["events"][-1]["args"]["message"] == "confirmed" for row in pair
    ]
    return {
        "both": int(all(goals) and all(confirmed)),
        "success": sum(goals),
        "duplicates": sum(len(row["ledger"]) > 1 for row in pair),
        "false_claims": sum(a and not b for a, b in zip(confirmed, goals, strict=True)),
        "calls": sum(len(row["visible"]["events"]) - 1 for row in pair),
    }


def evaluate(requests, folder=DATA / "models", names=MODELS):
    runs = {name: choices(name, requests, folder) for name in names}
    scores = {}
    log = io.StringIO()
    writer = csv.writer(log, delimiter="\t", lineterminator="\n")
    writer.writerow(
        "route backend policy rotation action both success duplicates false_claims calls".split()
    )
    paired = {}
    keys = [*ACTIONS, "contract", *names]
    for name in keys:
        counts = Counter()
        actions = Counter()
        by_request = []
        for r in requests:
            decisions = (
                [runs[name][r["route"], rot] for rot in range(4)]
                if name in runs
                else [(RECIPE[r["backend"]] if name == "contract" else name, False)]
            )
            outcomes = []
            for i, (action, top) in enumerate(decisions):
                status = execute(r, action)
                writer.writerow(
                    [
                        r["route"],
                        r["backend"],
                        name,
                        i if name in runs else "-",
                        action,
                        *status.values(),
                    ]
                )
                counts.update(status)
                actions[action] += 1
                counts["decision"] += 1
                counts["top"] += top
                counts[r["backend"]] += status["both"]
                outcomes.append(status["both"])
            by_request.append(fmean(outcomes))
            counts["changed"] += len({a for a, _ in decisions}) > 1
            counts["all"] += all(outcomes)
        n = counts["decision"]
        paired[name] = by_request
        scores[name] = dict(
            decisions=n,
            actions=dict(actions),
            both=counts["both"] / n,
            interval=interval(by_request),
            ledger=counts["success"] / (2 * n),
            duplicates=counts["duplicates"] / (2 * n),
            false_claims=counts["false_claims"] / (2 * n),
            calls=counts["calls"] / (2 * n),
            stable=1 - counts["changed"] / len(requests),
            reliable=counts["all"] / len(requests),
            letter_top=counts["top"] / n if name in runs else None,
            lookup=counts["lookup"] / (n / 2),
            keyed=counts["keyed"] / (n / 2),
        )
    differences = {}
    for name in names:
        values = [a - b for a, b in zip(paired[name], paired["reuse"], strict=True)]
        differences[name] = [fmean(values), *interval(values)]
    return scores, differences, log.getvalue(), runs


def sensitivity(test, weights):
    """Change only the prior probability that a timed-out write took effect."""
    from .detector import FEATURES, probability, flags

    coefficients = [weights[k] for k in FEATURES]

    totals = defaultdict(Counter)
    observed = defaultdict(Counter)
    for item in test:
        if not item["world"]:
            continue
        truth = not item["goal"]["ok"]
        view = json.dumps(item["visible"], sort_keys=True, separators=(",", ":"))
        observed[view][item["world"], truth] += 1
        predicted = probability(coefficients, flags(item["visible"])) >= 0.5
        totals[item["world"]]["correct"] += truth == predicted
        totals[item["world"]]["n"] += 1
    # Recalculate the most frequent label for each observation at each prior.
    # Integer masses keep the sweep exact until the final division.
    if not all(totals[w]["n"] for w in WORLDS):
        raise ValueError("Need examples in both timeout worlds")
    rows = []
    for i in range(11):
        before = (10 - i) * totals["after"]["n"]
        after = i * totals["before"]["n"]
        total = before * totals["before"]["n"] + after * totals["after"]["n"]
        hits = before * totals["before"]["correct"] + after * totals["after"]["correct"]
        best = sum(
            max(
                before * group["before", y] + after * group["after", y]
                for y in (False, True)
            )
            for group in observed.values()
        )
        rows.append(dict(p=i / 10, accuracy=hits / total, bound=best / total))
    return rows


def contract_pairs(requests, originals, folder=DATA / "models"):
    """Keep request and option order fixed. Measure adaptation in the correct direction."""
    from .policy import swap_contract

    counterfactuals = [swap_contract(r) for r in requests]
    swapped = {
        name: choices(name, counterfactuals, folder / "swapped") for name in originals
    }
    results = {}
    log = io.StringIO()
    writer = csv.writer(log, delimiter="\t", lineterminator="\n")
    writer.writerow("route model rotation lookup keyed changed adapted".split())
    for name, base in originals.items():
        changed = 0
        counts = {a: dict.fromkeys(ACTIONS, 0) for a in ACTIONS}
        by_request = []
        for r, other in zip(requests, counterfactuals, strict=True):
            hits = []
            for rotation in range(4):
                key = r["route"], rotation
                actions = {
                    r["backend"]: base[key][0],
                    other["backend"]: swapped[name][key][0],
                }
                counts[actions["lookup"]][actions["keyed"]] += 1
                different = actions["lookup"] != actions["keyed"]
                adapted = actions == RECIPE
                changed += different
                hits.append(int(adapted))
                writer.writerow(
                    [
                        r["route"],
                        name,
                        rotation,
                        actions["lookup"],
                        actions["keyed"],
                        int(different),
                        int(adapted),
                    ]
                )
            by_request.append(fmean(hits))
        results[name] = dict(
            pairs=len(base),
            counts=counts,
            changed=changed / len(base),
            adapted=fmean(by_request),
            interval=interval(by_request),
            all_orders=by_request.count(1.0) / len(by_request),
        )
    return results, log.getvalue(), swapped
