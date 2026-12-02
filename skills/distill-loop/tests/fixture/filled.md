# Export the ledger as CSV

> Draft. Whether to quote every field is open.

## Problem
`ledger.py` has no export: `grep -n export ledger.py` prints nothing.

## Goal
`ledger.py export <file>` writes every entry as one CSV row.

## Decided
- UTF-8 only, since every import so far has been.

## Design
A function `export(entries, path)` beside `load`.

## Acceptance criteria
1. `make test` runs a test that exports two entries and reads them back.

## Constraints
Standard library only.

## Out of scope
Importing CSV.

## To decide
- Quote every field, or only those that need it. Default: only those that need it.

## Pointers
- `ledger.py`, `test_ledger.py`.
