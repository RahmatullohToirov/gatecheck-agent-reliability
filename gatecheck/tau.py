"""Rebuild a minimal event projection of the June 2025 τ²-bench baseline files."""

import argparse
import hashlib
import json
import re
import urllib.request
import urllib.error
from collections import defaultdict
from pathlib import Path

from .catalog import DATA, ROOT, digest, dump, lines

SOURCE = "https://raw.githubusercontent.com/sierra-research/tau2-bench/37199f36924c8896f5e048360691f8476cd89ba1/data/tau2/results/final/"
FOLDER = DATA / "tau"
DOMAINS = {"airline": 50, "retail": 114, "telecom": 114}
AGENTS = {
    "claude-3-7-sonnet-20250219": "Claude 3.7 Sonnet",
    "gpt-4.1-2025-04-14": "GPT-4.1",
    "gpt-4.1-mini-2025-04-14": "GPT-4.1 mini",
    "o4-mini-2025-04-16": "o4-mini",
}
USER = "gpt-4.1-2025-04-14"


def filename(agent, domain):
    split = "base" if agent == "gpt-4.1-mini-2025-04-14" else "default"
    return f"{agent}_{domain}_{split}_{USER}_4trials.json"


def turns(messages):
    """Keep assistant calls and returned status. No content, arguments or user calls leave this function."""
    out = []
    pending = {}
    seen = set()
    for m in messages:
        if m["role"] == "tool":
            if m["requestor"] == "user":
                continue
            if (
                m["requestor"] != "assistant"
                or m["id"] not in pending
                or type(m["error"]) is not bool
            ):
                raise ValueError("Unmatched or invalid assistant tool result")
            pending.pop(m["id"])["status"] = "error" if m["error"] else "ok"
            continue
        if pending:
            raise ValueError("Tool result missing before the next turn")
        if m["role"] == "user":
            continue
        if m["role"] != "assistant":
            raise ValueError("Unexpected message role")
        calls = []
        for call in m.get("tool_calls") or ():
            name = call["name"]
            if (
                not re.fullmatch("[a-z_]+", name)
                or call["requestor"] != "assistant"
                or call["id"] in pending
            ):
                raise ValueError("Invalid tool call")
            key = (
                name,
                json.dumps(call["arguments"], sort_keys=True, separators=(",", ":")),
            )
            entry = dict(tool=name, status="unreturned", repeat=key in seen)
            seen.add(key)
            pending[call["id"]] = entry
            calls.append(entry)
        out.append(calls)
    return out


def project(data, agent, domain, tasks):
    meta = data["info"]
    if (
        meta["agent_info"]["llm"] != agent
        or meta["environment_info"]["domain_name"] != domain
        or meta["num_trials"] != 4
        or meta["user_info"]["llm"] != USER
    ):
        raise ValueError("Unexpected benchmark configuration")
    ids = set()
    for task in data["tasks"]:
        key = digest(domain + "/" + task["id"])[:16]
        check = digest(json.dumps(task, sort_keys=True))
        if tasks.setdefault((domain, key), check) != check or key in ids:
            raise ValueError("Inconsistent task definitions")
        ids.add(key)
    if len(ids) != DOMAINS[domain]:
        raise ValueError("Unexpected task count")
    for sample in data["simulations"]:
        key = digest(domain + "/" + sample["task_id"])[:16]
        reward = sample["reward_info"]["reward"]
        if key not in ids or type(reward) not in (float, int) or reward not in (0, 1):
            raise ValueError("Unknown task or nonbinary reward")
        sequence = turns(sample["messages"])
        if not sequence:
            raise ValueError("Empty trace")
        yield dict(
            domain=domain,
            task=key,
            agent=AGENTS[agent],
            trial=sample["trial"],
            turns=sequence,
            failed=reward == 0,
        )


def validate(rows):
    expected = set((label, i) for label in AGENTS.values() for i in range(4))
    if len(rows) != sum(DOMAINS.values()) * len(expected):
        raise ValueError("Unexpected number of runs")
    panel = defaultdict(set)
    for row in rows:
        if (
            set(row) != {"domain", "task", "agent", "trial", "turns", "failed"}
            or type(row["failed"]) is not bool
        ):
            raise ValueError("Unexpected run fields")
        if (
            not re.fullmatch("[0-9a-f]{16}", row["task"])
            or type(row["trial"]) is not int
            or not row["turns"]
        ):
            raise ValueError("Invalid run identifier or turns")
        panel[row["domain"], row["task"]].add((row["agent"], row["trial"]))
        for turn in row["turns"]:
            if type(turn) is not list:
                raise ValueError("Invalid turn")
            for c in turn:
                if (
                    set(c) != {"tool", "status", "repeat"}
                    or not re.fullmatch("[a-z_]+", c["tool"])
                    or c["status"] not in ("ok", "error", "unreturned")
                    or type(c["repeat"]) is not bool
                ):
                    raise ValueError("Unexpected event fields")
    if any(v != expected for v in panel.values()) or any(
        sum(k[0] == d for k in panel) != n for d, n in DOMAINS.items()
    ):
        raise ValueError("Incorrect agent, trial or task coverage")


def load(path=FOLDER / "runs.jsonl"):
    rows = list(lines(path))
    validate(rows)
    return rows


def build(source, output, download=False):
    manifest = json.loads((FOLDER / "sources.json").read_text(encoding="utf-8"))
    rows = []
    tasks = {}
    for domain in DOMAINS:
        for agent in AGENTS:
            name = filename(agent, domain)
            path = source / name
            expected = manifest[name]
            if not path.exists() and download:
                print(f"Fetching {name}", flush=True)
                try:
                    with urllib.request.urlopen(SOURCE + name, timeout=90) as response:
                        payload = response.read()
                except (TimeoutError, urllib.error.URLError):
                    request = urllib.request.Request(
                        "https://api.github.com/repos/sierra-research/tau2-bench/git/blobs/"
                        + expected["blob"],
                        headers={"Accept": "application/vnd.github.raw+json"},
                    )
                    with urllib.request.urlopen(request, timeout=180) as response:
                        payload = response.read()
            else:
                payload = path.read_bytes()
            if (
                len(payload) != expected["bytes"]
                or hashlib.sha256(payload).hexdigest() != expected["sha256"]
            ):
                raise ValueError(f"Source checksum mismatch for {name}")
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(payload)
            data = json.loads(payload)
            if data["info"]["git_commit"] != expected["evaluator"]:
                raise ValueError("Unexpected evaluator revision")
            rows.extend(project(data, agent, domain, tasks))
    validate(rows)
    rows.sort(key=lambda r: (r["domain"], r["task"], r["agent"], r["trial"]))
    dump(rows, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / ".sources/tau")
    parser.add_argument("--download", action="store_true")
    parser.add_argument(
        "--output", type=Path, default=ROOT / "reproduced/tau/runs.jsonl"
    )
    args = parser.parse_args()
    build(args.source, args.output, args.download)
