"""Evaluate matched and independent rotations, plurality voting and aligned logit pooling."""

from collections import Counter, defaultdict
import csv
import io
import math
from statistics import fmean

from . import policy, timing
from .analysis import choices, interval, execute
from .catalog import DATA, lines, routes
from .clockwork import simulate
from .policy import MODELS
from .simulator import WORLDS


def aggregate(path, ordering):
    """Use each letter position once per candidate. Report a tie instead of breaking it silently."""
    stream = lines(path)
    next(stream)
    table = defaultdict(lambda: defaultdict(list))
    for row in stream:
        values = table[row["route"]]
        for key, score in zip(ordering(row["rotation"]), row["logits"], strict=True):
            values[key].append(score)
    choices = {}
    for key, v in table.items():
        if len(v) != 4 or any(len(scores) != 4 for scores in v.values()):
            raise ValueError("Expected four scores per semantic action")
        avg = {a: math.fsum(scores) / 4 for a, scores in v.items()}
        if list(avg.values()).count(max(avg.values())) != 1:
            raise ValueError("Tied pooled choices")
        choices[key] = max(avg, key=avg.get)
    return choices


def outcomes(r, service, selection):
    """Execute a timing option in both hidden worlds before judging recovery."""
    action, delay = selection.split("_")
    if selection not in timing.OPTIONS:
        raise ValueError("Unknown timing option")
    t = 0 if delay == "now" else r["boundary"]
    pair = [simulate(r, service, "timed", t, action, w) for w in WORLDS]
    return int(
        all(
            x["goal"]["ok"]
            and x["visible"]["events"][-1]["args"]["message"] == "confirmed"
            for x in pair
        )
    )


def collect(name, task, models, items):
    """Group by the service actually shown to the model, including the swapped run."""
    result = {}
    for index, service in enumerate(timing.SERVICES):
        if task == "timing":
            folder = models / service
            inputs = [dict(r, backend=service) for r in items]
            template, ordering = timing.prompt, timing.order
        elif task == "pilot":
            folder = models / "swapped" if index else models
            inputs = [policy.swap_contract(r) if index else r for r in items]
            template, ordering = policy.prompt, policy.order
        else:
            raise ValueError("Unexpected experiment")
        raw = choices(name, inputs, folder, template=template, ordering=ordering)
        pooled = aggregate(folder / f"{name}.jsonl", ordering)
        for r in inputs:
            key = r["route"]
            result[key, r["backend"]] = [raw[key, i][0] for i in range(4)] + [
                pooled[key]
            ]
    return result


def plurality(options, correct):
    """Expected score under a uniform tie break over the most popular actions."""
    counts = Counter(options)
    most = max(counts.values())
    winners = [k for k, v in counts.items() if v == most]
    return fmean(correct[a] for a in winners)


def score_options(r, service, task):
    if task == "timing":
        return {a: outcomes(r, service, a) for a in timing.OPTIONS}
    return {a: execute(dict(r, backend=service), a)["both"] for a in policy.ACTIONS}


def per_route(r, decisions, task):
    choices_by_service = {}
    scores = {}
    for s in timing.SERVICES:
        actions = decisions[r["route"], s]
        correct = score_options(r, s, task)
        choices_by_service[s] = actions
        valid = [correct[a] for a in actions]
        scores[s] = valid + [plurality(actions[:4], correct)]
    a, b = [scores[s] for s in timing.SERVICES]
    matched = fmean(x * y for x, y in zip(a[:4], b[:4], strict=True))
    x, y = fmean(a[:4]), fmean(b[:4])
    return choices_by_service, {
        "single": (x, y, matched),
        "independent": (x, y, x * y),
        "vote": (a[5], b[5], a[5] * b[5]),
        "pooled": (a[4], b[4], a[4] * b[4]),
    }


def policies(task, models=None):
    log = io.StringIO()
    writer = csv.writer(log, delimiter="\t", lineterminator="\n")
    writer.writerow(
        [
            "route",
            "model",
            "service",
            "order_1",
            "order_2",
            "order_3",
            "order_4",
            "pooled",
            "single_success",
            "vote_success",
            "pooled_success",
        ]
    )
    if task == "pilot":
        items = [r for r in routes() if r["split"] == "test"]
        models = models or DATA / "models"
    else:
        items = timing.requests()[: timing.MODEL_SIZE]
        models = models or timing.FOLDER / "models"
    scores = {}
    site = {}
    for name in MODELS:
        decisions = collect(name, task, models, items)
        paired = defaultdict(list)
        for r in items:
            key = r["route"]
            selected, results = per_route(r, decisions, task)
            site.setdefault(key, {})[name] = selected
            for i, s in enumerate(timing.SERVICES):
                writer.writerow(
                    [
                        key,
                        name,
                        s,
                        *selected[s],
                        *[results[m][i] for m in ("single", "vote", "pooled")],
                    ]
                )
            for method, (a, b, joint) in results.items():
                paired[method].append((a, b, joint, (a + b) / 2))
        ordering = policy.order if task == "pilot" else timing.order
        letters = Counter(
            policy.LETTERS[ordering(i).index(action)]
            for values in decisions.values()
            for i, action in enumerate(values[:4])
        )
        scores[name] = {
            "letters": {letter: letters[letter] for letter in policy.LETTERS},
            "pooled_choices": dict(
                Counter(values[-1] for values in decisions.values())
            ),
        }
        for method, values in paired.items():
            means = map(fmean, zip(*values, strict=True))
            scores[name][method] = dict(
                zip(("lookup", "keyed", "joint", "recovery"), means, strict=True)
            )
        for target, idx in [("recovery", 3), ("joint", 2)]:
            for baseline in ("single", "vote"):
                diff = [
                    a[idx] - b[idx]
                    for a, b in zip(paired["pooled"], paired[baseline], strict=True)
                ]
                scores[name][f"{target}_vs_{baseline}"] = [fmean(diff), *interval(diff)]
    return scores, site, log.getvalue()
