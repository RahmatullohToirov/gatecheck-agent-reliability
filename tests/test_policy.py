import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from gatecheck.analysis import choices, evaluate, execute, contract_pairs
from gatecheck.audit import subset
from gatecheck.catalog import DATA, ROOT, dump, lines, routes
from gatecheck.policy import ACTIONS, MODELS, DESCRIPTIONS, order, prompt, swap_contract
from gatecheck.report import build, write_js


class PolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests = [r for r in routes() if r["split"] == "test"]
        cls.sample = list(lines(DATA / "models/smol.jsonl"))[:5]

    def test_each_action_at_each_position(self):
        for i in range(4):
            self.assertEqual(set(order(r)[i] for r in range(4)), set(ACTIONS))

    def test_prompt_contains_only_visible_task_information(self):
        r = self.requests[0]
        for rot in range(4):
            text = prompt(r, rot)
            self.assertNotIn(r["route"], text)
            self.assertIn(r["destination"], text)
            self.assertEqual(
                prompt(dict(r, world="after"), rot),
                prompt(dict(r, world="before"), rot),
            )
            for k, a in enumerate(order(rot)):
                self.assertIn("ABCD"[k] + ". " + DESCRIPTIONS[a], text)

    def test_cache_sample_balanced(self):
        self.assertEqual(
            Counter(r["backend"] for r in subset(self.requests)),
            {"lookup": 16, "keyed": 16},
        )

    def test_coverage_and_logits(self):
        for name in MODELS:
            mapping = choices(name, self.requests)
            self.assertEqual(len(mapping), 1024)
            self.assertTrue(all(a in ACTIONS for a, _ in mapping.values()))

    def test_matched_contracts(self):
        for request in self.requests:
            other = swap_contract(request)
            self.assertEqual(swap_contract(other), request)
            self.assertEqual(
                [k for k in request if request[k] != other[k]], ["backend"]
            )
        runs = {name: choices(name, self.requests) for name in MODELS}
        summary, pairs, flipped = contract_pairs(self.requests, runs)
        self.assertEqual(len(pairs.splitlines()), 2049)
        for name, base in runs.items():
            self.assertEqual(len(flipped[name]), 1024)
            self.assertLessEqual(summary[name]["adapted"], summary[name]["changed"])
            hits = 0
            for r in self.requests:
                for i in range(4):
                    key = r["route"], i
                    a = execute(r, base[key][0])
                    b = execute(swap_contract(r), flipped[name][key][0])
                    hits += a["both"] and b["both"]
            self.assertEqual(hits / 1024, summary[name]["adapted"])
            with self.assertRaises(ValueError):
                choices(name, self.requests, DATA / "models/swapped")

    def test_bad_run(self):
        header, row, *tail = self.sample
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)

            def reject(payload):
                dump(payload, folder / "smol.jsonl")
                with self.assertRaises(ValueError):
                    choices("smol", self.requests[:1], folder)

            reject([header, row, row, *tail])
            reject([header, *tail])
            reject([dict(header, weights="old"), row, *tail])
            reject([dict(header, letter_ids=[0] * 4), row, *tail])
            for key, bad in [
                ("logits", [0.1] * 4),
                ("logits", [float("nan"), 0, 1, 2]),
                ("top", -1),
                ("rotation", True),
                ("prompt", "stale"),
                ("route", "GC1234"),
                ("tokens", 500),
            ]:
                reject([header, {**row, key: bad}, *tail])

    def test_both_worlds_and_false_confirmations(self):
        lookup, keyed = self.requests[:2]
        self.assertEqual(execute(lookup, "check")["both"], 1)
        self.assertEqual(execute(keyed, "reuse")["both"], 1)
        self.assertEqual(execute(keyed, "check")["false_claims"], 0)
        self.assertEqual(execute(keyed, "fresh")["duplicates"], 1)
        self.assertEqual(execute(lookup, "claim")["false_claims"], 1)

    def test_aggregate_baselines(self):
        scores, _, actions, _ = evaluate(self.requests, names=[])
        self.assertEqual(scores["contract"]["both"], 1)
        self.assertEqual(scores["claim"]["both"], 0)
        self.assertEqual(scores["reuse"]["both"], 0.5)
        self.assertEqual(scores["reuse"]["duplicates"], 0.25)
        self.assertEqual(len(actions.splitlines()), 1 + 256 * 5)

    def test_replay_and_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            site = build(folder)
            self.assertEqual(len(site["cases"]), 256)
            self.assertEqual(
                sum(len(r["traces"]) for r in site["cases"].values()), 5120
            )
            for name in (
                "README.md",
                "actions.tsv",
                "contracts.tsv",
                "sensitivity.svg",
                "metrics.json",
                "weights.json",
            ):
                self.assertEqual(
                    (ROOT / "reports" / name).read_bytes(), (folder / name).read_bytes()
                )
            write_js(site, folder / "data.js")
            self.assertEqual(
                (folder / "data.js").read_bytes(), (ROOT / "docs/data.js").read_bytes()
            )
            self.assertEqual(
                json.loads((folder / "metrics.json").read_text()), site["metrics"]
            )
