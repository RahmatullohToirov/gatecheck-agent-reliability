"""Independent oracles for the bounded concurrent booking model."""

import unittest
from collections import Counter
from itertools import product

from gatecheck import races
from gatecheck.catalog import DATA, lines


class RetryTests(unittest.TestCase):
    def test_exhaustive(self):
        expected = {"AB": [4, 10, 20], "ABC": [140, 560, 1680]}
        for workers, counts in expected.items():
            for n, stop in enumerate(races.STOPS):
                orders = list(races.schedules(workers, stop))
                self.assertEqual(len(orders), counts[n])
                self.assertEqual(len(set(orders)), counts[n])
                for order in orders:
                    self.assertEqual(
                        Counter(order), {w: n + 1 if w == "A" else 3 for w in workers}
                    )

    def test_export_matches_replay(self):
        rows = list(lines(DATA / "races/traces.jsonl"))
        self.assertEqual(len(rows), 7242)
        self.assertEqual(rows, list(races.traces()))

    def test_independent_event_index_oracle(self):
        # Before the first visible record, every worker that reads commits to writing.
        for workers, stop in product(races.WORKERS, races.STOPS):
            for order in races.schedules(workers, stop):
                positions = {
                    w: [i for i, v in enumerate(order) if w == v] for w in workers
                }
                writers = [p for p in positions.values() if len(p) >= 2]
                first_ok = min(p[2] for w, p in positions.items() if w != "A")
                for service in races.SERVICES:
                    row = races.simulate(service, order)
                    if service == "atomic":
                        commits = [min(p[1] for p in writers)]
                    else:
                        visible = 1 if service == "lookup" else 2
                        first = min(p[visible] for p in writers if len(p) > visible)
                        commits = sorted(p[1] for p in writers if p[0] < first)
                    self.assertEqual(row["writers"], [order[i] for i in commits])
                    self.assertEqual(
                        row["first_count"], sum(i < first_ok for i in commits)
                    )

    def test_identical_log_and_early_count_can_hide_different_outcomes(self):
        for service in ("cache", "lookup"):
            a, b = [races.simulate(service, s) for s in ("BBBAAA", "ABBBAA")]
            self.assertEqual(a["visible"], b["visible"])
            self.assertEqual(a["first_count"], b["first_count"])
            self.assertFalse(a["failed"])
            self.assertTrue(b["failed"])

    def test_crash_before_publication(self):
        self.assertTrue(races.simulate("cache", "AABBB")["failed"])
        self.assertFalse(races.simulate("lookup", "AABBB")["failed"])
        self.assertFalse(races.simulate("atomic", "AABBB")["failed"])

    def test_reject_illegal_schedules(self):
        for order in ("", "BBBAAAA", "ABB", "AAACCC", "AAABBBCCD", "BBB"):
            with self.assertRaises(ValueError):
                races.simulate("atomic", order)
        with self.assertRaises(ValueError):
            races.simulate("typo", "ABBB")

    def test_consistency(self):
        rows = list(races.traces())
        for row in races.summarize(rows):
            self.assertEqual(row["late"] + row["caught"], row["duplicates"])
            if row["service"] == "atomic":
                self.assertEqual(row["duplicates"], 0)
        with self.assertRaises(ValueError):
            races.summarize(rows[:-1])
