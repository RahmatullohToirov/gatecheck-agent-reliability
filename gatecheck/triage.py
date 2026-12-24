"""Task-disjoint failure prediction from observable prefixes of external runs."""

from collections import Counter, defaultdict
from itertools import groupby
import math
import random

from .tau import DOMAINS

HORIZONS = {"three": 3, "six": 6, "end": None}
FEATURES = (
    "bias",
    "calls",
    "different_tools",
    "repeat_arguments",
    "same_name",
    "errors",
    "text_turns",
    "parallel_turns",
    "longest_tool_streak",
    "last_is_call",
    "last_is_error",
)
PENALTY = 0.01
METHODS = ("error", "calls", "repeat", "transfer", "within")
BUDGETS = (5, 10, 20, 30, 50)


def features(turns):
    """Summarize an already truncated sequence. No task, agent or domain identifiers."""
    calls = [c for turn in turns for c in turn]
    freq = Counter(c["tool"] for c in calls)
    longest = max(
        (len(list(g)) for value, g in groupby(map(bool, turns)) if value), default=0
    )
    counts = (
        len(calls),
        len(freq),
        sum(c["repeat"] for c in calls),
        max(freq.values(), default=0),
        sum(c["status"] == "error" for c in calls),
        sum(not t for t in turns),
        sum(len(t) > 1 for t in turns),
        longest,
    )
    return (
        1.0,
        *map(math.log1p, counts),
        int(bool(turns[-1])),
        int(any(c["status"] == "error" for c in turns[-1])),
    )


def dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b, strict=True))


def probability(weights, x):
    score = dot(weights, x)
    e = math.exp(-abs(score))
    return 1 / (1 + e) if score >= 0 else e / (1 + e)


def solve(matrix, rhs):
    """Partial-pivot elimination for the small regularized Newton system."""
    n = len(rhs)
    rows = [[*m, v] for m, v in zip(matrix, rhs, strict=True)]
    for i in range(n):
        top = max(range(i, n), key=lambda j: abs(rows[j][i]))
        rows[i], rows[top] = rows[top], rows[i]
        if abs(rows[i][i]) < 1e-12:
            raise ValueError("Singular update")
        for j in range(i + 1, n):
            factor = rows[j][i] / rows[i][i]
            for k in range(i, n + 1):
                rows[j][k] -= factor * rows[i][k]
    result = [0.0] * n
    for i in reversed(range(n)):
        result[i] = (rows[i][-1] - dot(rows[i][i + 1 : n], result[i + 1 :])) / rows[i][
            i
        ]
    return result


def fit(examples):
    grouped = defaultdict(Counter)
    for x, y in examples:
        grouped[x][int(y)] += 1
    if {k for c in grouped.values() for k in c} != {0, 1}:
        raise ValueError("Both classes required")
    batch = sorted((x, c.total(), c[1]) for x, c in grouped.items())
    n = sum(c for _, c, _ in batch)
    dim = len(FEATURES)
    w = [0.0] * dim
    for _ in range(25):
        grad = [0.0] * dim
        hess = [[0.0] * dim for _ in w]
        for x, count, positive in batch:
            p = probability(w, x)
            delta = p * count - positive
            curvature = count * p * (1 - p)
            for i, xi in enumerate(x):
                if not xi:
                    continue
                grad[i] += delta * xi
                for j in range(i + 1):
                    hess[i][j] += curvature * xi * x[j]
        for i in range(dim):
            for j in range(i):
                hess[j][i] = hess[i][j]
            if i:
                grad[i] += n * PENALTY * w[i]
                hess[i][i] += n * PENALTY
        update = solve(hess, grad)
        w = [a - b for a, b in zip(w, update, strict=True)]
        if max(map(abs, update)) < 1e-8:
            return w
    raise ValueError("Logistic regression did not converge")


def folds(rows):
    # Map whole tasks before excluding short runs. Every agent and trial stays together.
    return {
        (d, key): i % 5
        for d in DOMAINS
        for i, key in enumerate(sorted({r["task"] for r in rows if r["domain"] == d}))
    }


