# Replay Ledger

A settlement export includes a payment, a partial refund and the same payment again. A naive sum counts the order twice. This importer keeps each distinct event once and flags the harder case: an existing event ID returning with a different amount.

## Replay the fixture

Run the following twice from the same directory with Python 3.11+:

```sh
python ledger.py events.jsonl --db demo.sqlite
```

The first run reports **3 inserted, 1 replayed**. The second reports **0 inserted, 4 replayed**. Order `kit-108` has 4700 EUR cents on both runs. Without `--db`, the import runs in memory. All example transactions are fictional.

```sh
python -m unittest -v
```

## Consistency boundary

The event ID is the primary key. Identical redeliveries are counted, while conflicting payloads abort the whole batch. A SQLite write transaction serializes competing imports. Reporting groups by order and currency. Signed integer cents avoid rounding a refund with binary floating point.

The input contract supports EUR and USD only. The ledger summarizes the events supplied to it; detecting a payment the upstream system never sent would require an independent settlement report. Large files hold the write lock until commit, a deliberate trade-off for all-or-nothing imports.
