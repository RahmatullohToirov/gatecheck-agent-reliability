"""Adversarial controls operate on in-memory data and temporary copies only."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

import audit_reliability as verify


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.tasks = verify.reference()

    def test_all_published_results(self):
        verify.main()

    def mutate(self, filename, change, error):
        with (verify.REPORT / filename).open(encoding="utf-8", newline="") as source:
            rows = list(csv.DictReader(source, delimiter="\t"))
        change(rows)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / filename
            with out.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, list(rows[0]), delimiter="\t")
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, error):
                verify.check_export(self.raw, out, grouped=filename == "tasks.tsv")

    def test_swapped_trial_rewards_preserve_task_total(self):
        def swap(rows):
            row = next(r for r in rows if r["trial_0"] != r["trial_1"])
            row["trial_0"], row["trial_1"] = row["trial_1"], row["trial_0"]

        self.mutate("tasks.tsv", swap, "'changed_ids': 2")

    def test_duplicate_with_same_reward_preserves_mean(self):
        def replace(rows):
            match = next(
                i
                for i in range(1, len(rows))
                if rows[i]["passed"] == rows[0]["passed"]
                and verify.condition(rows[i]) == verify.condition(rows[0])
            )
            rows[match] = rows[0].copy()

        self.mutate("trials.tsv", replace, "Duplicate trial")

    def test_missing_trial_in_both_policies(self):
        def remove(rows):
            anchor = rows[0]
            fields = ("agent", "control", "plan", "task", "trial")
            rows[:] = [r for r in rows if any(r[f] != anchor[f] for f in fields)]
            self.assertEqual(len(rows), 7294)

        self.mutate("trials.tsv", remove, "'missing_ids': 1")

    def test_changed_task_total(self):
        def replace(rows):
            rows[0]["passed"] = str(int(rows[0]["passed"]) + 1)

        self.mutate("tasks.tsv", replace, "Inconsistent task total")

    def test_curve_changed_in_last_digit(self):
        data = json.loads((verify.REPORT / "metrics.json").read_text(encoding="utf-8"))
        data["cells"][-1]["curve"][-1]["any"] += 1e-8
        with self.assertRaisesRegex(ValueError, "Curve mismatch"):
            verify.check_curves(self.raw, self.tasks, data)

    def test_curve_duplicate(self):
        data = json.loads((verify.REPORT / "metrics.json").read_text(encoding="utf-8"))
        data["cells"][-1] = data["cells"][0]
        with self.assertRaisesRegex(ValueError, "duplicate curve"):
            verify.check_curves(self.raw, self.tasks, data)
