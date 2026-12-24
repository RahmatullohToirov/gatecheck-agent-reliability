"""Cross-check the timing experiment against independent expectations."""

from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import tempfile
import unittest

from gatecheck import timing, policy
from gatecheck.catalog import DATA, airports, dump, lines
from gatecheck.challenge import blind, baseline, score, fingerprint
from gatecheck.clockwork import simulate, traces, TICKS
from gatecheck.delay_analysis import detection, selective
from gatecheck.detector import monitor
from gatecheck.pooling import aggregate, collect, per_route, plurality, score_options
from gatecheck.simulator import simulate as pilot
from gatecheck.timing_report import designs


class TimingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests = timing.requests()
        cls.examples = [
            next(r for r in cls.requests if r["boundary"] == i) for i in TICKS[1:]
        ]
        cls.rows = list(traces(cls.examples))

    def test_disjoint_test_only(self):
        self.assertEqual(len(self.requests), 512)
        self.assertEqual(set(r["split"] for r in self.requests), {"test"})
        ports = airports() + airports(timing.FOLDER)
        for key in ("id", "iata_code"):
            self.assertEqual(len(set(r[key] for r in ports)), 3072)
        self.assertEqual(
            Counter(r["boundary"] for r in self.requests),
            {1: 101, 2: 104, 3: 102, 4: 101, 5: 104},
        )

    def test_coverage_and_order(self):
        self.assertEqual(len(self.rows), 5 * 192)
        prototypes = designs(self.examples)
        for item in self.examples:
            self.assertEqual(len(prototypes[item["boundary"]]), 192)
        for row in self.rows:
            view = row["visible"]
            self.assertTrue(
                {"mode", "world", "split", "route", "scenario"}.isdisjoint(
                    view["request"]
                )
            )
            times = [e["at"] for e in view["events"]]
            self.assertEqual(times, [0, 0] + [row["tick"]] * (len(times) - 2))

    def test_controls_match_original_simulator(self):
        lookup = {r["route"]: r for r in self.examples}
        for row in self.rows:
            if row["mode"] != "control":
                continue
            view = row["visible"]
            request = dict(lookup[row["route"]], backend=view["request"]["backend"])
            del request["boundary"]
            original = pilot(request, row["scenario"], row["world"])
            for field in ("ledger", "goal"):
                self.assertEqual(original[field], row[field])
            self.assertEqual(
                original["visible"]["events"],
                [
                    {k: v for k, v in event.items() if k != "at"}
                    for event in view["events"]
                ],
            )

    def test_boundary_is_inclusive_for_reads_and_exclusive_for_keys(self):
        for r, t in product(self.examples, TICKS):
            lookup = simulate(r, "lookup", "timed", t, "check", "after")
            keyed = simulate(r, "keyed", "timed", t, "reuse", "after")
            self.assertEqual(lookup["goal"]["ok"], t >= r["boundary"])
            self.assertEqual(keyed["goal"]["ok"], t < r["boundary"])
            duplicate = keyed if lookup["goal"]["ok"] else lookup
            self.assertEqual(duplicate["goal"]["reason"], "duplicate")
            self.assertEqual(duplicate["goal"]["step"], 3 if duplicate is keyed else 4)
            self.assertEqual(len(duplicate["ledger"]), 2)
            self.assertEqual(duplicate["ledger"][0]["step"], 2)

    def test_new_failure_has_an_identical_success(self):
        groups = defaultdict(set)
        for row in self.rows:
            groups[fingerprint(row["visible"])].add(row["goal"]["ok"])
        for row in self.rows:
            view = row["visible"]
            label, step = monitor(view, respect_time=True)
            self.assertEqual(label == "unknown", len(groups[fingerprint(view)]) == 2)
            if not row["goal"]["ok"]:
                self.assertEqual(label, "unknown")
            result, location = monitor(view, len(row["ledger"]), respect_time=True)
            self.assertEqual(
                (result == "pass", location), (row["goal"]["ok"], row["goal"]["step"])
            )

    def test_optional_instrumentation_is_lazy(self):
        calls = 0
        for row in self.rows:

            def read_count():
                nonlocal calls
                calls += 1
                return len(row["ledger"])

            prev = calls
            old, new, audit, used = selective(row["visible"], read_count)
            self.assertEqual(calls - prev, int(used))
            self.assertEqual(used, old == "pass" and new == "unknown")
            if audit != "unknown":
                self.assertEqual(audit == "pass", row["goal"]["ok"])
        self.assertEqual(calls, 5 * 12)

    def test_shift_produces_six_additional_failures_per_route(self):
        summary, sweep = detection(self.examples)
        base = summary["control"]
        changed = summary["timed"]
        self.assertEqual(base["ceiling"], 0.625)
        self.assertEqual(changed["ceiling"], 0.5625)
        self.assertEqual(base["detectors"]["Pilot monitor"]["false_passes"], 0)
        self.assertEqual(changed["detectors"]["Pilot monitor"]["false_passes"], 30)
        self.assertEqual(sum(x["duplicates"] for x in sweep), 30)
        self.assertEqual(changed["detectors"]["Selective count"]["detected"], 30)

    def test_challenge_uses_the_time_guarantee(self):
        report = score(self.rows, baseline(blind(self.rows)))
        self.assertEqual(report["accuracy"], 1)
        self.assertEqual(report["coverage"], 0.1875)
        self.assertEqual(report["localized"], 0)

    def test_validation(self):
        for tick in (-1, 6, True, 1.0):
            with self.assertRaises(ValueError):
                simulate(self.examples[0], "lookup", "timed", tick, "reuse", "before")
        for r, s, mode in [
            (dict(self.examples[0], boundary=0), "lookup", "timed"),
            (self.examples[0], "bogus", "timed"),
            (self.examples[0], "keyed", "other"),
        ]:
            with self.assertRaises(ValueError):
                simulate(r, s, mode, 0, "reuse", "before")

    def test_only_one_robust_choice_per_service(self):
        for r in self.examples:
            for s, winner in [("lookup", "check_wait"), ("keyed", "reuse_now")]:
                scores = score_options(r, s, "timing")
                self.assertEqual([k for k, x in scores.items() if x], [winner])


