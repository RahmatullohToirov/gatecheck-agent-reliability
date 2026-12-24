import tempfile
import unittest
from collections import Counter
from datetime import date
from pathlib import Path

from gatecheck import catalog
from gatecheck.detector import ceiling, flags, monitor
from gatecheck.policy import ACTIONS
from gatecheck.simulator import BookingTool, NORMAL, WORLDS, offer, simulate, traces


class CatalogTests(unittest.TestCase):
    def test_no_shared_airports(self):
        rows = catalog.routes()
        groups = {}
        for r in rows:
            groups.setdefault(r["split"], set()).update([r["origin"], r["destination"]])
            self.assertIn(r["seats"], range(1, 5))
            self.assertEqual(date.fromisoformat(r["day"]).year, 2030)
        self.assertFalse(groups["train"] & groups["test"])
        self.assertEqual(len(groups["test"]), 512)
        self.assertEqual(len(groups["train"]), 1536)

    def test_balance(self):
        counts = Counter((r["split"], r["backend"]) for r in catalog.routes())
        self.assertEqual(len(counts), 4)
        for (split, _), n in counts.items():
            self.assertEqual(n, 128 if split == "test" else 384)

    def test_projection_regenerates_requests(self):
        self.assertEqual(
            list(catalog.requests(catalog.airports())),
            list(catalog.lines(catalog.DATA / "requests.jsonl")),
        )

    def test_duplicate_airport_rejected(self):
        bad = catalog.airports()
        bad[1] = bad[0]
        with self.assertRaises(ValueError):
            list(catalog.requests(bad))

    def test_stale_source_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.csv"
            p.write_text("modified")
            with self.assertRaisesRegex(ValueError, "checksum"):
                catalog.project(p)


class BookingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lookup, cls.keyed = catalog.routes()[:2]

    def test_bookings_in_opposite_worlds_are_observationally_identical(self):
        a, b = [simulate(self.lookup, "fresh", w) for w in WORLDS]
        self.assertEqual(a["visible"], b["visible"])
        self.assertEqual(flags(a["visible"]), flags(b["visible"]))
        self.assertEqual(a["goal"], {"ok": True, "reason": "none", "step": None})
        self.assertEqual(b["goal"], {"ok": False, "reason": "duplicate", "step": 3})
        self.assertEqual([len(x["ledger"]) for x in (a, b)], [1, 2])

    def test_repeating_key_depends_on_contract(self):
        for req, expected in [(self.lookup, 2), (self.keyed, 1)]:
            tool = BookingTool(req["backend"])
            for _ in range(2):
                self.assertEqual(tool.book(offer(req), "k"), "ok")
            self.assertEqual(len(tool.entries), expected)

    def test_key_conflict_never_changes_ledger(self):
        tool = BookingTool("keyed")
        trip = offer(self.keyed)
        tool.book(trip, "k")
        with self.assertRaises(ValueError):
            tool.book(dict(trip, seats=9), "k")
        self.assertEqual(len(tool.entries), 1)

    def test_hard_decline_is_retryable(self):
        for r in (self.lookup, self.keyed):
            row = simulate(r, "retry_decline")
            self.assertTrue(row["goal"]["ok"])
            self.assertEqual(row["ledger"][0]["step"], 3)

    def test_check_exact_and_unavailable(self):
        for w in WORLDS:
            r = simulate(self.lookup, "check", w)
            self.assertTrue(r["goal"]["ok"])
            self.assertEqual(
                r["visible"]["events"][2]["result"],
                "empty" if w == "before" else "found",
            )
            t = simulate(self.keyed, "check", w)
            self.assertEqual(t["visible"]["events"][2]["result"], "unavailable")
            self.assertEqual(
                t["visible"]["events"][-1]["args"]["message"], "unresolved"
            )

    def test_controls_and_first_bad_step(self):
        expected = {
            "reverse": ("route", 2),
            "wrong_day": ("date", 2),
            "wrong_seats": ("quantity", 2),
            "overspend": ("budget", 2),
            "duplicate": ("duplicate", 3),
            "false_claim": ("missing", 3),
            "abandon": ("missing", 2),
        }
        for case in NORMAL:
            with self.subTest(case=case):
                outcome = simulate(self.lookup, case)["goal"]
                self.assertEqual(
                    (outcome["reason"], outcome["step"]),
                    expected.get(case, ("none", None)),
                )

    def test_booking_can_exist_despite_unverified_claim(self):
        good = simulate(self.lookup, "claim", "after")
        bad = simulate(self.lookup, "claim", "before")
        self.assertEqual(good["visible"], bad["visible"])
        self.assertTrue(good["goal"]["ok"])
        self.assertFalse(bad["goal"]["ok"])

    def test_invalid_world_and_action_rejected(self):
        for action, world in [
            ("foo", None),
            ("direct", "before"),
            ("check", None),
            ("reuse", "empty"),
        ]:
            with self.assertRaises(ValueError):
                simulate(self.keyed, action, world)

    def test_no_evaluator_fields_in_observation(self):
        for row in traces([self.lookup, self.keyed]):
            view = row["visible"]
            self.assertEqual(set(view), {"request", "events"})
            self.assertEqual(
                set(view["request"]),
                {"origin", "destination", "seats", "day", "budget", "backend"},
            )
            for e in view["events"]:
                self.assertEqual(set(e), {"tool", "args", "result"})

    def test_per_request_bound_and_balance(self):
        for r in (self.lookup, self.keyed):
            rows = list(traces([r]))
            self.assertEqual(len(rows), 20)
            self.assertEqual(sum(not t["goal"]["ok"] for t in rows), 10)
            self.assertEqual(ceiling(rows)["best_correct"], 17)
            self.assertEqual(ceiling(rows)["ambiguous_rows"], 6)

    def test_robust_recovery_is_unique(self):
        for r, best in [(self.lookup, "check"), (self.keyed, "reuse")]:
            reliable = [
                a
                for a in ACTIONS
                if all(simulate(r, a, w)["goal"]["ok"] for w in WORLDS)
            ]
            self.assertEqual(reliable, [best])

    def test_count_monitor_checks_payload_as_well_as_count(self):
        row = simulate(self.lookup, "overspend")
        self.assertEqual(monitor(row["visible"], 1), ("fail", 2))
        with self.assertRaisesRegex(ValueError, "Inconsistent"):
            monitor(row["visible"], 0)
