"""Export a domain holdout, fit the reference model or score a custom ranking."""

import argparse
import json
import math
from pathlib import Path

from .catalog import ROOT, digest, dump, lines
from .tau import DOMAINS, load
from .triage import (
    HORIZONS,
    BUDGETS,
    features,
    fit,
    probability,
    auc,
    histogram,
    review,
)


def samples(rows, domain, window):
    """Remove metadata. Preserve training frequency and each test label for scoring only."""
    train = []
    held = {}
    labels = []
    for row in rows:
        if len(row["turns"]) < 6:
            continue
        turns = row["turns"][: HORIZONS[window]]
        if row["domain"] == domain:
            key = digest(json.dumps(turns, sort_keys=True, separators=(",", ":")))
            held[key] = turns
            labels.append((key, row["failed"]))
        else:
            train.append(dict(turns=turns, failed=row["failed"]))
    return train, [dict(id=k, turns=held[k]) for k in sorted(held)], labels


def baseline(train, test):
    weights = fit((features(r["turns"]), r["failed"]) for r in train)
    for item in test:
        yield dict(
            id=item["id"], risk=round(probability(weights, features(item["turns"])), 8)
        )


def score(labels, predicted):
    scores = {}
    for row in predicted:
        key, s = row["id"], row["risk"]
        if (
            key in scores
            or type(s) not in (int, float)
            or not math.isfinite(s)
            or not 0 <= s <= 1
        ):
            raise ValueError("Supply one finite risk in [0,1] per observation")
        scores[key] = s
    if not scores or set(scores) != {key for key, y in labels}:
        raise ValueError("Missing or unexpected IDs")
    blocks = histogram([scores[key] for key, _ in labels], [y for _, y in labels])
    return dict(
        observations=len(scores),
        runs=len(labels),
        failures=sum(y for _, y in labels),
        auroc=auc(blocks),
        budgets={k: review(blocks, k) for k in BUDGETS},
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["export", "predict", "score"])
    p.add_argument("--domain", choices=DOMAINS, default="airline")
    p.add_argument("--window", choices=HORIZONS, default="six")
    p.add_argument(
        "--predictions", type=Path, help="Custom predictions for the score command"
    )
    args = p.parse_args()
    folder = ROOT / "reproduced/review" / args.domain / args.window
    path = folder / "predictions.jsonl"
    train_path = folder / "train.jsonl"
    test_path = folder / "observations.jsonl"
    if args.action == "predict":
        dump(baseline(lines(train_path), lines(test_path)), path)
    else:
        train, test, labels = samples(load(), args.domain, args.window)
        if args.action == "export":
            dump(train, train_path)
            dump(test, test_path)
        else:
            print(json.dumps(score(labels, lines(args.predictions or path)), indent=2))


if __name__ == "__main__":
    main()
