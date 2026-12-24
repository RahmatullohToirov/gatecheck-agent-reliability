import json
import math
import unittest
from collections import Counter
from itertools import product
from unittest.mock import patch

from gatecheck import tau, triage, external, review
from gatecheck.catalog import ROOT


def tool(name, kind="ok", repeat=False):
    return {"tool": name, "status": kind, "repeat": repeat}


class ProjectionTests(unittest.TestCase):
    def test_results_follow_id_and_user_calls_are_excluded(self):
        def request(key, name="lookup", owner="assistant"):
            return dict(
                id=key, name=name, arguments={"internal": "discard"}, requestor=owner
            )

        def result(key, error, owner="assistant"):
            return dict(
                role="tool", requestor=owner, id=key, error=error, content="discard"
            )

        messages = [
            dict(role="user", tool_calls=[request("a", owner="user")]),
            result("a", True, "user"),
            dict(role="assistant", tool_calls=[request("b"), request("c", "book")]),
            result("c", True),
            result("b", False),
            dict(role="assistant", content="discard"),
            dict(role="assistant", tool_calls=[request("d")]),
        ]
        data = tau.turns(messages)
        self.assertEqual(
            data,
            [
                [tool("lookup"), tool("book", "error")],
                [],
                [tool("lookup", "unreturned", True)],
            ],
        )
        self.assertNotIn("discard", json.dumps(data))

    def test_broken_call_join_rejected(self):
        with self.assertRaises(ValueError):
            tau.turns(
                [dict(role="tool", requestor="assistant", id="other", error=False)]
            )
        with self.assertRaises(ValueError):
            tau.turns(
                [
                    dict(
                        role="assistant",
                        tool_calls=[
                            dict(
                                name="lookup",
                                id="x",
                                requestor="assistant",
                                arguments={},
                            )
                        ],
                    ),
                    dict(role="user"),
                ]
            )

    def test_snapshot_integrity(self):
        manifest = json.loads((tau.FOLDER / "sources.json").read_text())
        self.assertEqual(
            set(manifest), {tau.filename(a, d) for a in tau.AGENTS for d in tau.DOMAINS}
        )
        self.assertEqual(sum(x["bytes"] for x in manifest.values()), 295933742)
        self.assertEqual(
            (tau.FOLDER / "LICENSE").read_bytes(),
            (ROOT / "docs/tau-license.txt").read_bytes(),
        )


class RankTests(unittest.TestCase):
    def test_coefficient_serialization_normalizes_zero_only(self):
        self.assertEqual(
            json.dumps([triage.export_weight(x) for x in (1e-13, -1e-13, -0.0, 0.0)]),
            "[0.0, 0.0, 0.0, 0.0]",
        )
        self.assertEqual(triage.export_weight(-0.0731289613), -0.0731289613)

    def test_auc_matches_pairwise_definition(self):
        xs = [0.5, 0.2, 0.6, 0.5, 0.5, 0.2, 0.1]
        ys = [True, True, False, False, True, False, False]
        pairs = [(a, b) for a, p in zip(xs, ys) if p for b, q in zip(xs, ys) if not q]
        expected = sum(1 if a > b else 0.5 if a == b else 0 for a, b in pairs) / len(
            pairs
        )
        self.assertAlmostEqual(triage.auc(triage.histogram(xs, ys)), expected)
        self.assertIsNone(triage.auc([(1, 3, 3)]))

    def test_budget_fractional_tie_and_round_up(self):
        result = triage.review([(2, 1, 1), (1, 4, 1), (0, 2, 0)], 20)
        self.assertEqual(
            result,
            dict(k=2, hits=1.25, precision=0.625, recall=0.625, cutoff=1, share=0.25),
        )
        self.assertEqual(triage.review([(1, 11, 4)], 20)["recall"], 3 / 11)
        with self.assertRaises(ValueError):
            triage.review([(1, 1, 1)], 0)

    def test_score_validation(self):
        labels = [("a", True), ("b", False), ("a", False)]
        p = [dict(id="a", risk=0.8), dict(id="b", risk=0.1)]
        self.assertEqual(review.score(labels, p)["auroc"], 0.75)
        for bad in [
            p[:1],
            p + p,
            p + [dict(id="c", risk=1)],
            *[
                p[:1] + [dict(id="b", risk=r)]
                for r in (-1, 1.1, True, float("nan"), float("inf"))
            ],
        ]:
            with self.assertRaises(ValueError):
                review.score(labels, bad)

    def test_intercept_and_penalty_stationarity(self):
        # Check the gradient directly, independently of the Newton implementation.
        data = [(triage.features([[]] * 3), False)] * 3 + [
            (triage.features([[], [], [tool("read", "error")]]), True)
        ] * 2
        w = triage.fit(data)
        for j, coef in enumerate(w):
            gradient = 0
            for vector, y in data:
                pred = 1 / (1 + math.exp(-sum(x * k for x, k in zip(vector, w))))
                gradient += (pred - y) * vector[j]
            if j:
                gradient += len(data) * triage.PENALTY * coef
            self.assertAlmostEqual(gradient, 0, places=8)
        self.assertEqual(w, triage.fit(reversed(data)))
        with self.assertRaises(ValueError):
            triage.fit(data[:2])

    def test_bootstrap_unit_is_a_task(self):
        rows = [dict(task=t, failed=y) for t, y in product("ab", (True, False))]

        class Fixed:
            def choices(self, population, k):
                if k != 2:
                    raise AssertionError("Resampled runs instead of tasks")
                return [0, 0]

        with patch("gatecheck.triage.random.Random", return_value=Fixed()):
            ci = triage.paired_interval(rows, [[1, 0, 0, 1], [0, 1, 1, 0]], draws=10)
        self.assertEqual(ci, dict(draws=10, low=1.0, high=1.0))


class ExternalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = tau.load()
        cls.cohort = [r for r in cls.rows if len(r["turns"]) >= 6]
        cls.groups = triage.folds(cls.rows)

    def test_balanced_trials_and_sanitized_fields(self):
        self.assertEqual(len(self.rows), 4448)
        self.assertEqual(len(self.cohort), 4398)
        self.assertEqual(len(self.groups), 278)
        self.assertEqual(
            Counter(r["agent"] for r in self.rows),
            {a: 1112 for a in tau.AGENTS.values()},
        )
        for change in [
            dict(content="text"),
            dict(trial=8),
            dict(failed=None),
            dict(turns=[[dict(tool("a"), arguments={})]]),
        ]:
            with self.assertRaises(ValueError):
                tau.validate([dict(self.rows[0], **change), *self.rows[1:]])

    def test_no_metadata_or_suffix_leakage(self):
        train, test, labels = review.samples(self.rows, "airline", "six")
        self.assertEqual((len(train), len(test), len(labels)), (3638, 210, 760))
        self.assertEqual(set(test[0]), {"id", "turns"})
        self.assertEqual(set(train[0]), {"failed", "turns"})
        mutated = [
            dict(
                r,
                agent="unseen",
                trial=99,
                turns=r["turns"][:6] + [[tool("future", "error")]],
            )
            for r in self.cohort
        ]
        self.assertEqual(
            review.samples(mutated, "airline", "six"), (train, test, labels)
        )

    def test_domain_and_task_splits(self):
        for domain in tau.DOMAINS:
            for fold in [None, *range(5)]:
                train, test = triage.split(self.cohort, self.groups, domain, fold)
                self.assertTrue(train and test)

                def tasks(indices):
                    return {
                        (self.cohort[i]["domain"], self.cohort[i]["task"])
                        for i in indices
                    }

                self.assertFalse(tasks(train) & tasks(test))
                self.assertEqual({d for d, _ in tasks(test)}, {domain})
                if fold is None:
                    self.assertNotIn(domain, {d for d, _ in tasks(train)})

    def test_published_outcome_counts(self):
        counts = external.describe(self.rows)
        self.assertEqual(
            (counts["calls"], counts["turns"], counts["unreturned"]), (38235, 73540, 35)
        )
        self.assertEqual(
            (counts["failures"], counts["missed"], counts["false_alarms"]),
            (1920, 1516, 424),
        )
        self.assertFalse(
            any(
                c["status"] == "unreturned"
                for r in self.cohort
                for t in r["turns"][:6]
                for c in t
            )
        )

    def test_compare_outcomes_within_task_and_agent(self):
        pairs = external.comparable_trials(self.cohort)
        self.assertEqual(len(pairs), 1444)
        for i, j in pairs:
            a, b = self.cohort[i], self.cohort[j]
            self.assertNotEqual(a["failed"], b["failed"])
            self.assertEqual((a["agent"], a["task"]), (b["agent"], b["task"]))

    def test_pair_matching_with_opposite_rewards(self):
        for limit, count in [(3, 1168), (6, 491), (None, 7)]:
            matches = external.pairs(self.rows, limit)
            self.assertEqual(len(matches), count)
            for i, j in matches:
                a, b = self.rows[i], self.rows[j]
                self.assertEqual((a["failed"], b["failed"]), (False, True))
                for k in ("domain", "agent", "task"):
                    self.assertEqual(a[k], b[k])
                self.assertNotEqual(a["trial"], b["trial"])
                self.assertEqual(a["turns"][:limit], b["turns"][:limit])

    def test_external_challenge_reproduces_transfer_model(self):
        stats = json.loads((ROOT / "reports/external/metrics.json").read_text())
        for domain in tau.DOMAINS:
            train, test, labels = review.samples(self.rows, domain, "six")
            result = review.score(labels, review.baseline(train, test))
            expected = stats["ranking"]["six"][domain]["methods"]["transfer"]
            self.assertAlmostEqual(result["auroc"], expected["auroc"])
            self.assertAlmostEqual(
                result["budgets"][20]["recall"], expected["budgets"]["20"]["recall"]
            )