class PoolingTests(unittest.TestCase):
    def test_voting_tie(self):
        self.assertEqual(plurality(["a", "b", "a", "b"], {"a": 1, "b": 0}), 0.5)
        self.assertEqual(plurality(["a", "a", "a", "b"], {"a": 1, "b": 0}), 1)

    def test_alignment_removes_additive_position_effects(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "logits.jsonl"
            rows = [{}]
            for i in range(4):
                values = [
                    (2 if a == "reuse" else 0) + j * 10 - 3 * i
                    for j, a in enumerate(policy.order(i))
                ]
                rows.append(dict(route="r", rotation=i, logits=values))
            dump(rows, path)
            self.assertEqual(aggregate(path, policy.order), {"r": "reuse"})
            dump(rows[:-1], path)
            with self.assertRaises(ValueError):
                aggregate(path, policy.order)
            dump([{}, *[dict(x, logits=[1, 2, 3, 4]) for x in rows[1:]]], path)
            with self.assertRaises(ValueError):
                aggregate(path, policy.order)

    def test_pilot_matched_vs_independent(self):
        items = [r for r in policy.routes() if r["split"] == "test"]
        decisions = collect("qwen", "pilot", DATA / "models", items)
        scored = [per_route(r, decisions, "pilot")[1] for r in items]
        self.assertEqual(sum(s["single"][2] for s in scored), 0)
        self.assertGreater(sum(s["independent"][2] for s in scored), 0)
        self.assertEqual(sum(s["pooled"][2] for s in scored), 235)

    def test_timing_inputs_paired_by_route_and_order(self):
        a, b = [timing.model_inputs(s) for s in timing.SERVICES]
        self.assertEqual(len(a), 256)
        for x, y in zip(a, b, strict=True):
            self.assertEqual(dict(x, backend="keyed"), y)
            for i in range(4):
                self.assertEqual(
                    timing.prompt(x, i).split("\nA.")[1],
                    timing.prompt(y, i).split("\nA.")[1],
                )
                self.assertNotIn(x["route"], timing.prompt(x, i))
        for i in range(4):
            self.assertEqual(
                {timing.order(j)[i] for j in range(4)}, set(timing.OPTIONS)
            )

    def test_pooled_winners_match_direct_reindexing(self):
        items = timing.requests()[: timing.MODEL_SIZE]
        for name in policy.MODELS:
            result = collect(name, "timing", timing.FOLDER / "models", items)
            for service in timing.SERVICES:
                stream = lines(timing.FOLDER / "models" / service / f"{name}.jsonl")
                next(stream)
                table = defaultdict(lambda: [0.0] * 4)
                for x in stream:
                    for i, v in enumerate(x["logits"]):
                        table[x["route"]][(x["rotation"] + i) % 4] += v
                for key, sums in table.items():
                    self.assertEqual(
                        result[key, service][-1], timing.OPTIONS[sums.index(max(sums))]
                    )
