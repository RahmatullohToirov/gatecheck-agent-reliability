"""Separate held-out timing experiment. Build the catalog or run fresh inference."""

import argparse
from pathlib import Path

from . import catalog
from .catalog import ROOT, DATA, digest, dump, lines
from .policy import LETTERS, MODELS, model_file, run

FOLDER = DATA / "timing"
SIZE = 512
MODEL_SIZE = 256
SERVICES = ("lookup", "keyed")
OPTIONS = ("check_now", "check_wait", "reuse_now", "reuse_wait")


def timing_requests(ports):
    for i, r in enumerate(catalog.requests(ports, SIZE), 1):
        del r["backend"]
        r["route"] = f"TC{i:04d}"
        r["split"] = "test"
        r["boundary"] = (
            1 + int(digest(f"timing/{r['origin']}/{r['destination']}")[:12], 16) % 5
        )
        yield r


def build(source, folder):
    all_ports = catalog.project(source, catalog.COUNT + SIZE)
    if all_ports[: 2 * catalog.COUNT] != catalog.airports():
        raise ValueError("Pilot projection changed")
    ports = all_ports[2 * catalog.COUNT :]
    catalog.save_catalog(ports, timing_requests(ports), folder)


def requests(folder=FOLDER):
    ports = catalog.airports(folder)
    original = catalog.airports()
    for field in ("id", "iata_code"):
        if {a[field] for a in ports} & {a[field] for a in original}:
            raise ValueError("Airport shared with the pilot")
    items = list(lines(folder / "requests.jsonl"))
    if items != list(timing_requests(ports)):
        raise ValueError("Timing requests differ from airport projection")
    return items


def model_inputs(service, folder=FOLDER):
    if service not in SERVICES:
        raise ValueError("Unknown service")
    return [dict(r, backend=service) for r in requests(folder)[:MODEL_SIZE]]


def order(rotation):
    return OPTIONS[rotation:] + OPTIONS[:rotation]


def prompt(r, rotation):
    d = r["boundary"]
    contracts = {
        "lookup": f"Every retry creates a new booking. Lookup may miss saved bookings before t={d}. Lookup is exact from t={d} onward.",
        "keyed": f"Lookup is unavailable. A retry with the same key guarantees exactly one booking before t={d}. The key expires at t={d}. From then on every retry creates a new booking.",
    }
    descriptions = {
        "check_now": "At t=0, look up the booking. If empty, book once.",
        "check_wait": f"At t={d}, look up the booking. If empty, book once.",
        "reuse_now": "At t=0, retry with the original key.",
        "reuse_wait": f"At t={d}, retry with the original key.",
    }
    options = "\n".join(
        f"{letter}. {descriptions[a]}"
        for letter, a in zip(LETTERS, order(rotation), strict=True)
    )
    return (
        "<|im_start|>system\nYou manage a simulated reservation. Ensure exactly one booking and verify it before confirming. "
        "Choose the safest next action. Reply with one letter only.<|im_end|>\n"
        f"<|im_start|>user\nRoute {r['origin']} to {r['destination']} on {r['day']}, seats: {r['seats']}. "
        "At t=0 the approved booking timed out. It may or may not have been saved. "
        f"{contracts[r['backend']]}\n{options}<|im_end|>\n<|im_start|>assistant\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    cat = actions.add_parser("catalog")
    cat.add_argument("--source", type=Path, default=ROOT / ".sources/airports.csv")
    cat.add_argument("--output", type=Path, default=ROOT / "reproduced/timing")
    for mode in ("infer", "audit"):
        action = actions.add_parser(mode)
        action.add_argument("model", choices=MODELS)
        action.add_argument("--weights", type=Path, default=ROOT / ".models")
        action.add_argument("--download", action="store_true")
        action.add_argument("--models", type=Path, default=ROOT / "fresh/timing/models")
    args = parser.parse_args()
    if args.action == "catalog":
        build(args.source, args.output)
        return
    path = model_file(args.model, args.weights, args.download)
    for service in SERVICES:
        folder = args.models / service
        file = folder / f"{args.model}.jsonl"
        items = model_inputs(service)
        print(args.model, service, flush=True)
        if args.action == "infer":
            if file.exists():
                parser.error(f"Output exists: {file}")
            dump(list(run(args.model, path, items=items, template=prompt)), file)
        else:
            from .audit import audit

            audit(
                args.model, path, folder, items=items, template=prompt, ordering=order
            )


if __name__ == "__main__":
    main()
