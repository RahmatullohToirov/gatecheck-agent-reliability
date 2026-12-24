"""Execute the timed scenarios. Timing affects service state, never the original goal."""

import argparse
from pathlib import Path

from .catalog import ROOT, dump
from .simulator import BookingTool, WORLDS, goal, offer, timeout_policy
from .policy import ACTIONS
from .timing import SERVICES, requests

TICKS = range(6)
MODES = ("control", "timed")


class TimedTool(BookingTool):
    """One timeout followed by a single recovery operation at the selected tick."""

    def __init__(self, backend, boundary, tick):
        super().__init__(backend)
        self.boundary = boundary
        self.tick = tick
        self.now = 0

    def log(self, tool, args, status):
        result = super().log(tool, args, status)
        self.events[-1]["at"] = self.now
        if status == "timeout":
            self.now = self.tick
            if (
                self.backend == "keyed"
                and self.boundary is not None
                and self.now >= self.boundary
            ):
                # Removing the deduplication key does not cancel the booking.
                self.keys.clear()
        return result

    def lookup(self):
        if self.backend == "lookup" and self.now < self.boundary:
            return self.log("lookup", {}, "empty")
        return super().lookup()


def simulate(r, service, mode, tick, action, world):
    if (
        service not in SERVICES
        or mode not in MODES
        or action not in ACTIONS
        or world not in WORLDS
    ):
        raise ValueError("Unknown service, mode, action or world")
    d = r["boundary"]
    if (
        type(tick) is not int
        or tick not in TICKS
        or type(d) is not int
        or d not in TICKS[1:]
    ):
        raise ValueError("Invalid clock setting")
    boundary = d if mode == "timed" else (0 if service == "lookup" else None)
    tool = TimedTool(service, boundary, tick)
    timeout_policy(tool, offer(r), action, world)
    request = {
        k: v for k, v in r.items() if k not in ("split", "route", "boundary", "backend")
    }
    request.update(backend=service, boundary=boundary)
    return dict(
        route=r["route"],
        split="test",
        mode=mode,
        tick=tick,
        scenario=action,
        world=world,
        visible=dict(request=request, events=tool.events),
        ledger=tool.entries,
        goal=goal(r, tool.entries, len(tool.events)),
    )


def traces(items=None):
    for r in requests() if items is None else items:
        for service in SERVICES:
            for mode in MODES:
                for tick in TICKS:
                    for action in ACTIONS:
                        for world in WORLDS:
                            yield simulate(r, service, mode, tick, action, world)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "reproduced/timing/traces.jsonl"
    )
    args = parser.parse_args()
    dump(traces(), args.output)
