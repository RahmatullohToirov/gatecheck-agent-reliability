import math
import unittest

from gatecheck.catalog import DATA, lines, routes
from gatecheck.challenge import baseline, blind, fingerprint, score
from gatecheck.detector import benchmark, ceiling, fit, monitor
from gatecheck.analysis import sensitivity
from gatecheck.simulator import simulate, traces


class DetectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(lines(DATA / "traces/test.jsonl"))
        cls.train = list(lines(DATA / "traces/train.jsonl"))

    def test_ceiling(self):
        bound = ceiling(self.rows)
        self.assertEqual(
            bound,
            {
                "total": 5120,
                "groups": 4224,
                "ambiguous_groups": 768,
                "ambiguous_rows": 1536,
                "best_correct": 4352,
            },
        )

    def test_count_assisted_localization(self):
        for row in self.rows:
            actual = row["goal"]
            self.assertEqual(
                monitor(row["visible"], len(row["ledger"])),
                ("pass" if actual["ok"] else "fail", actual["step"]),
            )

    def test_unknown_matches_exactly_conflicting_groups(self):
        labels = {}
        for row in self.rows:
            labels.setdefault(fingerprint(row["visible"]), set()).add(row["goal"]["ok"])
        for row in self.rows:
            decision, step = monitor(row["visible"])
            self.assertEqual(
                decision == "unknown", len(labels[fingerprint(row["visible"])]) == 2
            )
            if decision != "unknown":
                self.assertEqual(decision == "pass", row["goal"]["ok"])
                self.assertEqual(step, row["goal"]["step"])

    def test_no_training_on_holdout(self):
        with self.assertRaises(ValueError):
            fit(self.rows)
        with self.assertRaises(ValueError):
            fit([])

    def test_learner_is_order_independent(self):
        self.assertEqual(fit(self.train), fit(reversed(self.train)))

    def test_prior_ceiling_follows_actual_observations(self):
        r = routes()[0]
        weights = benchmark(self.train, self.rows)[1]
        for action, expected in [("check", 1.0), ("fresh", 0.5)]:
            cases = [simulate(r, action, w) for w in ("before", "after")]
            self.assertEqual(sensitivity(cases, weights)[5]["bound"], expected)
            with self.assertRaises(ValueError):
                sensitivity(cases[:1], weights)

    def test_metrics_and_counterfactual_priors(self):
        metrics, weights = benchmark(self.train, self.rows)
        self.assertAlmostEqual(metrics["Logistic regression"]["accuracy"], 0.85)
        self.assertEqual(metrics["Trace monitor"]["coverage"], 0.7)
        self.assertEqual(metrics["Monitor + count"]["localized"], 2560)
        for point in sensitivity(self.rows, weights):
            p = point["p"]
            self.assertAlmostEqual(point["accuracy"], 1 - 0.75 * p)
            self.assertLessEqual(point["accuracy"], point["bound"] + 1e-8)
            self.assertTrue(math.isclose(point["bound"], 1 - 0.75 * min(p, 1 - p)))


class ChallengeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(traces(routes()[:2]))
        cls.views = list(blind(cls.rows))
        cls.guesses = list(baseline(cls.views))

    def test_blind_deduplication(self):
        self.assertEqual(len(self.views), 33)
        self.assertEqual(self.views, list(blind(reversed(self.rows))))
        for x in self.views:
            self.assertEqual(x.keys(), {"id", "visible"})

    def test_mixed_pair_requires_one_prediction(self):
        twins = [simulate(routes()[0], "claim", w) for w in ("before", "after")]
        obs = list(blind(twins))
        self.assertEqual(len(obs), 1)
        for label in ("pass", "fail"):
            result = score(twins, [{"id": obs[0]["id"], "prediction": label}])
            self.assertEqual(result["accuracy"], 0.5)
        self.assertIsNone(score(twins, baseline(obs))["accuracy"])

    def test_expected_metrics(self):
        summary = score(self.rows, self.guesses)
        self.assertEqual(summary["traces"], 40)
        self.assertEqual(summary["decided"], 28)
        self.assertEqual(summary["localized"], 14)
        self.assertEqual(summary["accuracy"], 1)

    def test_bad_predictions(self):
        first, *tail = self.guesses
        for bad in [
            tail,
            self.guesses + [first],
            self.guesses + [dict(first, id="other")],
            [dict(first, prediction="invalid"), *tail],
            [dict(first, prediction="fail", step=100), *tail],
            [dict(first, prediction="pass", step=1), *tail],
            [dict(first, prediction="fail", step=True), *tail],
        ]:
            with self.assertRaises(ValueError):
                score(self.rows, bad)

    def test_tampered_observation(self):
        with self.assertRaises(ValueError):
            list(baseline([dict(self.views[0], id="incorrect")]))
