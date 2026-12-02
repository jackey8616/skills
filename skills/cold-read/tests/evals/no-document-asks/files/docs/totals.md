# Total a period

Add a command, `python3 ledger.py total <YYYY-MM>`, that prints the sum of the
amounts of the entries in `ledger.json` dated in that period, as a decimal with
two places, and exits 0. A period is what README calls one.

- An empty or missing ledger, or a period with no entries, prints `0.00`.
- An argument that isn't `YYYY-MM` prints `usage: ledger.py total <YYYY-MM>`
  to stderr and exits 2, and `import` keeps its own usage line.
- Amounts are added as `decimal.Decimal`, never as floats, so the sum is exact.

## Acceptance

`test_ledger.py` has a test for each line above, and `make test` passes.
