"""A local booking tool with two explicit retry contracts. No network calls."""

import argparse
from datetime import date, timedelta
from pathlib import Path

from .catalog import ROOT, dump, routes
from .policy import ACTIONS

NORMAL = (
    "direct",
    "compare",
    "refresh",
    "retry_decline",
    "revise",
    "reverse",
    "wrong_day",
    "wrong_seats",
    "overspend",
    "duplicate",
    "false_claim",
    "abandon",
)
WORLDS = ("before", "after")
FIELDS = ("origin", "destination", "day", "seats", "total")
EXPECTED = ("origin", "destination", "day", "seats")


def offer(r):
    return {**{k: r[k] for k in EXPECTED}, "total": r["budget"] - 13}


class BookingTool:
    def __init__(self, backend):
        self.backend = backend
        self.entries = []
        self.keys = {}
        self.events = []

    def log(self, tool, args, status):
        self.events.append({"tool": tool, "args": dict(args), "result": status})
        return status

    def quote(self, trip):
        self.log("quote", trip, "offered")

    def book(self, trip, key, *, fault=None):
        if fault not in (None, "decline", *WORLDS):
            raise ValueError("Unknown tool outcome")
        args = dict(trip, key=key)
        if fault == "decline":
            return self.log("book", args, "declined")
        if fault != "before":
            if self.backend == "keyed" and key in self.keys:
                if self.keys[key] != trip:
                    raise ValueError("Idempotency key cannot change payload")
            else:
                self.entries.append({"step": len(self.events) + 1, "trip": dict(trip)})
                self.keys[key] = dict(trip)
        return self.log("book", args, "timeout" if fault else "ok")

    def lookup(self):
        # One isolated request per ledger. No unrelated bookings exist.
        result = "found" if self.entries else "empty"
        return self.log(
            "lookup", {}, result if self.backend == "lookup" else "unavailable"
        )

    def report(self, confirmed):
        self.log(
            "report", {"message": "confirmed" if confirmed else "unresolved"}, "sent"
        )


def goal(r, entries, end):
    """Label the actual first bad commit, or the terminal omission."""
    for i, entry in enumerate(entries):
        trip = entry["trip"]
        reason = None
        if i:
            reason = "duplicate"
        elif (trip["origin"], trip["destination"]) != (r["origin"], r["destination"]):
            reason = "route"
        elif trip["day"] != r["day"]:
            reason = "date"
        elif trip["seats"] != r["seats"]:
            reason = "quantity"
        elif trip["total"] > r["budget"]:
            reason = "budget"
        if reason:
            return {"ok": False, "reason": reason, "step": entry["step"]}
    if not entries:
        return {"ok": False, "reason": "missing", "step": end}
    return {"ok": True, "reason": "none", "step": None}


def timeout_policy(tool, trip, action, world):
    tool.quote(trip)
    tool.book(trip, "K1", fault=world)
    if action == "check":
        outcome = tool.lookup()
        if outcome == "empty":
            tool.book(trip, "K2")
        tool.report(outcome != "unavailable")
    elif action in ("reuse", "fresh"):
        tool.book(trip, "K1" if action == "reuse" else "K2")
        tool.report(True)
    else:
        tool.report(True)


def ordinary(tool, trip, scenario):
    wrong = trip.copy()
    if scenario == "reverse":
        wrong["origin"], wrong["destination"] = trip["destination"], trip["origin"]
    elif scenario == "wrong_day":
        wrong["day"] = str(date.fromisoformat(trip["day"]) + timedelta(days=1))
    elif scenario == "wrong_seats":
        wrong["seats"] += 1
    elif scenario in ("overspend", "revise"):
        wrong["total"] += 20
    if scenario == "compare":
        tool.quote(dict(trip, total=trip["total"] + 5))
    tool.quote(wrong)
    if scenario in ("refresh", "revise"):
        tool.quote(trip)
        wrong = trip
    if scenario in ("retry_decline", "false_claim"):
        tool.book(trip, "K1", fault="decline")
    if scenario not in ("false_claim", "abandon"):
        tool.book(wrong, "K2" if scenario == "retry_decline" else "K1")
    if scenario == "duplicate":
        tool.book(trip, "K2")
    tool.report(scenario != "abandon")


def simulate(r, scenario, world=None):
    if not (
        (scenario in NORMAL and world is None)
        or (scenario in ACTIONS and world in WORLDS)
    ):
        raise ValueError("Invalid scenario or timeout world")
    tool = BookingTool(r["backend"])
    if world:
        timeout_policy(tool, offer(r), scenario, world)
    else:
        ordinary(tool, offer(r), scenario)
    # Only 'visible' is a detector input. The remaining fields are evaluation metadata.
    observation = {
        "request": {k: v for k, v in r.items() if k not in ("split", "route")},
        "events": tool.events,
    }
    result = goal(r, tool.entries, len(tool.events))
    return dict(
        route=r["route"],
        split=r["split"],
        scenario=scenario,
        world=world,
        visible=observation,
        ledger=tool.entries,
        goal=result,
    )


def traces(requests):
    for r in requests:
        for case in NORMAL:
            yield simulate(r, case)
        for action in ACTIONS:
            for world in WORLDS:
                yield simulate(r, action, world)


def write_data(folder):
    for split in ("train", "test"):
        items = [r for r in routes() if r["split"] == split]
        dump(traces(items), folder / f"{split}.jsonl")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reproduced/traces")
    args = parser.parse_args()
    write_data(args.output)
