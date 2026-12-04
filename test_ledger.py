import json
from pathlib import Path
import sqlite3
import unittest

from ledger import balances, ingest


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.rows = Path(__file__).with_name("events.jsonl").read_text().splitlines()

    def test_double_import_preserves_balance(self):
        self.assertEqual(ingest(self.db, self.rows), {"inserted": 3, "replayed": 1})
        self.assertEqual(ingest(self.db, reversed(self.rows)), {"replayed": 4})
        self.assertEqual(balances(self.db), [("kit-108", "EUR", 4700), ("kit-109", "USD", 3200)])

    def test_conflict_rolls_back_whole_batch(self):
        ingest(self.db, self.rows[:1])
        conflict = dict(json.loads(self.rows[0]), cents=2)
        with self.assertRaisesRegex(ValueError, "Line 2"):
            ingest(self.db, [self.rows[1], json.dumps(conflict)])
        self.assertEqual(balances(self.db), [("kit-108", "EUR", 5900)])

    def test_mixed_currency_order_stays_separate(self):
        second = dict(json.loads(self.rows[0]), event_id="usd", currency="USD")
        ingest(self.db, [self.rows[0], json.dumps(second)])
        self.assertEqual(len(balances(self.db)), 2)

    def test_boolean_is_not_one_cent(self):
        row = dict(json.loads(self.rows[0]), cents=True)
        with self.assertRaises(ValueError):
            ingest(self.db, [json.dumps(row)])
