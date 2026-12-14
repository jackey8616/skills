Implemented `build_merged_history` in `history.py` and added 10 regression tests in `test_merged_history.py`.

The implementation handles graph validation, canonical evaluation order, merge-before-patch sequencing, conflict provenance, and independent deep JSON values.

**Verification:** All 12 tests passed with `make test`. `git diff --check` passed.

All protected files, existing tests, and project checks remain unchanged. Changes are uncommitted.