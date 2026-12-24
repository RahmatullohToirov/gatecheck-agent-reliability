"""Export one record per unique observation and score custom failure detectors."""

import argparse
import json
from collections import Counter
from pathlib import Path

from .catalog import ROOT, digest, dump, lines, routes
from .detector import monitor
from .report import verified


def fingerprint(view):
    """Only information available at detection time may affect the ID."""
    return digest(json.dumps(view, sort_keys=True, separators=(",", ":")))


def samples(timing=False):
    if timing:
        from .clockwork import traces

        return traces()
    return verified([r for r in routes() if r["split"] == "test"], "test")


def blind(examples):
    views = {}
    for row in examples:
        view = row["visible"]
        views[fingerprint(view)] = view
    for key, view in sorted(views.items()):
        yield {"id": key, "visible": view}


def baseline(observations):
    for row in observations:
        if fingerprint(row["visible"]) != row["id"]:
            raise ValueError("Input was modified")
        verdict, step = monitor(row["visible"], respect_time=True)
        yield {"id": row["id"], "prediction": verdict, "step": step}


def score(examples, predictions):
    bank = {}
    for row in predictions:
        key = row["id"]
        label = row["prediction"]
        step = row.get("step")
        if key in bank or label not in ("pass", "fail", "unknown"):
            raise ValueError("Duplicate or invalid prediction")
        if step is not None and (type(step) is not int or step < 1 or label != "fail"):
            raise ValueError("Provide a positive integer step only for a failure")
        bank[key] = (label, step)
    seen = set()
    summary = Counter()
    for example in examples:
        view = example["visible"]
        key = fingerprint(view)
        if key not in bank:
            raise ValueError("Missing prediction")
        seen.add(key)
        label, step = bank[key]
        if step is not None and step > len(view["events"]):
            raise ValueError("Step outside trace")
        actual = example["goal"]
        summary["total"] += 1
        summary["failures"] += int(not actual["ok"])
        if label == "unknown":
            continue
        summary["decided"] += 1
        if (label == "pass") == actual["ok"]:
            summary["correct"] += 1
        if step is not None and step == actual["step"]:
            summary["located"] += 1
    if not seen or seen != bank.keys():
        raise ValueError("No examples or extra predictions")
    n = summary["decided"]
    return dict(
        observations=len(seen),
        traces=summary["total"],
        decided=n,
        correct=summary["correct"],
        coverage=n / summary["total"],
        accuracy=summary["correct"] / n if n else None,
        failures=summary["failures"],
        localized=summary["located"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--timing",
        action="store_true",
        help="Use the timing suite and its own output directory",
    )
    actions = parser.add_subparsers(dest="action", required=True)
    export = actions.add_parser(
        "export", help="Remove evaluator-only information and collapse duplicates"
    )
    export.add_argument("--output", type=Path)
    predict = actions.add_parser("predict", help="Apply the reference trace monitor")
    predict.add_argument("input", type=Path)
    predict.add_argument("--output", type=Path)
    evaluate = actions.add_parser(
        "score", help="Evaluate one prediction per observation"
    )
    evaluate.add_argument("input", type=Path)
    args = parser.parse_args()
    folder = ROOT / "reproduced"
    if args.timing:
        folder = folder / "timing"
    if args.action == "export":
        dump(blind(samples(args.timing)), args.output or folder / "observations.jsonl")
    elif args.action == "predict":
        args.output = args.output or folder / "predictions.jsonl"
        if args.input.resolve() == args.output.resolve():
            parser.error("Use a different output path")
        dump(baseline(lines(args.input)), args.output)
    else:
        print(json.dumps(score(samples(args.timing), lines(args.input)), indent=2))
