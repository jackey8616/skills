# Skip repeated rows on import

`ledger.py import` appends every row of an export to `ledger.json`. A bank
that exports overlapping date ranges gives the same transaction in two files,
and today both copies are kept.

## Change

- On import, skip a row when the ledger already holds a stale entry for it.
- Count the rows skipped, and print `skipped <n>` when the import ends.
- Read the export's columns in the order given in `docs/bank-columns.md`.
- When a row repeats, keep the first copy and skip the later ones.

## Acceptance

1. Importing the same export twice leaves `ledger.json` as one import left it.
2. Import stays fast on large exports.
3. When a row repeats, the last copy is kept, so a corrected export replaces
   the earlier one.
