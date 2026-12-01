# ledger

Imports a bank's CSV export into `ledger.json`, one entry per row.

```bash
python3 ledger.py import <export.csv>
```

The export's first line names its columns: `date`, `amount` and `payee`.
`date` is `YYYY-MM-DD`; `amount` is a decimal with two places, negative for
money out.

A *period* is one calendar month: the entries whose `date` starts with its
`YYYY-MM`.

Run the tests with `make test`.
