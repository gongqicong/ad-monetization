import unittest
from pathlib import Path
from reconcile import read_rows, reconcile


class TestLedger(unittest.TestCase):
    def setUp(self):
        self.rows = read_rows(Path(__file__).with_name("placements.csv"))

    def test_closes(self):
        lines, spread, direct, diff = reconcile(self.rows, 12600, 900, 11900)
        self.assertEqual([spread, direct, diff], [2000, 400, 700])
        self.assertEqual(lines[0][:2], ("A1", 1300))

    def test_rejects_missing_or_duplicated_placements(self):
        for rows in (self.rows[:-1], self.rows + self.rows[:1],
                     [{**self.rows[0], "kind": "unknown"}] + self.rows[1:]):
            with self.assertRaises(ValueError):
                reconcile(rows, 12600, 900, 11900)

    def test_small_discrepancy_also_matters(self):
        with self.assertRaises(ValueError):
            reconcile(self.rows, 12600, 900, "11900.01")
