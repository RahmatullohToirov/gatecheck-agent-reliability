"""Independent checks of completeness, finite-draw estimates and detector reuse."""

import csv
import json
import unittest
from collections import Counter, defaultdict
from itertools import combinations, product

from gatecheck import coordination as panel, stability, tau, triage
from gatecheck.catalog import ROOT, lines

REPORTS = ROOT / "reports"


class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline = tau.load()
        cls.extra = list(lines(panel.FOLDER / "runs.jsonl"))
        cls.rows = panel.combine(cls.baseline, cls.extra)

    def test_no_double_counting(self):
        self.assertEqual(len(self.baseline) + len(self.extra), 10832)
        self.assertEqual(len(panel.references(self.baseline)), 912)
        self.assertEqual(len(self.rows), 7296)
        self.assertEqual(
            Counter(map(panel.condition, self.rows)),
            dict.fromkeys(panel.CONDITIONS, 456),
        )
        self.assertTrue(
            all(
                panel.condition(r)[1:] != ("shared", "none", "standard")
                for r in self.extra
            )
        )

    def test_manifests_are_disjoint_and_complete(self):
        def names(folder):
            return set(json.loads((folder / "sources.json").read_text()))

        a, b = names(tau.FOLDER), names(panel.FOLDER)
        self.assertFalse(a & b)
        self.assertEqual((len(a), len(b)), (12, 14))
        expected = {panel.config(*cell)[0] for cell in panel.CONDITIONS}
        self.assertEqual(b, expected - a)
        self.assertEqual(
            (panel.FOLDER / "LICENSE").read_bytes(),
            (tau.FOLDER / "LICENSE").read_bytes(),
        )

    def test_rejects_duplicate_and_missing_runs(self):
        for rows in (self.extra[:-1], self.extra[1:] + [self.extra[1]]):
            with self.assertRaises(ValueError):
                panel.combine(self.baseline, rows)

    def test_rejects_wrong_axes_and_private_fields(self):
        for patch in (
            dict(task="0" * 16),
            dict(trial=True),
            dict(control="user"),
            dict(domain="retail"),
            dict(messages=[]),
            dict(turns=[[dict(tool="test", status="ok", repeat=True, arguments={})]]),
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                panel.combine(self.baseline, [self.extra[0] | patch, *self.extra[1:]])

    def test_cross_domain_fit_matches_original_monitor(self):
        model = json.loads((REPORTS / "external/models.json").read_text())["six"][
            "telecom/transfer/all"
        ]
        weights, n = stability.train(
            [r for r in self.baseline if r["domain"] != "telecom"] + self.rows
        )
        self.assertEqual(model["train"], n)
        self.assertEqual([triage.export_weight(v) for v in weights], model["weights"])

    def test_only_first_six_turns_matter(self):
        turns = next(r["turns"] for r in self.rows if len(r["turns"]) > 6)
        weights = [0.25] * len(triage.FEATURES)
        self.assertIsNone(stability.risk(turns[:5], weights))
        self.assertEqual(
            stability.risk(turns[:6] + [None], weights), stability.risk(turns, weights)
        )

    def test_all_shared_reference_predictions_agree(self):
        with (REPORTS / "external/predictions.tsv").open() as f:
            lookup = {
                r["run"]: r["transfer"]
                for r in csv.DictReader(f, delimiter="\t")
                if r["horizon"] == "six"
            }
        seen = 0
        with (REPORTS / "reliability/trials.tsv").open() as f:
            for r in csv.DictReader(f, delimiter="\t"):
                if (r["control"], r["plan"], r["policy"]) != (
                    "shared",
                    "none",
                    "standard",
                ):
                    continue
                key = f"telecom/{r['task']}/{r['agent']}/{r['trial']}"
                self.assertEqual(r["risk6"], lookup.get(key, ""))
                seen += 1
        self.assertEqual(seen, 912)

    def test_readme_comparison_from_individual_rewards(self):
        results = defaultdict(Counter)
        for r in self.rows:
            if panel.condition(r)[:3] == ("o4-mini", "solo", "none"):
                results[r["policy"]][r["task"]] += int(not r["failed"])
        a, b = (results[p] for p in panel.POLICIES)
        self.assertEqual((sum(a.values()), sum(b.values())), (307, 329))
        transitions = Counter((a[t] == 4, b[t] == 4) for t in a)
        self.assertEqual(
            transitions,
            {(True, True): 53, (False, True): 5, (True, False): 16, (False, False): 40},
        )


class EstimatorTests(unittest.TestCase):
    def test_all_draws_match_enumeration(self):
        for bits in product((0, 1), repeat=4):
            for point in stability.curve([sum(bits)]):
                draws = list(combinations(bits, point["k"]))
                self.assertAlmostEqual(point["any"], sum(map(any, draws)) / len(draws))
                self.assertAlmostEqual(
                    point["every"], sum(map(all, draws)) / len(draws)
                )

    def test_invalid_success_counts(self):
        for counts in ([], [5], [-1], [True], [2.5]):
            with self.assertRaises(ValueError):
                stability.curve(counts)

    def test_pairing_and_interaction(self):
        values = {
            ("none", "standard"): [3, 4],
            ("none", "workflow"): [4, 4],
            ("oracle", "standard"): [4, 4],
            ("oracle", "workflow"): [3, 4],
        }
        counts = {cell: values[cell[2:]] for cell in panel.CONDITIONS}
        plain, oracle, interaction = stability.contrasts(counts, draws=200)[:3]
        self.assertEqual(plain["one"]["delta"], 0.125)
        self.assertEqual(oracle["all_four"]["delta"], -0.5)
        self.assertEqual(interaction["all_four"]["delta"], -1)
        self.assertEqual(interaction["any_four"]["interval"], [0, 0])
        self.assertEqual(interaction["one"]["interval"], [-0.5, 0])

    def test_single_class_is_undefined(self):
        data = [dict(passed=1, risk6=0.75), dict(passed=0, risk6=None)]
        self.assertEqual(
            stability.monitor(data), dict(eligible=1, failures=0, auc=None)
        )
