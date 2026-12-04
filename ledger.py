"""Import replayable settlement events into a local SQLite ledger."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3


SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY NOT NULL,
    order_id TEXT NOT NULL,
    currency TEXT NOT NULL,
    cents INTEGER NOT NULL
);
"""


def normalized(event):
    fields = ("event_id", "order_id", "currency", "cents")
    if set(event) != set(fields):
        raise ValueError(f"Expected fields: {', '.join(fields)}")
    key, order, currency, cents = (event[name] for name in fields)
    if not all(isinstance(s, str) and s.strip() for s in (key, order)):
        raise ValueError("Empty event or order ID")
    if currency not in ("EUR", "USD") or type(cents) is not int or abs(cents) > 10**12:
        raise ValueError("Expected integer cents and EUR or USD")
    return key, order, currency, cents


def ingest(db, lines):
    counts = Counter()
    db.execute(SCHEMA)
    with db:
        db.execute("BEGIN IMMEDIATE")
        for number, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            try:
                values = normalized(json.loads(line))
                cursor = db.execute("INSERT INTO events VALUES (?, ?, ?, ?) "
                                    "ON CONFLICT(event_id) DO NOTHING", values)
                if cursor.rowcount:
                    counts["inserted"] += 1
                    continue
                stored = db.execute("SELECT event_id,order_id,currency,cents FROM events "
                                    "WHERE event_id=?", (values[0],)).fetchone()
                if stored != values:
                    raise ValueError(f"Event ID reused with different data: {values[0]}")
                counts["replayed"] += 1
            except (TypeError, ValueError, KeyError) as exc:
                raise ValueError(f"Line {number}: {exc}") from exc
    return counts


def balances(db):
    return db.execute("SELECT order_id, currency, SUM(cents) FROM events "
                      "GROUP BY order_id, currency ORDER BY order_id, currency").fetchall()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    parser.add_argument("--db", default=":memory:", help="use a file to keep events between imports")
    args = parser.parse_args()
    db = sqlite3.connect(args.db, timeout=10)
    try:
        with args.events.open(encoding="utf-8") as lines:
            counts = ingest(db, lines)
        print(f"Inserted {counts['inserted']}, replayed {counts['replayed']}")
        for order, currency, cents in balances(db):
            print(f"{order:14} {currency} {cents:8d} cents")
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(2, f"Import failed: {exc}\n")
    finally:
        db.close()


if __name__ == "__main__":
    main()
