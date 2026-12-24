"""Reconstruct the 14 additional telecom conditions from the pinned τ² release."""

import argparse
import itertools
import json
from pathlib import Path

from . import tau
from .catalog import DATA, ROOT, dump, lines

FOLDER = DATA / "coordination"
MODELS = (tau.USER, "o4-mini-2025-04-16")
AGENTS = tuple(tau.AGENTS[m] for m in MODELS)
POLICIES = ("standard", "workflow")
CONTROLS = ("shared", "solo")
PLANS = ("none", "oracle")
AXES = ("agent", "control", "plan", "policy")
CONDITIONS = tuple(itertools.product(AGENTS, CONTROLS, PLANS, POLICIES))
TRIALS = range(4)


def condition(row):
    return tuple(row[k] for k in AXES)


def references(baseline):
    return [
        dict(r, control="shared", plan="none", policy="standard")
        for r in baseline
        if r["domain"] == "telecom" and r["agent"] in AGENTS
    ]


def combine(baseline, extra):
    """Use the existing reference rows once. Every other cell must be new."""
    original = references(baseline)
    tasks = {r["task"] for r in original}
    if len(tasks) != tau.DOMAINS["telecom"] or len(original) != len(tasks) * 8:
        raise ValueError("Incomplete reference set")
    expected = set(itertools.product(CONDITIONS, tasks, TRIALS))
    for r in itertools.chain(original, extra):
        tau.validate_run({k: v for k, v in r.items() if k not in AXES[1:]})
        key = (condition(r), r["task"], r["trial"])
        if r["domain"] != "telecom" or key not in expected:
            raise ValueError("Duplicate or unexpected telecom run")
        expected.remove(key)
    if expected:
        raise ValueError("Missing telecom runs")
    return sorted(original + extra, key=lambda r: (condition(r), r["task"], r["trial"]))


def load(baseline=None, path=FOLDER / "runs.jsonl"):
    return combine(tau.load() if baseline is None else baseline, list(lines(path)))


def config(agent, control, plan, policy):
    domain = "telecom" + ("-workflow" if policy == "workflow" else "")
    variant = {
        ("shared", "none"): "default",
        ("shared", "oracle"): "op",
        ("solo", "none"): "no-user",
        ("solo", "oracle"): "no-user-op",
    }[control, plan]
    implementation = (
        "llm_agent"
        + ("_solo" if control == "solo" else "")
        + ("_gt" if plan == "oracle" else "")
    )
    model = MODELS[AGENTS.index(agent)]
    name = f"{model}_{domain}_{variant}_{tau.USER}_4trials.json"
    return name, model, domain, implementation


def build(source, output, download=False):
    manifest = {}
    for folder in (tau.FOLDER, FOLDER):
        manifest.update(
            json.loads((folder / "sources.json").read_text(encoding="utf-8"))
        )
    tasks = {}
    reference_seeds = None
    original, extra = [], []
    for cell in CONDITIONS:
        _, control, plan, policy = cell
        name, model, environment, impl = config(*cell)
        new = cell[1:] != ("shared", "none", "standard")
        data = tau.read_source(source, name, manifest[name], download)
        meta = data["info"]
        if meta["agent_info"]["implementation"] != impl or meta["user_info"][
            "implementation"
        ] != ("dummy_user" if control == "solo" else "user_simulator"):
            raise ValueError("Wrong agent or user implementation")
        seeds = {(s["task_id"], s["trial"]): s["seed"] for s in data["simulations"]}
        if reference_seeds is None:
            reference_seeds = seeds
        if seeds != reference_seeds:
            raise ValueError("Trial seeds differ across conditions")
        for row in tau.project(data, model, "telecom", tasks, environment=environment):
            if new:
                extra.append(dict(row, control=control, plan=plan, policy=policy))
            else:
                original.append(row)

    def ordered(rows):
        return sorted(
            references(rows), key=lambda r: (r["agent"], r["task"], r["trial"])
        )

    if ordered(original) != ordered(tau.load()):
        raise ValueError("Reference cells disagree with published panel")
    combine(original, extra)
    dump(extra, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / ".sources/tau")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--download", action="store_true", help="Fetch missing pinned upstream results"
    )
    mode.add_argument(
        "--export",
        action="store_true",
        help="Combine the committed projections offline, including both reference cells",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    folder = ROOT / "reproduced/coordination"
    if args.export:
        dump(load(), args.output or folder / "panel.jsonl")
    else:
        build(args.source, args.output or folder / "runs.jsonl", args.download)