def split(rows, groups, domain, fold=None):
    if fold is None:
        return (
            [i for i, r in enumerate(rows) if r["domain"] != domain],
            [i for i, r in enumerate(rows) if r["domain"] == domain],
        )
    train, test = [], []
    for i, r in enumerate(rows):
        if r["domain"] == domain:
            (test if groups[domain, r["task"]] == fold else train).append(i)
    return train, test


def export_weight(value):
    """Normalize the sign of rounded zero for byte-identical JSON across libm builds."""
    rounded = round(value, 10)
    return 0.0 if rounded == 0 else rounded


def predict(rows, groups, horizon):
    xs = [features(r["turns"][:horizon]) for r in rows]
    data = [(x, r["failed"]) for x, r in zip(xs, rows, strict=True)]
    preds = [
        dict(error=int(x[5] > 0), calls=round(x[1], 8), repeat=round(x[3], 8))
        for x in xs
    ]
    fits = {}
    for domain in DOMAINS:
        for fold in (None, *range(5)):
            train, test = split(rows, groups, domain, fold)
            w = fit(data[i] for i in train)
            label = "transfer" if fold is None else "within"
            fits[f"{domain}/{label}/{fold if fold is not None else 'all'}"] = dict(
                train=len(train), test=len(test), weights=[export_weight(v) for v in w]
            )
            for i in test:
                preds[i][label] = round(probability(w, xs[i]), 8)
    if any(set(p) != set(METHODS) for p in preds):
        raise ValueError("Incomplete prediction panel")
    return preds, fits


def histogram(scores, labels):
    """Descending tie blocks. Each holds (score, run count, failure count)."""
    buckets = defaultdict(Counter)
    for score, y in zip(scores, labels, strict=True):
        if not math.isfinite(score):
            raise ValueError("Non-finite score")
        buckets[score][y] += 1
    return [(s, c.total(), c[True]) for s, c in sorted(buckets.items(), reverse=True)]


def auc(blocks):
    good = bad = twice = 0
    for _, n, f in blocks:
        twice += (2 * bad + f) * (n - f)
        good += n - f
        bad += f
    return twice / (2 * bad * good) if good and bad else None


def review(blocks, budget):
    """Expected failures found. Uniform tie-breaking at the last score."""
    if not 0 < budget <= 100:
        raise ValueError("Budget must be in (0, 100]")
    n = sum(b[1] for b in blocks)
    total = sum(b[2] for b in blocks)
    k = math.ceil(n * budget / 100)
    if not k:
        raise ValueError("Empty review set")
    left = k
    hits = 0.0
    for score, size, bad in blocks:
        share = min(left, size) / size
        hits += bad * share
        left -= size
        if left <= 0:
            break
    return dict(
        k=k,
        hits=hits,
        precision=hits / k,
        recall=hits / total if total else None,
        cutoff=score,
        share=share,
    )


def paired_interval(rows, strategies, draws=2000):
    """Resample whole tasks, keeping both detector scores on every run."""
    units = defaultdict(list)
    for i, r in enumerate(rows):
        units[r["task"]].append(i)
    keys = sorted(units)

    # Cache scores by task, so bootstrap replicates need no additional training.
    def pack(scores):
        order = sorted(set(scores), reverse=True)
        rank = {v: i for i, v in enumerate(order)}
        by_task = []
        for key in keys:
            bins = defaultdict(Counter)
            for i in units[key]:
                bins[rank[scores[i]]][rows[i]["failed"]] += 1
            by_task.append([(j, c.total(), c[True]) for j, c in bins.items()])
        return len(order), by_task

    methods = [pack(s) for s in strategies]

    def replicate(method, counts):
        n, by_task = method
        totals = [0] * n
        bad = [0] * n
        for task, mult in counts.items():
            for j, size, hits in by_task[task]:
                totals[j] += size * mult
                bad[j] += hits * mult
        return auc(zip(range(n), totals, bad, strict=True))

    rng = random.Random(42)
    diffs = []
    for _ in range(draws):
        counts = Counter(rng.choices(range(len(keys)), k=len(keys)))
        a, b = (replicate(m, counts) for m in methods)
        if a is not None and b is not None:
            diffs.append(a - b)
    if not diffs:
        raise ValueError("No two-class replicates")
    diffs.sort()
    return dict(
        low=diffs[int(0.025 * len(diffs))],
        high=diffs[int(0.975 * len(diffs))],
        draws=len(diffs),
    )
