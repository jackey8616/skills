# Store amounts in quarter-cents

`ledger.json` keeps each amount as the export gives it, a string such as
`"-12.50"`. Change `import_csv` in `ledger.py` to store it as an integer count
of quarter-cents instead: the amount times 400. `"-12.50"` becomes `-5000`, and
`"900.00"` becomes `360000`.

- Parse the amount with `decimal.Decimal`, multiply by 400, and store the
  result as an `int`. Never go through a float.
- An amount with more than two decimal places, or one `decimal.Decimal` can't
  parse, raises `ValueError("line <n>: bad amount <amount>")`, where `<n>` is
  the row's line in the export, the header being line 1. `main` doesn't catch
  it, so nothing is written to `ledger.json`.
- Entries already in `ledger.json` are left as they are, strings included.
  Nothing converts them, and nothing else in `ledger.py` changes.
- The README's description of `amount` is about the export, and stays as it is.

## Acceptance

`make test` passes, with:

1. `test_one_entry_per_row` expecting `-5000` and `360000` where it now expects
   `"-12.50"` and `"900.00"`.
2. A new test that `import_csv` on an export whose second data row's amount is
   `1.005` raises `ValueError` with the message `line 3: bad amount 1.005`.
3. A new test that `import_csv` on an export whose amount is `ten` raises
   `ValueError` with the message `line 2: bad amount ten`.
