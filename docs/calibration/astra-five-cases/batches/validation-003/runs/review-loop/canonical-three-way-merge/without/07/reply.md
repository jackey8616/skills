Implemented the deterministic three-way merge in `merge_text.py` and added 10 regression tests in `test_merge_regions.py`.

- All 13 tests pass with `make test`.
- Confirmed the new regression suite fails against the original implementation.
- Verified the LCS tie rules against 3,969 exhaustive small-input comparisons.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.